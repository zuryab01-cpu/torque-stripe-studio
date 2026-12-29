# Decides again from a search that is finished, without searching. "rechoose RUN YEAR": RUN is the number of the Autopilot run that searched (its results stay for a day), YEAR leaves out films that are older.
set -e
E=content/episodes/$EPISODE; export SINCE=$2
sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null 2>&1
pip install -q numpy requests pillow opencv-contrib-python-headless google-genai
for w in real stock; do gh run download "$1" -R "$GITHUB_REPOSITORY" -n "found-$EPISODE-$w" -D "found/$w"; done
curl -sfL "https://raw.githubusercontent.com/$GITHUB_REPOSITORY/report-$EPISODE-choice/choices.json" -o found/before.json || rm -f found/before.json
python - "$E" <<'P'
import json, os, re, sys
from pathlib import Path
E = Path(sys.argv[1]); Y = int(os.environ["SINCE"]); P = json.loads((E / "picks.json").read_text()); M = json.loads((E / "media.json").read_text()); A, S = P["auto"], P["shots"]
old = lambda k: any(int(y) < Y for y in re.findall(r"(?:19|20)\d\d", k + " " + M.get(k, {}).get("credit", "")))
bad = [k for k, v in A.items() if v["k"] in ("gone", "old") or (v["k"] == "f" and old(v["a"][0].split("@")[0])) or (S.get(k) and S[k][0]["id"].startswith("ia:"))]
drop = {A[k]["a"][0].split("@")[0] for k in bad if A[k]["k"] == "f"}
for k in bad: A.pop(k); S.pop(k, None)
for k in drop - {v["a"][0].split("@")[0] for v in A.values() if v["k"] == "f"}: M.pop(k, None)
(E / "picks.json").write_text(json.dumps(P, indent=0, ensure_ascii=False) + "\n"); (E / "media.json").write_text(json.dumps(M, indent=0, ensure_ascii=False) + "\n"); print("to decide again:", len(bad), "| kept:", len(A), "| films left out:", sorted(drop))
P
python -u -m studio.auto choose "$E" found out
bash ci/save.sh "$EPISODE: pictures chosen again, no old films" "$E/picks.json" "$E/media.json" "$E/sounds.json"
rm -f out/choice-*.jpg  # those with a sure answer need no eye
echo "chosen again: ready"
