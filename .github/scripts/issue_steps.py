"""Fixed steps of the workflow "issue to site" (.github/workflows/issue.yml).

Claude only edits files in the checkout. Everything that reaches GitHub is
done here, with rules that do not depend on what the issue says:

  access   the person who triggered the run needs write access to the repo
  fetch    title and body of the issue go to .issue/issue.md for Claude
  finish   check the changed files, commit, push, comment, close
  fail     comment on the issue that the run failed

An unknown state is an error, not something to skip.
"""
import json
import os
import pathlib
import re
import subprocess
import sys
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORK = ROOT / '.issue'

# What an issue may change: the pages and the stylesheet. Not the scripts,
# not the fonts, not the downloads, not the workflow.
ALLOWED = re.compile(r'^site/(?:[a-z0-9][a-z0-9-]*\.html|css/site\.css)$')
# Tags that make the browser load something. On this site they only load
# files of the site itself (README: no other server until someone plays
# the video).
LOADING = {'script': 'src', 'img': 'src', 'iframe': 'src', 'source': 'src', 'video': 'src',
           'audio': 'src', 'embed': 'src', 'object': 'data', 'link': 'href'}
# Scripts of the site that a page may load.
SCRIPTS = {'js/counter.js'}
# An address in CSS that leaves the site: url(https://…), url(//…), or any @import.
CSS_OUT = re.compile(r'''url\(\s*['"]?\s*(?:https?:|//)|@import''', re.I)
SECRET = re.compile(r'sk-ant-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}')
ANSWER_MAX = 6000


class Refused(Exception):
    """The change is not committed. The text goes into the issue comment."""


def run(*args, check=True):
    r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    if check and r.returncode != 0:
        sys.exit('command failed (%d): %s\n%s' % (r.returncode, ' '.join(args), r.stderr))
    return r


class Page(HTMLParser):
    """Collects what the checks compare: inline scripts, event handlers, loaded addresses, local links."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.scripts, self.handlers, self.loads, self.links = [], [], [], []
        self.tags = set()
        self._script = None

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        attrs = [(k, v or '') for k, v in attrs]
        for k, v in attrs:
            if k.startswith('on') or (tag == 'meta' and k == 'http-equiv'):
                self.handlers.append((tag, k, v))
            if k in ('href', 'src', 'data', 'srcset', 'action', 'formaction', 'poster'):
                self.links.append((tag, k, v))
            if k in ('href', 'src', 'action', 'formaction') and v.strip().lower().startswith(('javascript:', 'data:', 'vbscript:')):
                self.handlers.append((tag, k, v))
        if tag in LOADING:
            self.loads.append((tag, dict(attrs).get(LOADING[tag], '')))
        if tag == 'script':
            self._script = ''

    handle_startendtag = handle_starttag

    def handle_endtag(self, tag):
        if tag == 'script' and self._script is not None:
            if self._script.strip():
                self.scripts.append(self._script.strip())
            self._script = None

    def handle_data(self, data):
        if self._script is not None:
            self._script += data


def parse(text):
    p = Page()
    p.feed(text)
    p.close()
    return p


def external(address):
    a = address.strip().lower()
    return a.startswith(('http:', 'https:', '//'))


def check_page(path, new, old):
    """path: repo path of the page, new: its text now, old: its text in HEAD or None for a new page."""
    low = new.lower()
    if not low.lstrip().startswith('<!doctype html>') or '</html>' not in low or '<title>' not in low:
        raise Refused('%s is not a complete page any more (doctype, title or closing html tag missing).' % path)
    now = parse(new)
    before = parse(old) if old is not None else Page()
    for s in now.scripts:
        if s not in before.scripts:
            raise Refused('%s: an inline script is new or changed. Scripts are not changed through an issue.' % path)
    for h in now.handlers:
        if h not in before.handlers:
            raise Refused('%s: a new event handler or script address (%s %s). Scripts are not changed through an issue.' % (path, h[0], h[1]))
    for tag, address in now.loads:
        if tag == 'link' and not external(address):
            continue
        if (tag, address) in before.loads:
            continue
        if external(address):
            raise Refused('%s: <%s> would load %s from another server. The site loads only its own files.' % (path, tag, address))
        if tag == 'script' and address in SCRIPTS:
            continue
        if tag in ('script', 'iframe', 'embed', 'object'):
            raise Refused('%s: a new <%s>. Scripts and frames are not added through an issue.' % (path, tag))
    if 'base' in now.tags and 'base' not in before.tags:
        raise Refused('%s: a <base> tag is new.' % path)
    if len(CSS_OUT.findall(new)) > len(CSS_OUT.findall(old or '')):
        raise Refused('%s: a style would load something from another server.' % path)
    for tag, attr, value in now.links:
        for address in ([v.strip().split(' ')[0] for v in value.split(',')] if attr == 'srcset' else [value]):
            a = address.strip()
            if not a or external(a) or a.startswith(('#', 'mailto:', 'tel:')) or (tag, attr, value) in before.links:
                continue
            target = (ROOT / path).parent / a.split('#')[0].split('?')[0]
            if not target.is_file():
                raise Refused('%s: %s="%s" points to a file that is not in the site.' % (path, attr, a))


def changed_files():
    """Repo paths that differ from HEAD, with their status letters, without .issue/."""
    out = run('git', 'status', '--porcelain=v1', '-z', '--untracked-files=all').stdout
    files, parts, i = [], out.split('\0'), 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if not entry:
            continue
        status, path = entry[:2], entry[3:]
        if 'R' in status or 'C' in status:
            i += 1  # the old name follows
            raise Refused('a file was renamed or copied (%s).' % path)
        if path.startswith('.issue/'):
            continue
        files.append((status, path))
    return files


def check_change():
    files = changed_files()
    for status, path in files:
        if not ALLOWED.match(path):
            raise Refused('%s was changed. An issue can change the pages in site/ and site/css/site.css, nothing else.' % path)
        if 'D' in status:
            raise Refused('%s was deleted. Pages are not deleted through an issue.' % path)
        if (ROOT / path).is_symlink():
            raise Refused('%s is a link, not a file.' % path)
    for status, path in files:
        new = (ROOT / path).read_bytes().decode('utf-8')
        if SECRET.search(new):
            raise Refused('%s contains something that looks like an access token.' % path)
        if path.endswith('.html'):
            head = run('git', 'show', 'HEAD:' + path, check=False)
            check_page(path, new, head.stdout if head.returncode == 0 else None)
        elif CSS_OUT.search(new):
            raise Refused('%s would load something from another server, or imports another stylesheet.' % path)
    return [path for _, path in files]


def answer():
    f = WORK / 'answer.md'
    text = f.read_bytes().decode('utf-8', 'replace').strip() if f.is_file() else ''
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


def comment(text):
    f = WORK / 'comment.md'
    WORK.mkdir(exist_ok=True)
    f.write_bytes(text.encode('utf-8'))
    run('gh', 'issue', 'comment', env('ISSUE'), '--repo', env('GITHUB_REPOSITORY'), '--body-file', str(f))


def run_link():
    return '%s/%s/actions/runs/%s' % (env('GITHUB_SERVER_URL'), env('GITHUB_REPOSITORY'), env('GITHUB_RUN_ID'))


def cmd_access():
    actor, repo = env('GITHUB_ACTOR'), env('GITHUB_REPOSITORY')
    r = run('gh', 'api', 'repos/%s/collaborators/%s/permission' % (repo, actor), '--jq', '.permission', check=False)
    level = r.stdout.strip()
    print('permission of %s: %r' % (actor, level))
    if r.returncode != 0 or level not in ('admin', 'write'):
        sys.exit('%s has no write access to %s, the issue is not carried out' % (actor, repo))


def cmd_fetch():
    r = run('gh', 'issue', 'view', env('ISSUE'), '--repo', env('GITHUB_REPOSITORY'), '--json', 'title,body')
    issue = json.loads(r.stdout)
    WORK.mkdir(exist_ok=True)
    (WORK / 'issue.json').write_bytes(json.dumps(issue, ensure_ascii=False).encode('utf-8'))
    (WORK / 'issue.md').write_bytes(('# %s\n\n%s\n' % (issue['title'], issue['body'] or '')).encode('utf-8'))
    print('issue %s: title %d characters, body %d characters' % (env('ISSUE'), len(issue['title']), len(issue['body'] or '')))


def cmd_finish():
    branch = run('git', 'rev-parse', '--abbrev-ref', 'HEAD').stdout.strip()
    if branch != 'main':
        sys.exit('the checkout is on %r, not on main' % branch)
    if run('git', 'rev-list', '--count', 'origin/main..HEAD').stdout.strip() != '0':
        sys.exit('there are commits that this script did not make')
    text, leaked = answer()
    try:
        if leaked:
            raise Refused('the answer contained something that looks like an access token.')
        files = check_change()
    except Refused as e:
        comment('Nothing was changed: %s\n\n[run](%s)' % (e, run_link()))
        print('refused:', e)
        return
    if not files:
        comment((text or 'Nothing was changed, and the run left no answer.') + '\n\n[run](%s)' % run_link())
        print('no change')
        return
    title = json.loads((WORK / 'issue.json').read_bytes().decode('utf-8'))['title']
    title = ' '.join(title.split())[:60]
    message = WORK / 'message.txt'
    message.write_bytes(('Issue #%s: %s\n\nChanged by the workflow "issue to site".\n' % (env('ISSUE'), title)).encode('utf-8'))
    run('git', 'add', '--', *files)
    run('git', '-c', 'user.name=github-actions[bot]',
        '-c', 'user.email=41898282+github-actions[bot]@users.noreply.github.com',
        'commit', '-F', str(message))
    sha = run('git', 'rev-parse', 'HEAD').stdout.strip()
    run('git', 'push', 'origin', 'HEAD:main')
    link = '%s/%s/commit/%s' % (env('GITHUB_SERVER_URL'), env('GITHUB_REPOSITORY'), sha)
    comment('%s\n\nChanged: %s\nCommit: %s' % (text or 'Done.', ', '.join('`%s`' % f for f in files), link))
    run('gh', 'issue', 'close', env('ISSUE'), '--repo', env('GITHUB_REPOSITORY'))
    print('committed %s: %s' % (sha, ', '.join(files)))


def cmd_fail():
    comment('The run failed, nothing was changed. [run](%s)' % run_link())


if __name__ == '__main__':
    commands = {'access': cmd_access, 'fetch': cmd_fetch, 'finish': cmd_finish, 'fail': cmd_fail}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit('usage: issue_steps.py ' + '|'.join(commands))
    commands[sys.argv[1]]()
