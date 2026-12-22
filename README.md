# hiddenbythegrapes.com

The main site of hidden by the grapes: where the songs are, a bio, a promo
photo, two videos and the tech rider. The archive for the 20th anniversary is a
separate site (archive.hiddenbythegrapes.com).

## What is where

- `site/` is the whole site, plain HTML and CSS, a small script for the
  page counter (`js/counter.js`), an inline script in `index.html` that
  loads a video on click and the print button on `rider.html` and on
  the factsheets, no build step.
  - `index.html`: the page. The next show sits in the circle at the top, all
    shows ahead in the list below it.
  - `rider.html`: technical and hospitality rider with stage plot and input
    list.
  - `factsheet.html` and `factsheet-de.html`: the band in short, in
    English and in German (facts, the current album, discography, press
    quotes, links). They say the same, change both.
  - `imprint.html`: who runs the site, privacy, credits.
  - `sitemap.xml`: the pages for search engines. The head of every page
    except `404.html` also carries its address on the live domain
    (`canonical`) and what a shared link shows (`og:` lines, picture
    `img/share.jpg`), and `index.html` has a block `ld+json` with the
    members, the albums and the profiles of the band. An issue leaves
    these lines as they are: the check refuses a changed or a new one, but
    it does not notice a missing one. A new page made by an issue goes
    without them (copied, they would point at the page they came from). A new page or a new album is added there by hand.
  - `press/`: files for download (promo photo in print size, the wordmark
    as SVG and PNG in pink, cream and black).
  - `fonts/`: Besley and Space Grotesk (SIL Open Font License, the two
    `OFL-*.txt` next to them), served from
    here. Apart from the page counter on the live domain, the page asks no
    other server for anything until someone plays a video.
- `teaser/`: the one page that is online on the live domain until the
  launch.
- `wrangler.jsonc`: staging on Cloudflare.
- `.github/`: the workflow that puts the site on GitHub Pages, the
  workflow that carries out issues, their scripts with tests, and the
  issue forms.
- `CLAUDE.md`: how the site is written, for anyone who changes it.

## Changing the site through an issue

Open an issue (form "show" for a date, "change" for anything else), and
the workflow `issue to site` changes the pages, commits to `main`,
and answers in the issue. Nobody looks at the change before it is
committed, so the issue stays open: someone from the band looks at the
result and closes it by hand. Close and reopen the issue to run it again.

- Only people with write access to this repo can trigger it.
- Claude reads the issue and edits files, without a shell and without
  web tools, in a job whose token can only read. A second job on a
  fresh machine takes the folder `site/` from it, and
  `.github/scripts/issue_steps.py` there checks the change and does the
  rest. An issue can change the pages (`site/*.html`) and
  `site/css/site.css`, nothing else. The check is an allow list: a page
  can gain text, links, images of the site and plain markup, and what a
  page of the site already had. A refused change is not committed, the
  issue stays open with the reason.
- The check catches mistakes, it is not a wall. A review on 05.12.2026
  found three ways to get an address of another server past it (a
  comment sign inside a CSS string, removing one counted string to add
  another, markup inside the `title` of an inline SVG). They are left
  open: only the three band members can trigger the workflow, and they
  can push to this repo anyway.
- Issues are meant to be carried out one after the other (`queue: max`
  in the workflow).
- Tests: `python -m unittest discover -s .github/scripts -p "test_*.py"`.
- It needs the repo secret `CLAUDE_CODE_OAUTH_TOKEN`: run
  `claude setup-token` and store the token with
  `gh secret set CLAUDE_CODE_OAUTH_TOKEN --repo chsteiner/hiddenbythegrapes`.
  The token is valid for one year and uses the Claude subscription of
  the person who made it. Without it the run fails and says so in the
  issue.
- The workflow carried out its first two issues on 05.12.2026 (#1 and
  #2, a test and its way back, each in about a minute, `opus` resolved
  to `claude-opus-5-5`). Not tried: a refused change, a failed run and
  the job `report`, two issues at the same time (`queue: max`), and
  whether the deny rules in `settings` do anything.

## Online

`.github/workflows/pages.yml` puts the site on GitHub Pages. Until
24.12.2026, 00:00 in Graz, it puts `teaser/` online, from then on
`site/`, after every change on `main` and after every issue. The launch
needs nobody: a schedule starts before midnight and waits, three more
follow during the night in case GitHub drops the first.

By hand: Actions, `pages`, "Run workflow", with `site` to go online now
or `teaser` to take the site back. The next run on its own (schedule,
change, issue) puts the site online again: disable the workflow there if
the teaser has to stay.

`site/robots.txt` keeps search engines out of the staging. The workflow
replaces it on the live site with one that lets them in and names the
sitemap.

## Before launch

- The link to the archive points at archive.hiddenbythegrapes.com, which
  shows a teaser until the archive opens in the same night.
- The staging only changes with an upload, an issue does not change it.
- `site/js/counter.js` counts page views with GoatCounter, only on
  hiddenbythegrapes.com and its subdomains, so nothing is counted before
  the launch.

The promo photo is by Christian Lach (2023).
