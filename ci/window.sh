# Looks closely at a few seconds of one recording: "window FILE:FROM:TO" (seconds). Prints the loudness of every 40 ms and what is heard there. Keeps no sound.
. ci/setup.sh
IFS=: read -r F A B <<< "$1"
pip install -q faster-whisper; mkdir -p /tmp/v; gh release download "$EPISODE-voice" -D /tmp/v --clobber -p "$F.mp3"
ffmpeg -v error -y -i "/tmp/v/$F.mp3" -ac 1 -ar 16000 -f f32le /tmp/v/x.raw
A=$A B=$B python -u - <<'P'
import os, numpy as np; from faster_whisper import WhisperModel
a, b = float(os.environ["A"]), float(os.environ["B"]); x = np.fromfile("/tmp/v/x.raw", np.float32)[int(a * 16000):int(b * 16000)]
e = [int(100 * np.sqrt((x[i:i + 640] ** 2).mean()) * 2) for i in range(0, len(x), 640)]
for i in range(0, len(e), 25): print(f"{a + i * .04:.2f}", " ".join(f"{q:2d}" for q in e[i:i + 25]))
for n in ("medium.en", "small.en"):
    M = WhisperModel(n, device="cpu", compute_type="int8"); S, _ = M.transcribe(x, beam_size=5, condition_on_previous_text=False, word_timestamps=True)
    for s in S: print(n, " ".join(f"{w.word.strip()}[{a + w.start:.2f}-{a + w.end:.2f} {w.probability:.2f}]" for w in s.words))
P
