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
    members, the albums and the profiles of the band. A new page or a new
    album is added there by hand.
  - `press/`: files for download (promo photo in print size, the wordmark
    as SVG and PNG in pink, cream and black).
  - `fonts/`: Besley and Space Grotesk (SIL Open Font License, the two
    `OFL-*.txt` next to them), served from
    here. Apart from the page counter on the live domain, the page asks no
    other server for anything until someone plays a video.
- `teaser/`: the one page that is online on the live domain until the
  launch.
- `wrangler.jsonc`: staging on Cloudflare.
- `.github/`: the workflow that puts the site on GitHub Pages, its script
  and the test for it.
- `CLAUDE.md`: how the site is written, for anyone who changes it.

## Changing the site

Someone from the band asks for a change in the band's private repo, and it
is made there in a session with Claude. This repo has no issues: the
workflow that carried them out until 23.12.2026 is gone, its files are in
the history.

Tests: `python -m unittest discover -s .github/scripts -p "test_*.py"`.

## Online

`.github/workflows/pages.yml` puts the site on GitHub Pages. Until
24.12.2026, 00:00 in Graz, it puts `teaser/` online, from then on
`site/`, after every change of it on `main`. The launch
needs nobody: a schedule starts before midnight and waits, three more
follow during the night in case GitHub drops the first.

By hand: Actions, `pages`, "Run workflow", with `site` to go online now
or `teaser` to take the site back. The next run on its own (schedule,
change) puts the site online again: disable the workflow there if
the teaser has to stay.

`site/robots.txt` keeps search engines out of the staging. The workflow
replaces it on the live site with one that lets them in and names the
sitemap.

## Before launch

- The link to the archive points at archive.hiddenbythegrapes.com, which
  shows a teaser until the archive opens in the same night.
- The staging only changes with an upload, a push does not change it.
- `site/js/counter.js` counts page views with GoatCounter, only on
  hiddenbythegrapes.com and its subdomains, so nothing is counted before
  the launch.

The promo photo is by Christian Lach (2023).
