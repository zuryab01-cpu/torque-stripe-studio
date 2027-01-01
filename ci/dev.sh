# measures the second check: pictures that were corrected by eye, mixed with pictures that were kept
sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null 2>&1
pip install -q numpy requests pillow opencv-contrib-python-headless google-genai
cat > /tmp/keys.py <<'P'
import sys, json, random; sys.path.insert(0, "."); from studio import story; from pathlib import Path
a, b = Path(sys.argv[1]), Path(sys.argv[2]); R = {q["key"]: q for q in story.shots(story.read(a / "film.txt", raw=True)[1])}; R2 = {q["key"]: q for q in story.shots(story.read(b / "film.txt", raw=True)[1])}; A = json.loads((a / "picks.json").read_text())["auto"]; random.seed(4)
v = lambda q: (q["k"], q["a"], q["name"]); S = [k for k in R if A.get(k, {}).get("k", "gone") != "gone"]; C = [k for k in S if k not in R2 or v(R[k]) != v(R2[k])]; K = [k for k in S if k not in C]
C = random.sample(C, 56); K = random.sample(K, 56); json.dump(dict(changed=C, kept=K), open(sys.argv[3], "w")); print(*C, *K)
P
E=content/episodes
one() { # NAME BEFORE AFTER
  git checkout -q $3 -- $E/$1; rm -rf /tmp/after; cp -r $E/$1 /tmp/after; rm -rf $E/$1; git checkout -q $2 -- $E/$1; rm -f $E/$1/swap.txt
  python /tmp/keys.py $E/$1 /tmp/after out/keys-$1.json > /tmp/k; python -u -m studio.recheck test $E/$1 out/$1 $(cat /tmp/k); }
one 008-three-mile-island b112c50 b0328b8
one 007-texas-city ad4b005 da4e476
