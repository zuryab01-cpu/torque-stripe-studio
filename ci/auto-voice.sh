# The voice of a film on the autopilot. "voice: Vincent" is recorded through the API (only the parts that are missing), and every part is compared with the script.
if grep -qx "$EPISODE" ci/hold.txt 2>/dev/null; then echo "STOPPED: $EPISODE is on hold (ci/hold.txt). Its pictures and sounds are chosen and kept. Take it off that list and start it again when the owner says so."; exit 1; fi
. ci/setup.sh
E=content/episodes/$EPISODE; V=$E/voice; mkdir -p "$V"
gh release download "$EPISODE-voice" -D "$V" --clobber 2>/dev/null || true
if grep -qi '^voice: *free' "$E/film.txt"; then echo "[voice] a test with the free voice"; exit 0; fi  # recorded later by make.sh
if [ ! -d "$E/record" ] && ! grep -qi '^voice: *gemini' "$E/film.txt"; then  # the texts to read, one file for each recording, named like the recording
  python -m studio.film script "$E"; mkdir -p "$E/record"; cp "work/$EPISODE/record/"*.txt "$E/record/"
  bash ci/save.sh "$EPISODE: the texts to record" "$E/voice.json" "$E/record/"*.txt
fi
pip install -q faster-whisper
if grep -qi '^voice: *gemini' "$E/film.txt"; then  # the free acted voice: nobody is needed. The exit code 75 means that the free takes of today are used up
  rm -f "$V/takes.json"; bash ci/voice.sh || exit $?
  python -u -W ignore -m studio.api_voice acted "$E"; gh release upload "$EPISODE-voice" "$V"/*.wav "$V/takes.json" "$V/check.json" --clobber; echo "voice: recorded and compared with the script"; exit 0
fi
python -u -m studio.api_voice record "$E" listen
bash ci/save.sh "$EPISODE: the parts of the voice" "$E/voice.json"
