pip install -q torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -q open_clip_torch pillow requests numpy
sudo apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null; date
timeout 170 python -u - <<'P'
import faulthandler, sys, time; faulthandler.dump_traceback_later(45, repeat=True); sys.path.insert(0, '.'); t = time.time()
from studio import scout, story; from pathlib import Path
g = scout.get
def get(u, **k):
    a = time.time(); r = g(u, **k); print(round(time.time() - t, 1), round(time.time() - a, 1), r is not None and r.status_code, u[-70:], flush=True); return r
scout.get = get; m, S = story.read(Path('content/episodes/003-dont-launch/film.txt')); print(round(time.time() - t, 1), 'read', flush=True)
scout.footage(S, part=(3, 30))
P
