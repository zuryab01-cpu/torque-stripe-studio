# A second, slower listener for one recording, with the second of every word: "again FILE" (without .mp3). Keeps no sound.
. ci/setup.sh
pip install -q faster-whisper; mkdir -p /tmp/v; gh release download "$EPISODE-voice" -D /tmp/v --clobber -p "$1.mp3"
ffmpeg -v error -y -i "/tmp/v/$1.mp3" -ac 1 -ar 16000 -f f32le /tmp/v/x.raw
python -u - <<'P'
import numpy as np; from faster_whisper import WhisperModel
x = np.fromfile("/tmp/v/x.raw", np.float32); M = WhisperModel("medium.en", device="cpu", compute_type="int8")
S, _ = M.transcribe(x, beam_size=5, condition_on_previous_text=False, vad_filter=False, word_timestamps=True)
for s in S: print(f"{int(s.start // 60)}:{s.start % 60:04.1f}-{s.end % 60:04.1f}", s.text.strip(), f"({s.avg_logprob:.2f}, {s.no_speech_prob:.2f})", flush=True)
P
