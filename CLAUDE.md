# hiddenbythegrapes.com

The main site of the band hidden by the grapes (Graz). `README.md` says what
is where. This file says how the site is written, for anyone who changes
it, also for the workflow that carries out issues.

## The site

- Plain HTML and CSS in `site/`, no build step. A page is a file, a change
  is an edit.
- The page loads nothing from another server, except the page counter on
  the live domain and a video once someone presses play. Do not add
  scripts, frames, fonts, images or styles from elsewhere.
- Do not change `site/js/`, `site/fonts/`, `site/press/`, `site/img/`,
  `site/robots.txt`, `.github/` or `wrangler.jsonc` unless the band asks
  for exactly that in a session with one of them. An issue never changes
  them.
- The names and the address in `imprint.html` change only when the request
  gives the new wording.

## Issues

Only a person closes an issue, by hand, after looking at the change. The
workflow and every session answer in the issue and leave it open. No commit
message and no pull request has close, fix or resolve, in any form, before
the number of an issue: GitHub would close the issue on its own.

## What an issue can change

The workflow checks every change with an allow list
(`.github/scripts/issue_steps.py`) and refuses the whole change if one
part does not pass. Through an issue:

- Only `site/*.html` and `site/css/site.css` change. No file is deleted.
- A page gains text, plain markup (`p`, `h2`, `ul`, `table`, `a`, `img`
  and the like) with `class`, `id` and `lang`, links, and images that are
  already in `site/`. Elements that a page of the site already has can be
  used again as they are.
- Do not write a new `style` attribute, comment, inline script, inline
  SVG or form: the check refuses them, unless the element is one a page already
  has, unchanged. A look that needs CSS goes into a class in `site.css`.
  The only script a page can load is `js/counter.js`.
- Do not add a `url(…)`, an `@import` or a backslash to the stylesheet.

If the request needs more than that, change nothing and say so in the
answer.

## Writing

- English, all lowercase, also in headings and at the start of sentences.
  Exceptions: the album OPUS, song titles in quotation marks as the band
  writes them, and the German bio, which is written in normal German.
- Short and plain, the way the band talks. No marketing words.
- Other bands are spelled the way they spell themselves: maneki nekoč with
  č, interstellar bungalow, lambda.
- Dates: `30.01.` in the circle with the year on its own line, `30.01.2027`
  in running text.
- No dash as punctuation and no middle dot as a separator: a comma, a
  colon or a new sentence.

## The next show

`index.html` shows the next show in the circle at the top: the lines
`was`, `tag`, `jahr` and `ort`. The list `shows` below the stage has every show
ahead, also the one in the circle, earliest first.

- `ort` is the name of the night, if it has one, then a line break, then
  venue and city: `20 years of grapes<br>sub, graz`. Without a name only
  venue and city.
- A line of the list, with `small` inside `p`:
  `<li><b>14.02.2027</b><p>name of the night, kapu, linz<small>with a, b and c</small></p></li>`.
  No name: only venue and city. No other bands: no `small`.
- More than one show ahead: the circle shows the earliest.
- A show that is over is removed from the list. If none is left, the circle
  says `next show` in `was`, `tba` in `tag`, nothing in `jahr` and
  `booking: see contact` in `ort`, and the list has the one line
  `<li><b>tba</b><p>nothing announced right now</p></li>`.
- The comment above the stage stays.

## Releases

The section `listen` shows the current album and the latest single, cover
and title linked to their page on bandcamp once there is one. When a
newer one takes the place of either, the old one moves into the list
`releases` under "more releases", newest first, with its cover, its date and
the link to its page on bandcamp.

## Before you finish

- Open the page you changed and read the part around your change.
- Links to files of the site must point to files that exist.
- Links to another site open in a new tab: `target="_blank" rel="noopener"`.
- `README.md` lists what is where and what is missing before the launch:
  keep it true when you add or remove a page.
