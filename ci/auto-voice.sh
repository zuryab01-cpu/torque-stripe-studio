# The voice of a film on the autopilot. "voice: Vincent" is recorded through the API (only the parts that are missing), and every part is compared with the script.
. ci/setup.sh
E=content/episodes/$EPISODE; V=$E/voice; mkdir -p "$V"
gh release download "$EPISODE-voice" -D "$V" --clobber 2>/dev/null || true
if grep -qi '^voice: *free' "$E/film.txt"; then echo "[voice] a test with the free voice"; exit 0; fi  # recorded later by make.sh
pip install -q faster-whisper
python -u -m studio.api_voice record "$E" listen
bash ci/save.sh "$EPISODE: the parts of the voice" "$E/voice.json"
