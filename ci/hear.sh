# Listens to the recorded takes and writes what it hears in log.txt. No sound file leaves the private draft.
. ci/setup.sh
V=content/episodes/$EPISODE/voice; mkdir -p "$V"; gh release download "$EPISODE-voice" -D "$V" --clobber
python -u -c "from studio import voice; voice.hear('content/episodes/$EPISODE')"
