#!/usr/bin/env bash
# Excel -> website -> GitHub.
# It always updates the website on this computer first, then sends it to GitHub.
#   ./update-site.sh                   once (or double-click this file)
#   ./update-site.sh --watch           after every save in Excel
#   ./update-site.sh --local           once, only on this computer
#   ./update-site.sh --watch --local   after every save, only on this computer
cd "$(dirname "$0")" || exit 1
export PYTHONUTF8=1
git() { command git -c core.safecrlf=false "$@"; }

EXCEL="SS-Builders-Data.xlsx"
BRANCH="main"
SITE="https://deepaksinghjpr8710-png.github.io/sethsanwariyabuilder/"
LOCAL="http://127.0.0.1:8000/"

watch=; only_local=
for a in "$@"; do
  case "$a" in
    --watch) watch=1 ;;
    --local) only_local=1 ;;
    *) echo "Unknown option: $a"; exit 1 ;;
  esac
done

local_runs() { curl -s -o /dev/null -m 2 "$LOCAL"; }

publish() {
  python tools/excel_to_site.py || return 1
  if local_runs; then echo "LOCAL website updated. Refresh the page: $LOCAL"
  else echo "LOCAL files updated. To see them, run auto-update-site.sh and open $LOCAL"; fi
  [ -n "$only_local" ] && { echo "Local only. Nothing was sent to GitHub."; return 0; }

  if [ "$(git branch --show-current)" != "$BRANCH" ]; then
    echo "NOT SENT to GitHub: Git is not on the $BRANCH branch."; return 1
  fi
  if ! git cat-file -e HEAD:js/ss-site.js 2>/dev/null; then
    echo "NOT SENT to GitHub: the new website design has to be published first."; return 1
  fi

  # Only these files are sent. Other changes in the folder are left alone.
  local paths=(content/properties/properties.json content/contact.json)
  [ -n "$(ls images/properties 2>/dev/null)$(git ls-files images/properties)" ] && paths+=(images/properties)
  [ -n "$(ls images/pages 2>/dev/null)$(git ls-files images/pages)" ] && paths+=(images/pages)
  paths+=($(grep -l 'data-text="' ./*.html))   # pages with words from Excel
  paths+=('property-*.html' sitemap.xml robots.txt)   # also takes away the pages of sold properties
  git add -A -- "${paths[@]}" 2>/dev/null
  if git diff --cached --quiet -- "${paths[@]}"; then
    if git rev-parse -q --verify "origin/$BRANCH" >/dev/null && [ -z "$(git log --oneline "origin/$BRANCH..HEAD")" ]; then
      echo "Nothing new. The website already has this data."; return 0
    fi
  else
    git commit -q -m "Update website from Excel" -- "${paths[@]}" || return 1
  fi

  if git push -q origin "$BRANCH"; then
    echo "SENT to GitHub. The live website changes in a minute or two: $SITE"
  else
    echo "NOT SENT to GitHub. Check the internet and your GitHub login, then run this again."
    echo "If it says 'rejected', GitHub has newer changes. Run: git pull --rebase --autostash"
    return 1
  fi
}

fingerprint() {
  { stat -c '%Y %s' "$EXCEL" 2>/dev/null; find photos -type f -printf '%T@ %s %p\n' 2>/dev/null | sort; } | cksum
}

if [ -n "$watch" ]; then
  if ! local_runs; then  # show the local website while this window is open
    python tools/local_server.py >/dev/null 2>&1 &
    trap "kill $! 2>/dev/null" EXIT
    trap 'exit 0' INT TERM HUP
  fi
  echo "Watching $EXCEL. Every save updates the website. Close this window to stop."
  last=$(fingerprint)
  publish
  while sleep 3; do
    now=$(fingerprint)
    [ "$now" = "$last" ] && continue
    [ -f "$EXCEL" ] || continue            # Excel is in the middle of saving
    sleep 2; [ "$(fingerprint)" = "$now" ] || continue
    last=$now
    echo; echo "--- $(date '+%d %b, %H:%M:%S'): Excel was saved"
    publish
  done
fi

publish; result=$?
[ -t 0 ] && [ -z "$FROM_BAT" ] && read -r -p "Press Enter to close."
exit $result
