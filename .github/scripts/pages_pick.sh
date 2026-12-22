#!/usr/bin/env bash
# Prints what GitHub Pages gets: "teaser" before LAUNCH, "site" from then on.
# WHAT (auto, teaser, site) comes from the button and overrules the clock.
# A scheduled run that starts up to an hour early waits for LAUNCH.
# NOW and SLEEP are only there for the tests.
set -euo pipefail

what=${WHAT:-auto}
case "$what" in
  teaser | site) echo "$what"; exit 0 ;;
  auto) ;;
  *) echo "unknown WHAT: $what" >&2; exit 1 ;;
esac

launch=$(date -d "$LAUNCH" +%s)
left=$((launch - ${NOW:-$(date +%s)}))
if [ "$left" -gt 0 ] && [ "$left" -le 3600 ] && [ "${EVENT:-}" = schedule ]; then
  echo "waiting $left seconds for $LAUNCH" >&2
  ${SLEEP:-sleep} "$left" >&2
  left=0
fi
if [ "$left" -le 0 ]; then echo site; else echo teaser; fi
