"""Fixed steps of the workflow "issue to site" (.github/workflows/issue.yml).

Claude only edits files, in a job that cannot write to the repo. What it
leaves behind (the folder site/ and its answer) travels as an artifact to
a second job. Everything that reaches GitHub is done here, in that second
job, from a fresh checkout, with rules that do not depend on what the
issue says:

  access   the person who triggered the run needs write access to the repo
  fetch    title and body of the issue go to _issue/issue.md for Claude
  finish   check the changed files, commit, push, comment

Nothing here closes an issue: that is done by hand, by someone from the
band who has looked at the change.

The check is an allow list. A changed page may contain the tags and
attributes named below, with addresses that stay inside the site, and any
element, inline script or comment that a page of the site had before,
unchanged. Everything else is refused. An unknown state is an error, not
something to skip.

The check catches mistakes, it is not a wall. It reads HTML and CSS with
its own parser and with counts, not the way a browser does, and a review
found ways around it that are left open (README).
"""
import html
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser

# What an issue may change, as paths inside site/: the pages and the
# stylesheet. Not the scripts, not the fonts, not the downloads.
ALLOWED = re.compile(r'^(?:[a-z0-9][a-z0-9-]*\.html|css/site\.css)$')

# Elements a changed page may gain, and their attributes.
EVERYWHERE = {'class', 'id', 'lang'}
TAGS = {
    'a': {'href', 'hreflang', 'download', 'aria-label', 'target', 'rel'},
    'img': {'src', 'srcset', 'sizes', 'alt', 'width', 'height', 'loading'},
    'link': {'rel', 'href'},
    'meta': {'charset', 'name', 'content'},
    'script': {'src', 'defer'},
    'nav': {'aria-label'}, 'section': {'aria-label'},
    'ol': {'start'}, 'td': {'colspan', 'rowspan'}, 'th': {'colspan', 'rowspan', 'scope'},
    'details': {'open'},
}
for _t in ('b', 'blockquote', 'body', 'br', 'dd', 'div', 'dl', 'dt', 'em', 'figcaption', 'figure', 'footer',
           'h1', 'h2', 'h3', 'h4', 'head', 'header', 'hr', 'html', 'i', 'li', 'main', 'p', 'small', 'span',
           'strong', 'summary', 'table', 'tbody', 'thead', 'title', 'tr', 'ul'):
    TAGS[_t] = set()
SCRIPTS = {'js/counter.js'}          # scripts of the site that a page may load
STYLESHEETS = {'css/site.css'}
META_NAMES = {'viewport', 'description', 'theme-color'}
SCHEMES = {'http', 'https', 'mailto', 'tel'}   # for links that leave the site; nothing is loaded from them
PLAIN = {
    'class': r'[A-Za-z0-9 _-]*', 'id': r'[A-Za-z][A-Za-z0-9_-]*', 'lang': r'[A-Za-z-]{2,10}',
    'hreflang': r'[A-Za-z-]{2,10}', 'width': r'[0-9]{1,5}', 'height': r'[0-9]{1,5}', 'loading': r'lazy|eager',
    'download': r'', 'defer': r'', 'open': r'', 'start': r'[0-9]{1,4}', 'colspan': r'[0-9]{1,2}',
    'rowspan': r'[0-9]{1,2}', 'scope': r'row|col', 'sizes': r'[A-Za-z0-9 (),:.-]*', 'charset': r'[Uu][Tt][Ff]-8',
    'rel': r'stylesheet|noopener', 'target': r'_blank',
}
TEXT = {'alt', 'aria-label', 'content'}   # free text, loads nothing
CONTROL = re.compile(r'[\x00-\x1f\x7f]')
SCHEME = re.compile(r'^([A-Za-z][A-Za-z0-9+.-]*):')
# A second net under the parser, for markup that a browser reads in another
# way than the parser: none of these may appear more often than before, in
# the raw text with character references resolved and white space removed.
NEVER = ('<style', '<iframe', '<object', '<embed', '<svg', '<math', '<form', '<base', '<frame', '<applet',
         'javascript:', 'vbscript:', 'data:', 'srcdoc', 'xlink', 'http-equiv', '@import', 'url(', 'expression(')
HANDLER = re.compile(r'''[\s"'/]on[a-z]+\s*=''')
CSS_URL = re.compile(r'url\([^)]*\)', re.I)
CSS_NEVER = ('@import', '-set(', 'expression(', '//', 'url(', '\\', 'http')
SECRET = re.compile(r'sk-ant-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}')
ANSWER_MAX = 6000
OPEN = 'The issue stays open until one of you has looked at the change and closes it.'


class Refused(Exception):
    """The change is not committed. The text goes into the issue comment."""


class Page(HTMLParser):
    """Reads a page into what the check compares: its elements, the texts of scripts and styles, its comments."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.elements, self.contents, self.comments, self.other = [], [], [], []
        self._raw = None

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, tuple((k, v or '') for k, v in attrs)))
        if tag in ('script', 'style'):
            self._raw = [tag, '']

    def handle_startendtag(self, tag, attrs):
        self.elements.append((tag, tuple((k, v or '') for k, v in attrs)))

    def handle_endtag(self, tag):
        if self._raw is not None and tag == self._raw[0]:
            if self._raw[1].strip():
                self.contents.append((tag, self._raw[1].strip()))
            self._raw = None

    def handle_data(self, data):
        if self._raw is not None:
            self._raw[1] += data

    def handle_comment(self, data):
        self.comments.append(data)

    def handle_decl(self, decl):
        if decl.strip().lower() != 'doctype html':
            self.other.append(decl)

    def handle_pi(self, data):
        self.other.append(data)

    def unknown_decl(self, data):
        self.other.append(data)


def parse(text):
    p = Page()
    p.feed(text)
    p.close()
    if p._raw is not None:
        p.contents.append((p._raw[0], p._raw[1].strip()))
    return p


def squeeze(text):
    """Raw text the way the second net reads it: character references resolved, lower case, no white space."""
    return re.sub(r'[\s\x00-\x1f\x7f]+', '', html.unescape(html.unescape(text)).lower())


def local_target(address, site):
    """A relative address that points to a file of the site. Pages lie directly in site/."""
    a = address.split('#')[0].split('?')[0]
    if not a or a.startswith('/') or '\\' in a or '..' in a.split('/') or ':' in a:
        return False
    return (site / a).is_file()


def check_address(page, tag, name, value, site):
    if not value or CONTROL.search(value) or value != value.strip():
        raise Refused('%s: the address in <%s %s> is empty or contains characters that do not belong in an address.' % (page, tag, name))
    if tag == 'a':
        if value.startswith('#'):
            return
        m = SCHEME.match(value)
        if m:
            scheme = m.group(1).lower()
            if scheme not in SCHEMES or (scheme in ('http', 'https') and not value[m.end():].startswith('//')):
                raise Refused('%s: a link with the address %s. Links go to pages of the site, to http(s), mailto or tel.' % (page, value))
            return
    if not local_target(value, site):
        raise Refused('%s: %s="%s" does not point to a file of the site.' % (page, name, value))


def check_element(page, tag, attrs, site):
    """An element that no page of the site had before."""
    if tag not in TAGS:
        raise Refused('%s: a new <%s>. An issue can add text, links and images of the site, not this.' % (page, tag))
    names = [k for k, _ in attrs]
    if len(names) != len(set(names)):
        raise Refused('%s: <%s> names an attribute twice.' % (page, tag))
    for name, value in attrs:
        if name not in TAGS[tag] and name not in EVERYWHERE:
            raise Refused('%s: <%s %s=…> is not something an issue can add.' % (page, tag, name))
        if name in PLAIN:
            if not re.fullmatch(PLAIN[name], value):
                raise Refused('%s: <%s %s="%s"> has a value that is not allowed.' % (page, tag, name, value))
        elif name == 'srcset':
            for candidate in value.split(','):
                check_address(page, tag, name, candidate.strip().split(' ')[0], site)
        elif name in ('href', 'src'):
            check_address(page, tag, name, value, site)
        elif name == 'name':
            if value not in META_NAMES:
                raise Refused('%s: <meta name="%s"> is not something an issue can add.' % (page, value))
        elif name not in TEXT:
            raise Refused('%s: <%s %s=…> has no rule.' % (page, tag, name))
    d = dict(attrs)
    if tag == 'script' and d.get('src') not in SCRIPTS:
        raise Refused('%s: a new <script>. Scripts are not changed through an issue.' % page)
    if tag == 'link' and not (d.get('rel') == 'stylesheet' and d.get('href') in STYLESHEETS):
        raise Refused('%s: a new <link>.' % page)
    if tag == 'meta' and set(names) not in ({'charset'}, {'name', 'content'}):
        raise Refused('%s: a new <meta> that is neither charset nor name and content.' % page)


def check_page(page, new, old, known, site):
    """page: name for messages, new: text now, old: text before or None for a new page,
    known: Page with what the pages of the site had before, site: folder the addresses point into."""
    low = new.lower()
    if not low.lstrip().startswith('<!doctype html>') or '</html>' not in low or '<title>' not in low:
        raise Refused('%s is not a complete page any more (doctype, title or closing html tag missing).' % page)
    if CONTROL.search(new.replace('\n', '').replace('\t', '')):
        raise Refused('%s contains control characters.' % page)
    now = parse(new)
    if now.other:
        raise Refused('%s: a declaration or processing instruction that is not the doctype.' % page)
    for c in now.contents:
        if c not in known.contents:
            raise Refused('%s: an inline script or style is new or changed. Scripts and styles are not changed through an issue.' % page)
    for c in now.comments:
        if c not in known.comments:
            raise Refused('%s: a new or changed comment.' % page)
    had = set(known.elements)
    for tag, attrs in now.elements:
        if (tag, attrs) not in had:
            check_element(page, tag, attrs, site)
    # the second net
    a = squeeze(new)
    if a.count('<script') != sum(1 for t, _ in now.elements if t == 'script') or a.count('<!--') != len(now.comments):
        raise Refused('%s: scripts or comments are written in a way that can be read in two ways.' % page)
    if old is None:
        b, raw_old = None, None
    else:
        b, raw_old = squeeze(old), html.unescape(old).lower()
    for needle in NEVER:
        if a.count(needle) > (b.count(needle) if b is not None else max(squeeze(t).count(needle) for t in known.texts)):
            raise Refused('%s: the text contains "%s" more often than before.' % (page, needle))
    handlers = len(HANDLER.findall(html.unescape(new).lower()))
    limit = len(HANDLER.findall(raw_old)) if raw_old is not None else max(
        len(HANDLER.findall(html.unescape(t).lower())) for t in known.texts)
    if handlers > limit:
        raise Refused('%s: something that reads like an event handler (on…=) is new.' % page)


def check_css(path, new, old):
    def split(text):
        text = re.sub(r'/\*.*?\*/', ' ', text, flags=re.S)
        return CSS_URL.findall(text), CSS_URL.sub(' ', text).lower()

    urls, rest = split(new)
    old_urls, old_rest = split(old)
    for u in urls:
        if u not in old_urls:
            raise Refused('%s: a new address in url(…). The stylesheet loads only what it loaded before.' % path)
    if '/*' in rest:
        raise Refused('%s: a comment that does not end.' % path)
    for needle in CSS_NEVER:
        if rest.count(needle) > old_rest.count(needle):
            raise Refused('%s: "%s" is not something an issue can add to the stylesheet.' % (path, needle))


def tree(folder):
    """Paths of all files under folder. A link is an error."""
    found = {}
    for here, dirs, files in os.walk(folder, followlinks=False):
        for name in dirs + files:
            f = pathlib.Path(here) / name
            if f.is_symlink():
                raise Refused('%s is a link, not a file.' % f.relative_to(folder).as_posix())
        for name in files:
            f = pathlib.Path(here) / name
            found[f.relative_to(folder).as_posix()] = f
    return found


def check_change(work, base):
    """work: the folder site/ as Claude left it, base: the folder site/ of the commit Claude started from.
    Returns the changed paths inside site/."""
    work, base = pathlib.Path(work), pathlib.Path(base)
    now, before = tree(work), tree(base)
    if not before:
        sys.exit('no files in %s' % base)
    changed = []
    for path in sorted(set(now) | set(before)):
        if path not in now:
            raise Refused('site/%s was deleted. An issue does not delete files.' % path)
        if path in before and now[path].read_bytes() == before[path].read_bytes():
            continue
        if not ALLOWED.match(path):
            raise Refused('site/%s was changed. An issue can change the pages in site/ and site/css/site.css, nothing else.' % path)
        changed.append(path)
    known = Page()
    known.texts = []
    for path, f in sorted(before.items()):
        if ALLOWED.match(path) and path.endswith('.html'):
            text = f.read_bytes().decode('utf-8')
            p = parse(text)
            if p.other:
                sys.exit('site/%s in the repo has a declaration the check does not know' % path)
            known.elements += p.elements
            known.contents += p.contents
            known.comments += p.comments
            known.texts.append(text)
    if not known.texts:
        sys.exit('no pages in %s' % base)
    for path in changed:
        try:
            new = now[path].read_bytes().decode('utf-8')
        except UnicodeDecodeError:
            raise Refused('site/%s is not UTF-8 text.' % path)
        if SECRET.search(new):
            raise Refused('site/%s contains something that looks like an access token.' % path)
        old = before[path].read_bytes().decode('utf-8') if path in before else None
        if path.endswith('.html'):
            check_page('site/' + path, new, old, known, work)
        else:
            check_css('site/' + path, new, old or '')
    return changed


def answer(folder):
    f = pathlib.Path(folder) / 'answer.md'
    if f.is_symlink() or not f.is_file():
        return '', False
    text = f.read_bytes().decode('utf-8', 'replace').strip()
    if SECRET.search(text):
        return '', True
    if len(text) > ANSWER_MAX:
        text = text[:ANSWER_MAX] + '\n\n(shortened)'
    return text, False


def env(name):
    v = os.environ.get(name, '')
    if not v:
        sys.exit('environment variable %s is missing' % name)
    return v


def run(*args, check=True):
    r = subprocess.run(args, cwd=env('GITHUB_WORKSPACE'), capture_output=True, text=True, encoding='utf-8')
    if check and r.returncode != 0:
        sys.exit('command failed (%d): %s\n%s' % (r.returncode, ' '.join(args), r.stderr))
    return r


def comment(text):
    f = pathlib.Path(env('RUNNER_TEMP')) / 'comment.md'
    f.write_bytes(text.encode('utf-8'))
    run('gh', 'issue', 'comment', env('ISSUE'), '--repo', env('GITHUB_REPOSITORY'), '--body-file', str(f))


def run_link():
    return '%s/%s/actions/runs/%s' % (env('GITHUB_SERVER_URL'), env('GITHUB_REPOSITORY'), env('GITHUB_RUN_ID'))


def issue():
    r = run('gh', 'issue', 'view', env('ISSUE'), '--repo', env('GITHUB_REPOSITORY'), '--json', 'title,body')
    return json.loads(r.stdout)


def commit_message(number, title):
    """The title without the marks of a reference to an issue (#1, GH-1, an address): GitHub closes an issue
    when a commit on main says "fixes #1"."""
    plain = re.sub(r'#|/|\bgh-', ' ', title, flags=re.I)
    return 'Issue #%s: %s\n\nChanged by the workflow "issue to site".\n' % (number, ' '.join(plain.split())[:60])


def cmd_access():
    actor, repo = env('GITHUB_ACTOR'), env('GITHUB_REPOSITORY')
    r = run('gh', 'api', 'repos/%s/collaborators/%s/permission' % (repo, actor), '--jq', '.permission', check=False)
    level = r.stdout.strip()
    print('permission of %s: %r' % (actor, level))
    if r.returncode != 0 or level not in ('admin', 'write'):
        sys.exit('%s has no write access to %s, the issue is not carried out' % (actor, repo))


def cmd_fetch():
    i = issue()
    work = pathlib.Path(env('GITHUB_WORKSPACE')) / '_issue'
    work.mkdir(exist_ok=True)
    (work / 'issue.md').write_bytes(('# %s\n\n%s\n' % (i['title'], i['body'] or '')).encode('utf-8'))
    print('issue %s: title %d characters, body %d characters' % (env('ISSUE'), len(i['title']), len(i['body'] or '')))


def cmd_finish():
    """Runs in a fresh checkout of the commit Claude started from. CLAUDE_OUT: the downloaded artifact."""
    root, out = pathlib.Path(env('GITHUB_WORKSPACE')), pathlib.Path(env('CLAUDE_OUT'))
    text, leaked = answer(out)
    try:
        if leaked:
            raise Refused('the answer contained something that looks like an access token.')
        files = check_change(out / 'site', root / 'site')
    except Refused as e:
        comment('Nothing was changed: %s\n\n[run](%s)' % (e, run_link()))
        print('refused:', e)
        return
    if not files:
        comment((text or 'Nothing was changed, and the run left no answer.') + '\n\n[run](%s)' % run_link())
        print('no change')
        return
    paths = ['site/' + f for f in files]
    for f in files:
        (root / 'site' / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(out / 'site' / f, root / 'site' / f)
    message = pathlib.Path(env('RUNNER_TEMP')) / 'message.txt'
    message.write_bytes(commit_message(env('ISSUE'), issue()['title']).encode('utf-8'))
    run('git', 'add', '--', *paths)
    run('git', '-c', 'user.name=github-actions[bot]',
        '-c', 'user.email=41898282+github-actions[bot]@users.noreply.github.com',
        'commit', '--quiet', '-F', str(message))
    sha = run('git', 'rev-parse', 'HEAD').stdout.strip()
    # refused by GitHub if main has moved since Claude started: then nothing is published and the run fails
    run('git', 'push', '--quiet', 'origin', 'HEAD:main')
    # from here on the change is public: the job "report" must not say that nothing was changed
    with open(env('GITHUB_OUTPUT'), 'a', encoding='utf-8') as o:
        o.write('pushed=%s\n' % sha)
    link = '%s/%s/commit/%s' % (env('GITHUB_SERVER_URL'), env('GITHUB_REPOSITORY'), sha)
    comment('%s\n\nChanged: %s\nCommit: %s\n\n%s' % (text or 'Done.', ', '.join('`%s`' % p for p in paths), link, OPEN))
    print('committed %s: %s' % (sha, ', '.join(paths)))


if __name__ == '__main__':
    commands = {'access': cmd_access, 'fetch': cmd_fetch, 'finish': cmd_finish}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit('usage: issue_steps.py ' + '|'.join(commands))
    commands[sys.argv[1]]()
