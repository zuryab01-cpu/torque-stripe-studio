# Proves that a film of about 40 minutes can be built: the Challenger script five times in a row, with the backup voice.
set -e
python - <<'P'
import re, shutil; from pathlib import Path
A, B = Path("content/episodes/003-dont-launch"), Path("content/episodes/000-long"); B.mkdir(exist_ok=True); t = (A / "film.txt").read_text(); H, *S = re.split(r"(?m)^(?=== )", t); T = [s for s in S if s.startswith("== title")][0]; E = [s for s in S if s.startswith("== end")][0]; M = [s for s in S if s not in (T, E)]
(B / "film.txt").write_text(H + M[0] + T + "".join(re.sub(r"^== (\w+)", rf"== \g<1>{n}", s) for n in range(1, 6) for s in M[1:]) + E)
for f in ("media.json", "music.json"): shutil.copy(A / f, B / f)
(B / "picks.json").write_text('{"shots":{}}')
P
free -g | head -2; ( while sleep 60; do free -m | awk 'NR==2{print "memory used MB", $3}'; done ) &
unset GEMINI_API_KEY; export NORELEASE=1; EPISODE=000-long bash ci/make.sh; date; df -h / | tail -1
