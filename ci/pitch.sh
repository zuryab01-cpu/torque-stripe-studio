# Measures the recordings of one film: how high and how loud the voice is, every 2 seconds. Finds places where it suddenly sounds different. Reads the private draft, keeps no sound.
sudo apt-get install -y -qq ffmpeg >/dev/null 2>&1 || { sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg >/dev/null 2>&1; }
pip install -q numpy
mkdir -p /tmp/v; gh release download "$EPISODE-voice" -D /tmp/v --clobber
python -u - <<'P'
import glob, os, subprocess, numpy as np
R = 16000
for f in sorted(glob.glob("/tmp/v/*.mp3")):
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "1", "-ar", str(R), "-f", "f32le", "-"], capture_output=True).stdout, np.float32); n = 800; H = []; t = []; L = []
    for i in range(0, len(x) - n, 320):
        a = x[i:i + n] - x[i:i + n].mean(); e = np.sqrt((a ** 2).mean())
        if e < .02: continue
        s = np.fft.irfft(np.abs(np.fft.rfft(a * np.hanning(n), 2048)) ** 2); lo, hi = R // 300, R // 55; k = lo + int(np.argmax(s[lo:hi]))
        if s[k] > .45 * s[0]: H.append(R / k); t.append(i / R); L.append(20 * np.log10(e))
    H, t, L = map(np.array, (H, t, L)); m = np.median(H); l = np.median(L); row = []
    for a in np.arange(0, len(x) / R, 2):
        q = (t >= a) & (t < a + 2)
        if q.sum() > 15: row.append((a, 12 * np.log2(np.median(H[q]) / m), np.median(L[q]) - l))
    print(os.path.basename(f), f"{m:.0f} Hz, loudness {l:.1f} dB", "| different:", [(f"{int(a // 60)}:{int(a % 60):02d}", f"{p:+.0f} half tones", f"{v:+.0f} dB") for a, p, v in row if abs(p) > 4 or abs(v) > 5])
P
