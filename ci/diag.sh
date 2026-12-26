date; pip install -q torch torchvision --index-url https://download.pytorch.org/whl/cpu; date
pip install -q open_clip_torch pillow requests numpy; date
sudo apt-get install -y -qq ffmpeg fonts-dejavu-core >/dev/null; date
timeout 200 python -u - <<'P'
import faulthandler, sys, time; faulthandler.dump_traceback_later(100, repeat=True); sys.path.insert(0, '.'); t = time.time(); p = lambda *a: print(round(time.time() - t, 1), *a, flush=True)
from studio import scout; p('import'); L = scout.mixkit('man driving car hands'); p('mixkit', len(L)); scout.clip(); p('clip'); q = scout.etext(['a video of a man driving a car']); p('text'); f = [scout.frames(c) for c in L[:6]]; p('frames', [x and x[1] for x in f]); e = [scout.eimg(x[0]) for x in f if x]; p('img', [float((a @ q.T).max()) for a in e])
P
