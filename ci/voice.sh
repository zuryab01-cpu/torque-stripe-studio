# Records the voice, and keeps every finished take in a private draft called EPISODE-voice, so it can go on tomorrow when the free limit is reached.
case "$1" in [0-9]*) export TAKES=$1;; esac  # "voice 1" records one new take and stops, to hear whether it works
. ci/setup.sh
set +e
V=content/episodes/$EPISODE/voice; mkdir -p "$V"
if [ ! -f "$V/takes.json" ]; then
  gh release download "$EPISODE-voice" -D "$V" --clobber 2>/dev/null
  python -u -m studio.film voice "content/episodes/$EPISODE"; OK=$?
  if [ -z "$NORELEASE" ] && { ! grep -q '^voice:' "content/episodes/$EPISODE/film.txt" || grep -qiE '^voice: *(free|gemini)' "content/episodes/$EPISODE/film.txt"; }; then  # a film recorded by hand has its files in that draft already
  gh release view "$EPISODE-voice" >/dev/null 2>&1 || gh release create "$EPISODE-voice" --draft --title "$EPISODE voice" --notes "Recorded takes. Listen, and replace any of them with a better recording under the same name."
  ls "$V"/*.wav >/dev/null 2>&1 && gh release upload "$EPISODE-voice" "$V"/*.wav "$V/takes.json" --clobber
  fi
  [ $OK -eq 0 ] || exit $OK
fi
set -e
echo "voice: ready"
