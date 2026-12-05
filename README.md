# hiddenbythegrapes.com

The main site of hidden by the grapes: where the songs are, a bio, a promo
photo, a video and the tech rider. The archive for the 20th anniversary is a
separate site (archive.hiddenbythegrapes.com).

## What is where

- `site/` is the whole site, plain HTML and CSS, a small script for the
  page counter (`js/counter.js`), an inline script in `index.html` that
  loads the video on click and the print button on `rider.html` and on
  the factsheets, no build step.
  - `index.html`: the page. The next show sits in the circle at the top.
  - `rider.html`: technical and hospitality rider with stage plot and input
    list.
  - `factsheet.html` and `factsheet-de.html`: the band in short, in
    English and in German (facts, the current album, discography, press
    quotes, links). They say the same, change both.
  - `imprint.html`: who runs the site, privacy, credits.
  - `press/`: files for download (promo photo in print size, the wordmark
    as SVG and PNG in pink, cream and black).
  - `fonts/`: Besley and Space Grotesk (SIL Open Font License, the two
    `OFL-*.txt` next to them), served from
    here. Apart from the page counter on the live domain, the page asks no
    other server for anything until someone plays the video.
- `wrangler.jsonc`: staging on Cloudflare.
- `.github/`: the workflow that carries out issues, its script with
  tests, and the issue forms.
- `CLAUDE.md`: how the site is written, for anyone who changes it.

## Changing the site through an issue

Open an issue (form "show" for a date, "change" for anything else), and
the workflow `issue to site` changes the pages, commits to `main`,
answers in the issue and closes it. Nobody looks at the change before it
is committed. Reopen the issue to run it again.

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
- The workflow has never carried out an issue: it is written from the
  documentation of `anthropics/claude-code-action` and waits for the
  secret. Not tried: whether the action works with a token that can
  only read, the deny rules in `settings`, `--model opus`, whether
  GitHub lets runs wait with `queue: max` (it accepts the key), the
  layout of the artifact after the download, and whether the output of
  a failed job reaches the job `report`.

## Before launch

- `site/robots.txt` keeps search engines out while this is a staging. Change
  it at launch.
- The link to the archive points at archive.hiddenbythegrapes.com, which
  does not exist until the DNS entry is set.
- `imprint.html` says nothing about the host yet.
- A commit of the issue workflow does not start other workflows, and
  GitHub Pages can only serve the folder `site/` through a workflow:
  the deploy to Pages has to be a job that the issue workflow calls.
  Until then an issue changes the repo, not a site: the staging only
  changes with an upload.
- `site/js/counter.js` counts page views with GoatCounter, only on
  hiddenbythegrapes.com and its subdomains, so nothing is counted before
  the launch.

The promo photo is by Christian Lach (2023).
