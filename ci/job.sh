set -e
mkdir -p out
pip install -q torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install -q open_clip_torch "transformers<5" librosa pillow requests numpy soundfile
sudo apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null || true
(python -u ci/music_scout.py > out/music.log 2>&1 || true) &
python -u - > out/scout.log 2>&1 <<'P' || true
import json,sys; sys.path.insert(0,'.')
from studio import story,scout
m,S=story.read('content/episodes/003-dont-launch/film.txt'); Q,R=scout.footage(S); scout.sheet(Q,R,'out/shots')
json.dump({k:[{a:b for a,b in r.items() if a!='_im'} for r in v] for k,v in R.items()},open('out/shots.json','w'),indent=0)
X=list(dict.fromkeys(k['a'][0] for s in S for l in s['lines'] for k in l['marks'] if k['k']=='x')); json.dump(scout.sounds(X),open('out/sounds.json','w'),indent=0)
P
wait
