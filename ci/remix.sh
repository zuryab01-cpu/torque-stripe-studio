# New music under a finished film: the picture and the voice stay exactly as they are. Needs music.json with tracks from the YouTube Audio Library (or {} for the list in content/music.json).
. ci/voice.sh
set -eo pipefail
E=content/episodes/$EPISODE; W=work/$EPISODE; mkdir -p .cache/music "$W" /tmp/old out; gh release download music -D .cache/music --clobber; echo "music files: $(ls .cache/music | wc -l)"
T=$(gh api "repos/$GITHUB_REPOSITORY/releases?per_page=100" --jq "[.[] | select(.draft and .name == \"$EPISODE\")] | sort_by(.created_at, .id) | last | .id"); echo "the finished film is draft $T"
gh api "repos/$GITHUB_REPOSITORY/releases/$T" --jq '.created_at, (.assets[] | select(.name | test("film.mp4|captions.srt|thumbnail")) | "\(.id) \(.name) \(.size)")' | tee /tmp/old/list.txt
grep -E "film.mp4|captions.srt|thumbnail" /tmp/old/list.txt | while read -r A N Z; do curl -sfL -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/octet-stream" "https://api.github.com/repos/$GITHUB_REPOSITORY/releases/assets/$A" -o "/tmp/old/$N"; done
python -u -m studio.film plan "$E"; python -u -m studio.film sound "$E"
python -u - "$EPISODE" <<'P'
import json, subprocess, sys, numpy as np
W = f"work/{sys.argv[1]}"; d = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", "/tmp/old/film.mp4"])); P = json.load(open(W + "/plan.json")); print(f"old film {d:.2f} s, new sound {P['dur']:.2f} s")
if abs(d - P["dur"]) > .5: raise SystemExit("STOPPED: the new sound and the finished picture do not have the same length.")
rd = lambda f, a, b: np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a), "-t", str(b), "-i", f, "-ac", "1", "-ar", "8000", "-af", "highpass=f=250,lowpass=f=3400", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
bad = 0
for k in range(1, 12):  # is every word still under its own picture? the two voices are laid over each other at eleven places
    a = d * k / 12; x, y = rd("/tmp/old/film.mp4", a, 12), rd(W + "/mix.wav", a, 12); n = min(len(x), len(y)); F = np.fft.irfft(np.fft.rfft(x[:n], 2 * n) * np.conj(np.fft.rfft(y[:n], 2 * n))); i = int(np.argmax(np.abs(F))); lag = (i if i < n else i - 2 * n) / 8; c = float(np.abs(F[i]) / (np.linalg.norm(x[:n]) * np.linalg.norm(y[:n]) + 1e-9)); print(f"{a:7.0f} s  shift {lag:6.1f} ms  same {c:.2f}"); bad += abs(lag) > 60
if bad > 2: raise SystemExit("STOPPED: the voice is not where it was.")
P
ffmpeg -v error -y -i /tmp/old/film.mp4 -i "$W/mix.wav" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -ar 48000 -shortest -movflags +faststart "$W/film.mp4"
python -m studio.pack "$E" > /dev/null; cp "$W/youtube.txt" out/; cp /tmp/old/captions.srt /tmp/old/thumbnail-*.jpg out/ 2>/dev/null || true
ffmpeg -hide_banner -nostats -i "$W/film.mp4" -vn -af ebur128=peak=true -f null - 2>&1 | tail -14 | grep -E "I:|LRA:|Peak:"; ffprobe -v error -show_entries stream=codec_name,width,height,duration -of csv=p=0 "$W/film.mp4"; sed -n '/^MUSIC/,/^$/p' out/youtube.txt
gh release create "$EPISODE-sound-$(date +%m%d-%H%M)" --draft --title "$EPISODE" --notes "The same film, same picture and same voice, with new music from the YouTube Audio Library only. Use this one. The music lines in youtube.txt are new too." "$W/film.mp4" $(ls out/*.jpg out/*.txt out/*.srt | grep -v log.txt)
echo "remix: ready"
