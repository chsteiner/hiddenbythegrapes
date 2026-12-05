# hiddenbythegrapes.com

The main site of hidden by the grapes: where the songs are, a bio, a promo
photo, a video and the tech rider. The archive for the 20th anniversary is a
separate site (archive.hiddenbythegrapes.com).

## What is where

- `site/` is the whole site, plain HTML and CSS, a small script for the
  page counter (`js/counter.js`), an inline script in `index.html` that
  loads the video on click and the print button on `rider.html`, no build
  step.
  - `index.html`: the page. The next show sits in the circle at the top.
  - `rider.html`: technical and hospitality rider with stage plot and input
    list.
  - `imprint.html`: who runs the site, privacy, credits.
  - `press/`: files for download (promo photo in print size, the wordmark
    as SVG and PNG in pink, cream and black).
  - `fonts/`: Besley and Space Grotesk (SIL Open Font License, the two
    `OFL-*.txt` next to them), served from
    here. Apart from the page counter on the live domain, the page asks no
    other server for anything until someone plays the video.
- `wrangler.jsonc`: staging on Cloudflare.

## Before launch

- `site/robots.txt` keeps search engines out while this is a staging. Change
  it at launch.
- The link to the archive points at archive.hiddenbythegrapes.com, which
  does not exist until the DNS entry is set.
- Still missing: factsheet.
- `imprint.html` says nothing about the host yet.
- `site/js/counter.js` counts page views with GoatCounter, only on
  hiddenbythegrapes.com and its subdomains, so nothing is counted before
  the launch.

The promo photo is by Christian Lach (2023).
