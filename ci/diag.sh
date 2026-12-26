pip install -q requests numpy
python -u - <<'P'
import re, requests, time
U = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36'}
t = re.sub(r'\s+', ' ', requests.get('https://mixkit.co/free-sound-effects/clock/', headers=U, timeout=30).text); M = [m.start() for m in re.finditer(r'\.mp3', t)]; print(len(t), M[:8]); print(t[M[2] - 700:M[3] + 200])
time.sleep(5)
t = requests.get('https://mixkit.co/license/', headers=U, timeout=30).text; t = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t)); I = [m.start() for m in re.finditer('Sound Effects', t)]; print(len(t), I); [print('>>', t[i:i + 1500]) for i in I[:4]]
P
