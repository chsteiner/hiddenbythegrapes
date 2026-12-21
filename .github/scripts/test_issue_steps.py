"""Tests for the check in issue_steps.py: what an issue may change and what
is refused. Each test builds a small site twice (before, after), changes
the second and runs check_change(). Finish runs the last step with the calls
to git and gh recorded instead of made. The last class runs the check over
the real site in this repo.

Run: python -m unittest discover -s .github/scripts -p "test_*.py"
"""
import pathlib
import shutil
import tempfile
import types
import unittest
from unittest import mock

import issue_steps

PAGE = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>test</title>
<link rel="stylesheet" href="css/site.css">
<script src="js/counter.js" defer></script>
</head>
<body>
<!-- next show -->
<p class="mit">with lambda</p>
<a href="rider.html">rider</a> <a href="https://example.org/">elsewhere</a>
<img src="press/a.jpg" alt="">
<button onclick="window.print()">print</button>
<script>
var x = 1;
</script>
</body>
</html>
'''
PLAIN_PAGE = PAGE.replace('<script>\nvar x = 1;\n</script>\n', '').replace('<button onclick="window.print()">print</button>\n', '')
CSS = '@font-face { font-family: "A"; src: url("../fonts/a.woff2"); }\nbody { margin: 0; background-image: url("data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\'%3E%3C/svg%3E"); }\n'
OUT = 'https://example.org/a.png'


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name) / 'base'
        self.work = pathlib.Path(self.tmp.name) / 'work'
        self.fill()
        shutil.copytree(self.base, self.work)

    def fill(self):
        for path, text in (('index.html', PAGE), ('rider.html', PAGE), ('css/site.css', CSS),
                           ('js/counter.js', '// counter\n'), ('js/other.js', '// other\n'), ('press/a.jpg', 'jpg')):
            f = self.base / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(text.encode('utf-8'))

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path, text):
        f = self.work / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(text.encode('utf-8'))

    def edit(self, path, old, new):
        text = (self.work / path).read_bytes().decode('utf-8')
        self.assertEqual(text.count(old), 1, 'the test replaces a text that is not there exactly once')
        self.write(path, text.replace(old, new))

    def add(self, snippet):
        self.edit('index.html', '<p class="mit">', snippet + '<p class="mit">')

    def check(self):
        return issue_steps.check_change(self.work, self.base)

    def refused(self, part=''):
        with self.assertRaises(issue_steps.Refused) as c:
            self.check()
        self.assertIn(part, str(c.exception))


class Passes(Base):
    def test_no_change(self):
        self.assertEqual(self.check(), [])

    def test_text_change(self):
        self.edit('index.html', 'with lambda', 'with maneki nekoč &amp; lambda')
        self.assertEqual(self.check(), ['index.html'])

    def test_css_change(self):
        self.edit('css/site.css', 'margin: 0', 'margin: 1px; color: #fff')
        self.assertEqual(self.check(), ['css/site.css'])

    def test_new_page_with_the_counter(self):
        self.write('factsheet.html', PLAIN_PAGE)
        self.assertEqual(self.check(), ['factsheet.html'])

    def test_new_link_to_another_site(self):
        self.add('<a href="https://tickets.example.org/x?a=1&amp;b=2">tickets</a> <a href="mailto:a@example.org">mail</a>')
        self.assertEqual(self.check(), ['index.html'])

    def test_link_in_a_new_tab(self):
        self.add('<a href="https://example.org/" target="_blank" rel="noopener">x</a>')
        self.assertEqual(self.check(), ['index.html'])

    def test_new_local_image_and_markup(self):
        self.add('<p class="mit" lang="de">und <b>mehr</b></p><img src="press/a.jpg" srcset="press/a.jpg 2x" alt="a" width="10" height="10" loading="lazy">')
        self.assertEqual(self.check(), ['index.html'])

    def test_element_of_another_page(self):
        self.write('rider.html', PLAIN_PAGE.replace('</body>', '<button onclick="window.print()">print</button>\n</body>'))
        self.assertEqual(self.check(), ['rider.html'])


class Files(Base):
    def test_script_file(self):
        self.write('js/counter.js', '// other\n')
        self.refused('site/js/counter.js was changed')

    def test_new_file_that_is_no_page(self):
        self.write('press/x.svg', '<svg/>')
        self.refused('site/press/x.svg was changed')

    def test_page_in_a_subfolder(self):
        self.write('js/x.html', PAGE)
        self.refused('site/js/x.html was changed')

    def test_deleted_page(self):
        (self.work / 'rider.html').unlink()
        self.refused('site/rider.html was deleted')

    def test_token_in_a_page(self):
        self.edit('index.html', 'with lambda', 'with sk-ant-oat01-abcdefghijklmnopqrstuvwxyz')
        self.refused('access token')

    def test_broken_page(self):
        self.write('index.html', '<p>only this</p>\n')
        self.refused('not a complete page')

    def test_token_in_the_answer(self):
        self.write('answer.md', 'here: ghp_abcdefghijklmnopqrstuvwxyz0123456789')
        self.assertEqual(issue_steps.answer(self.work), ('', True))
        self.write('answer.md', 'changed the date.')
        self.assertEqual(issue_steps.answer(self.work), ('changed the date.', False))


class Pages(Base):
    def test_new_inline_script(self):
        self.edit('index.html', '</body>', '<script>fetch("x" + document.cookie)</script>\n</body>')
        self.refused('inline script')

    def test_changed_inline_script(self):
        self.edit('index.html', 'var x = 1;', 'var x = 2;')
        self.refused('inline script')

    def test_new_style_block(self):
        self.add('<style>p { color: red }</style>')
        self.refused('inline script or style')

    def test_new_comment(self):
        self.add('<!-- x -->')
        self.refused('comment')

    def test_comment_that_ends_early(self):
        self.add('<!-- next show --!><img src="%s"> -->' % OUT)
        self.refused()

    def test_new_event_handler(self):
        self.add('<p class="mit" onmouseover="alert(1)">x</p>')
        self.refused('<p onmouseover=')

    def test_javascript_address(self):
        self.add('<a href="javascript:alert(1)">x</a>')
        self.refused('a link with the address')

    def test_javascript_address_with_a_tab(self):
        self.add('<a href="java&#9;script:alert(1)">x</a>')
        self.refused('do not belong in an address')

    def test_data_address(self):
        self.add('<a href="data:text/html,x">x</a>')
        self.refused('a link with the address')

    def test_meta_refresh(self):
        self.edit('index.html', '<title>', '<meta http-equiv="refresh" content="0;url=%s"><title>' % OUT)
        self.refused('<meta http-equiv=')

    def test_image_from_another_server(self):
        self.add('<img src="%s" alt="">' % OUT)
        self.refused('does not point to a file of the site')

    def test_protocol_relative_image(self):
        self.add('<img src="//example.org/a.jpg" alt="">')
        self.refused('does not point to a file of the site')

    def test_srcset_from_another_server(self):
        self.add('<img src="press/a.jpg" srcset="press/a.jpg 1x, %s 2x" alt="">' % OUT)
        self.refused('does not point to a file of the site')

    def test_stylesheet_from_another_server(self):
        self.edit('index.html', '<title>', '<link rel="stylesheet" href="https://example.org/a.css"><title>')
        self.refused('does not point to a file of the site')

    def test_other_local_stylesheet(self):
        self.edit('index.html', '<title>', '<link rel="stylesheet" href="js/other.js"><title>')
        self.refused('a new <link>')

    def test_script_from_another_server(self):
        self.edit('index.html', '<title>', '<script src="https://example.org/a.js"></script><title>')
        self.refused('does not point to a file of the site')

    def test_new_local_script(self):
        self.write('x.html', PLAIN_PAGE.replace('js/counter.js', 'js/other.js'))
        self.refused('a new <script>')

    def test_link_to_a_missing_file(self):
        self.add('<a href="factsheet.html">x</a>')
        self.refused('does not point to a file of the site')

    def test_link_out_of_the_site(self):
        (self.work.parent / 'README.md').write_bytes(b'readme\n')
        self.add('<a href="../README.md">x</a>')
        self.refused('does not point to a file of the site')

    def test_attribute_value(self):
        self.add('<img src="press/a.jpg" alt="" width="100%">')
        self.refused('has a value that is not allowed')

    def test_duplicate_attribute(self):
        self.add('<a href="rider.html" href="rider.html">x</a>')
        self.refused('twice')

    def test_processing_instruction(self):
        self.add('<?xml version="1.0"?>')
        self.refused('declaration or processing instruction')

    def test_elements_that_are_never_added(self):
        for snippet in ('<iframe src="rider.html"></iframe>', '<iframe srcdoc="x"></iframe>', '<base href="rider.html">',
                        '<video poster="%s"></video>' % OUT, '<input type="image" src="%s">' % OUT,
                        '<table background="%s"></table>' % OUT, '<form action="%s"></form>' % OUT,
                        '<a href="#" ping="%s">x</a>' % OUT, '<svg><image href="%s"/></svg>' % OUT,
                        '<svg><a xlink:href="javascript:alert(1)">x</a></svg>',
                        '<svg><script xlink:href="data:text/javascript,alert(1)"/></svg>',
                        '<math><mi xlink:href="%s">x</mi></math>' % OUT, '<object data="%s"></object>' % OUT,
                        '<embed src="%s">' % OUT, '<audio src="%s"></audio>' % OUT, '<source src="%s">' % OUT,
                        '<p style="background:url(%s)">x</p>' % OUT, '<p style="background:url(&#104;ttps://example.org/a)">x</p>',
                        '<p style="background-image:image-set(\'%s\' 1x)">x</p>' % OUT,
                        '<p class="mit" style="color:red">x</p>', '<a href="rider.html" target="_top">x</a>', '<a href="rider.html" rel="opener">x</a>',
                        '<button onclick="alert(1)">x</button>', '<img src="press/a.jpg" onerror="alert(1)">',
                        '<link rel="preload" href="%s">' % OUT, '<meta name="referrer" content="unsafe-url">'):
            with self.subTest(snippet=snippet):
                shutil.rmtree(self.work)
                shutil.copytree(self.base, self.work)
                self.add(snippet)
                self.refused()


class Net(unittest.TestCase):
    """The second net, alone: markup the parser might read as harmless."""

    def setUp(self):
        self.known = issue_steps.parse(PAGE)
        self.known.texts = [PAGE]
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_net(self):
        site = pathlib.Path(self.tmp.name)
        for text, part in (('&lt;svg', '"<svg"'),('&lt;iframe', '"<iframe"'), ('java script:', '"javascript:"'),
                           ('x url( y', '"url("'), ("a ' onfocus = b", 'event handler'), ('&lt;script', 'two ways'),
                           ('&lt;!--', 'two ways')):
            with self.subTest(text=text):
                new = PAGE.replace('with lambda', text)
                with self.assertRaises(issue_steps.Refused) as c:
                    issue_steps.check_page('site/index.html', new, PAGE, self.known, site)
                self.assertIn(part, str(c.exception))


class Stylesheet(Base):
    def test_css_from_another_server(self):
        self.edit('css/site.css', 'margin: 0', 'margin: 0; background: url( "%s" )' % OUT)
        self.refused('a new address in url')

    def test_css_new_local_address(self):
        self.edit('css/site.css', 'margin: 0', 'margin: 0; background: url(../press/a.jpg)')
        self.refused('a new address in url')

    def test_css_tricks(self):
        for rule in ('@import "other.css";', 'p { background: image-set("%s" 1x) }' % OUT,
                     'p { background: url("\\68 ttps://example.org/a") }', '@\\69mport "https://example.org/a.css";',
                     'p { background: -webkit-image-set("a.png" 1x) }', 'p { content: "//example.org" }',
                     'p { width: expression(alert(1)) }', '/* open', 'p { background: URL(%s) }' % OUT):
            with self.subTest(rule=rule):
                self.write('css/site.css', CSS + rule + '\n')
                self.refused()


class Finish(Base):
    """The step "finish", with the calls to git and gh recorded instead of made."""

    def finish(self, title):
        tmp = pathlib.Path(self.tmp.name)
        root, out, runner = tmp / 'root', tmp / 'out', tmp / 'runner'
        shutil.copytree(self.base, root / 'site')
        shutil.copytree(self.work, out / 'site')
        (out / 'answer.md').write_text('changed the date.', encoding='utf-8')
        runner.mkdir()
        calls = []

        def run(*args, check=True):
            calls.append(args)
            return types.SimpleNamespace(stdout='abc123\n', stderr='', returncode=0)

        values = {'GITHUB_WORKSPACE': str(root), 'CLAUDE_OUT': str(out), 'RUNNER_TEMP': str(runner), 'ISSUE': '7',
                  'GITHUB_REPOSITORY': 'a/b', 'GITHUB_OUTPUT': str(runner / 'output'), 'GITHUB_SERVER_URL': 'https://github.com',
                  'GITHUB_RUN_ID': '1'}
        with mock.patch.dict('os.environ', values), mock.patch.object(issue_steps, 'run', run), \
                mock.patch.object(issue_steps, 'issue', lambda: {'title': title, 'body': ''}):
            issue_steps.cmd_finish()
        return calls, (runner / 'comment.md').read_text(encoding='utf-8'), (runner / 'message.txt').read_text(encoding='utf-8')

    def test_answers_and_leaves_the_issue_open(self):
        self.edit('index.html', 'with lambda', 'with x')
        calls, comment, message = self.finish('show: 14.02.2027')
        gh = [c[1:3] for c in calls if c[0] == 'gh']
        self.assertEqual(gh, [('issue', 'comment')])
        self.assertIn('changed the date.', comment)
        self.assertIn('stays open', comment)
        self.assertIn('push', [c[1] for c in calls if c[0] == 'git'])
        self.assertTrue(message.startswith('Issue #7: show: 14.02.2027\n'))

    def test_title_cannot_close_an_issue(self):
        for title in ('fixes #3', 'closes a/b#3', 'resolves GH-3', 'fix https://github.com/a/b/issues/3'):
            with self.subTest(title=title):
                rest = issue_steps.commit_message('7', title).split('Issue #7:', 1)[1]
                self.assertNotRegex(rest, r'(?i)#|gh-|/')


class RealSite(unittest.TestCase):
    """The pages of this repo pass their own check, and a text change in each goes through."""

    def test_real_site(self):
        site = pathlib.Path(__file__).resolve().parents[2] / 'site'
        pages = sorted(f.name for f in site.glob('*.html'))
        self.assertGreater(len(pages), 2)
        with tempfile.TemporaryDirectory() as tmp:
            for name in pages + ['css/site.css']:
                work = pathlib.Path(tmp) / name.replace('/', '_')
                shutil.copytree(site, work)
                with open(work / name, 'ab') as f:
                    f.write(b'\n<p class="x">maneki neko\xc4\x8d <a href="rider.html">rider</a></p>\n' if name.endswith('.html') else b'\n.x { color: #fff; }\n')
                self.assertEqual(issue_steps.check_change(work, site), [name])
            work = pathlib.Path(tmp) / 'new'
            shutil.copytree(site, work)
            shutil.copyfile(site / 'factsheet.html', work / 'new-page.html')
            self.assertEqual(issue_steps.check_change(work, site), ['new-page.html'])


if __name__ == '__main__':
    unittest.main()
