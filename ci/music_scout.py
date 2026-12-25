"""Lists real, free-to-use music (CC BY) and lets CLAP rank it for each feeling."""
import json, re, subprocess, sys, html, urllib.parse
from pathlib import Path
import numpy as np
sys.path.insert(0, "."); from studio.scout import get, T
MOOD = {"mystery": "quiet mysterious suspense documentary background music, soft pulse", "investigation": "tense investigation documentary music, ticking pulse, building", "pressure": "dark tense suspense music with pulsing low synth, thriller", "pressure2": "intense dark thriller tension building percussion", "cold": "cold empty dark ambient drone, dread, horror atmosphere", "elegy": "sad solo piano and strings, mourning, funeral", "sorrow": "lonely sad piano, grief, quiet", "hope": "gentle hopeful emotional piano and strings, warm, tearful", "last": "solemn emotional orchestral ending, bittersweet", "investigation2": "serious documentary music, determined, dark strings"}
KM = "Long Note One|Long Note Two|Anxiety|Dark Fog|Ossuary 1 - A Beginning|Ossuary 5 - Rest|Ossuary 6 - Air|Echoes of Time v2|Deep Noise|Distant Tension|Crypto|Hitman|Interloper|Oppressive Gloom|Lightless Dawn|Shadowlands 3 - Machine|Shadowlands 4 - Breath|Unseen Horrors|The Complex|Decisions|Ghostpocalypse - 7 Master|Heart of Nowhere|Virtutes Instrumenti|Despair and Triumph|Dreams Become Real|At Rest|Touching Moments Four - Melody|Healing|Sincerely|Heartbreaking|Lasting Hope|Rising Tide|Cold Funk|Tenebrous Brothers Carnival - Prelude|Mourning Song|Dark Times|Darkest Child|Private Reflection|Volatile Reaction|Final Battle of the Dark Wizards|Static Motion|Tranquility Base|Bittersweet|Impromptu in Quarter Comma Meantone|Intrepid|Apprehension|Curse of the Scarab|Killers|Black Vortex|Clash Defiant|The Dread|Mesmerize|Gathering Darkness|Evening Fall Harp|Pensif|Relent|Constance|Moonlight Hall|Thunder Dreams|Redletter|Spider's Web|Hidden Agenda|Burnt Spirit|Prelude and Action|Industrial Music Box|Awkward Meeting|Controlled Chaos|Floating Cities".split("|")
C = [dict(title=t, maker="Kevin MacLeod", url="https://incompetech.com/music/royalty-free/mp3-royaltyfree/" + urllib.parse.quote(t) + ".mp3", page="https://incompetech.com", license="CC BY 4.0", credit=f'"{t}" Kevin MacLeod (incompetech.com), licensed under CC BY 4.0') for t in KM]
WANT = re.compile(r"dark|suspens|tension|tense|sad|melanchol|piano|ambient|drone|emotional|haunting|thriller|cold|ominous|atmospher|hope|solemn|elegy|horror|brooding|somber|sombre", re.I); n = 0
for pg in range(1, 7):
    r = get("https://www.scottbuckley.com.au/library/wp-json/wp/v2/posts", params=dict(per_page=50, page=pg))
    if r is None or not r.ok: print("scott page", pg, r and r.status_code); break
    for p in r.json():
        b = p["content"]["rendered"]; u = re.findall(r'https?://[^"\s]+?\.mp3', b); d = html.unescape(re.sub(r"<[^>]+>", " ", b))[:300]
        if u and WANT.search(d): t = html.unescape(p["title"]["rendered"]); C.append(dict(title=t, maker="Scott Buckley", url=u[0], page=p["link"], license="CC BY 4.0", about=re.sub(r"\s+", " ", d)[:160], credit=f"'{t}' by Scott Buckley - released under CC-BY 4.0. www.scottbuckley.com.au")); n += 1
print("candidates", len(C), "scott", n, flush=True)
import torch; from transformers import ClapModel, ClapProcessor; m = ClapModel.from_pretrained("laion/clap-htsat-unfused").eval(); pr = ClapProcessor.from_pretrained("laion/clap-htsat-unfused"); A, M = [], []
from concurrent.futures import ThreadPoolExecutor
def dl(c):
    f = T / ("m_" + re.sub(r"\W+", "_", c["maker"][:2] + c["title"]) + ".mp3")
    if not f.exists():
        r = get(c["url"])
        if r is None or not r.ok or len(r.content) < 200000: return None
        f.write_bytes(r.content)
    return f
with ThreadPoolExecutor(8) as ex: F = list(ex.map(dl, C))
for c, f in zip(C, F):
    if f is None: continue
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32); s = len(x) / 48000
    if s < 50: continue
    e = [round(20 * np.log10(np.sqrt((x[int(i * len(x) / 12):int((i + 1) * len(x) / 12)] ** 2).mean()) + 1e-6)) for i in range(12)]; A.append([x[int(s * p) * 48000:int(s * p) * 48000 + 480000] for p in (.12, .4, .7)]); M.append({**c, "sec": round(s), "level": e})
P = []
with torch.no_grad():
    for a in A: i = pr(text=list(MOOD.values()), audios=a, sampling_rate=48000, return_tensors="pt", padding=True); P.append(m(**i).logits_per_audio.mean(0).numpy())
P = np.array(P); P -= P.mean(0) * .6; R = {}
for k, name in enumerate(MOOD): R[name] = [dict(M[j], score=round(float(P[j, k]), 1)) for j in np.argsort(-P[:, k])[:7]]
json.dump(R, open("out/music.json", "w"), indent=1); print({k: [(q["title"], q["maker"][:5], q["sec"], q["score"]) for q in v[:6]] for k, v in R.items()})
