# The whole film on GitHub: voice, plan, picture, sound, thumbnails, description. The finished film waits under Releases as a draft only the owner can see.
set -e
if [ "$1" = test ]; then export NORELEASE=1; fi  # "make test" builds everything but makes no draft
. ci/voice.sh
E=content/episodes/$EPISODE; W=work/$EPISODE
trap 'cp $W/check-*.jpg out/ 2>/dev/null || true' EXIT  # the sheets come even when a later step fails
mkdir -p .cache/music; gh release download music -D .cache/music --clobber 2>/dev/null && echo "music: from the private draft" || echo "music: no private draft yet"
python -u -m studio.film all "$E"
[ -f "$E/thumbs.json" ] && python -m studio.thumb "$E"
[ -f "$E/about.json" ] && python -m studio.pack "$E" > /dev/null
cp "$W"/check-*.jpg out/; for f in youtube.txt captions.srt thumbnail-1.jpg thumbnail-2.jpg thumbnail-3.jpg; do [ -f "$W/$f" ] && cp "$W/$f" out/; done
N=(--notes "The finished film. Watch it once before you upload it."); if [ -n "$AUTO" ]; then python -u -m studio.auto check "$E" out; N=(--notes-file out/report.md); fi
T="$EPISODE"; grep -qi '^voice: *free' "$E/film.txt" && T="TEST $EPISODE (free voice)"
[ -n "$NORELEASE" ] || gh release create "$EPISODE-$(date +%m%d-%H%M)" --draft --title "$T" "${N[@]}" "$W/film.mp4" $(ls out/*.jpg out/*.txt out/*.srt | grep -v log.txt)
[ $(stat -c %s "$W/film.mp4") -lt 40000000 ] && cp "$W/film.mp4" out/ || true
echo "film: ready"
