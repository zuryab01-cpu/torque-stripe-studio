set -e
pip install -q torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -q open_clip_torch pillow requests numpy
sudo apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null 2>&1
python -u - <<'P'
import sys, json, re; sys.path.insert(0, '.'); from studio import scout, story; from concurrent.futures import ThreadPoolExecutor; import numpy as np
W = ['flames-suddenly-burst-and-intertwine-over-a-black-background-52304', 'close-up-of-ice-melting-on-concrete-46621', 'close-up-of-a-tall-stack-of-papers-on-a-45923', 'lightning-lights-up-the-sky-during-a-storm-47268', 'a-young-construction-worker-posing-for-the-camera-23529', 'water-falling-into-a-glass-with-ice-cubes-30759']
for w in W: print('LICENCE', w[-6:], scout.free(dict(page=f'https://mixkit.co/free-stock-video/{w}/')), flush=True)
B = {}
for q in ['apple', 'red apple', 'birthday', 'kids birthday', 'party hat', 'children party', 'party horn', 'confetti', 'old man', 'grandfather', 'empty chair', 'palm trees wind', 'stamp', 'cheering kids', 'telephone']:
    s = q.replace(' ', '-')
    for u, i in re.findall(r'href="(/free-stock-video/[a-z0-9-]+-(\d+)/)"', scout.page(f'https://mixkit.co/free-stock-video/discover/{s}/')): B.setdefault(i, dict(id=f'mk:{i}', title=re.sub(r'-\d+/$', '', u.split('/')[2]).replace('-', ' '), page='https://mixkit.co' + u, small=f'https://assets.mixkit.co/videos/{i}/{i}-360.mp4', url=f'https://assets.mixkit.co/videos/{i}/{i}-720.mp4', maker='Mixkit', license='Mixkit Free License'))
B = list(B.values()); print(len(B), 'clips', flush=True)
K = {'apple': ['a hand holding a red apple', 'red apple close up'], 'hats': ['children wearing party hats', 'kids birthday party with party horns'], 'cheer': ['children cheering and clapping', 'happy kids celebrating'], 'oldman': ['old man sitting alone', 'elderly man thinking'], 'chair': ['an empty chair in a dark room', 'empty armchair by window'], 'palms': ['palm trees blowing in strong wind at night', 'palm trees in storm'], 'stamp': ['rubber stamp on document', 'hand stamping a paper'], 'phone': ['old rotary telephone', 'vintage telephone on table']}
tv = scout.etext([b['title'] for b in B]); Q = []; R = {}
for k, a in K.items():
    q = scout.etext([f'a video of {x}' for x in a]); L = [B[i] for i in np.argsort(-(tv @ q.T).max(1))[:14]]
    with ThreadPoolExecutor(6) as ex: F = list(ex.map(scout.frames, L))
    out = []
    for c, f in zip(L, F):
        if f is None: continue
        v = (scout.eimg(f[0]) @ q.T).max(1); j = int(v.argmax()); out.append({**c, 'score': round(float(v[j]), 3), 't': round((j + .5) * f[1] / len(f[0]), 2), 'dur': round(f[1], 1), '_im': f[0][j]})
    out.sort(key=lambda r: -r['score'])
    for r in out[:4]: r['ok'] = scout.free(r)
    R[k] = [r for r in out[:4] if r['ok']]; Q.append(dict(key=k, say='', a=a))
scout.sheet(Q, R, 'out/extra', per=24, cols=2, n=4); json.dump({k: [{a: b for a, b in r.items() if a != '_im'} for r in v] for k, v in R.items()}, open('out/extra.txt', 'w'))
P
