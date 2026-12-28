# Listens to the recorded takes and writes what it hears in log.txt. No sound file leaves the private draft.
. ci/setup.sh
V=content/episodes/$EPISODE/voice; mkdir -p "$V"; gh release download "$EPISODE-voice" -D "$V" --clobber
if grep -q '^voice:' "content/episodes/$EPISODE/film.txt"; then rm -f "$V/takes.json"; python -m studio.film voice "content/episodes/$EPISODE"; fi  # recorded by hand
python -u -c "from studio import voice; voice.hear('content/episodes/$EPISODE')"
