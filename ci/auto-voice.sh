# The voice of a film on the autopilot. "voice: Vincent" is recorded through the API (only the parts that are missing), and every part is compared with the script.
if grep -qx "$EPISODE" ci/hold.txt 2>/dev/null; then echo "STOPPED: $EPISODE is on hold (ci/hold.txt). Its pictures and sounds are chosen and kept. Take it off that list and start it again when the owner says so."; exit 1; fi
. ci/setup.sh
E=content/episodes/$EPISODE; V=$E/voice; mkdir -p "$V"
gh release download "$EPISODE-voice" -D "$V" --clobber 2>/dev/null || true
if grep -qi '^voice: *free' "$E/film.txt"; then echo "[voice] a test with the free voice"; exit 0; fi  # recorded later by make.sh
if [ ! -d "$E/record" ]; then  # the texts to read, one file for each recording, named like the recording
  python -m studio.film script "$E"; mkdir -p "$E/record"; cp "work/$EPISODE/record/"*.txt "$E/record/"
  bash ci/save.sh "$EPISODE: the texts to record" "$E/voice.json" "$E/record/"*.txt
fi
pip install -q faster-whisper
python -u -m studio.api_voice record "$E" listen
bash ci/save.sh "$EPISODE: the parts of the voice" "$E/voice.json"
