"""Free Gemini API (Google AI Studio key, no billing). Text or images in, JSON out.
Free limits seen in December 2026: about 20 requests a day on Flash and 500 on Flash-Lite, so writing uses Flash
and looking at footage uses Flash-Lite. If a model is retired the next one in the list is used by itself."""
import json, os, re, time
MODELS = {"write": ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-flash-latest", "gemini-3.5-flash-lite"], "look": ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-lite-latest", "gemini-3.8-flash"]}
for k in MODELS:
    if os.getenv(f"GEMINI_{k.upper()}_MODEL"): MODELS[k].insert(0, os.environ[f"GEMINI_{k.upper()}_MODEL"])
_c = None; _dead = set(); used = {}


def client():
    global _c
    if _c is None:
        key = os.getenv("GEMINI_API_KEY")
        if not key: raise SystemExit("GEMINI_API_KEY is missing. Get a free key at aistudio.google.com and add it under Settings > Secrets and variables > Actions.")
        from google import genai; from google.genai import types
        _c = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=600_000, api_version="v1beta", retry_options=types.HttpRetryOptions(attempts=1)))
    return _c


def ask(prompt, images=(), kind="write", temperature=.6, tries=4):
    from google.genai import types
    parts = [prompt] + [b if isinstance(b, str) else types.Part.from_bytes(data=b, mime_type="image/jpeg") for b in images]; last = None  # words and pictures may take turns
    for m in [m for m in MODELS[kind] if m not in _dead]:
        for a in range(tries):
            try:
                r = client().models.generate_content(model=m, contents=parts, config=types.GenerateContentConfig(response_mime_type="application/json", temperature=temperature)); used[m] = used.get(m, 0) + 1
                return json.loads(re.sub(r"^```(?:json)?|```$", "", (r.text or "").strip(), flags=re.M).strip())
            except json.JSONDecodeError as e: last = e; print("[gemini] reply was not valid JSON, asking again"); continue
            except Exception as e:
                last = e; s = str(e)
                if "404" in s or "NOT_FOUND" in s or "no longer available" in s: print(f"[gemini] {m} is retired, moving on"); _dead.add(m); break
                if "PerDay" in s or "per day" in s.lower(): print(f"[gemini] {m}: today's free requests are used up"); _dead.add(m); break
                w = 15 * (a + 1) + (30 if "429" in s else 0); print(f"[gemini] {m}: {s[:110]} (waiting {w}s)", flush=True); time.sleep(w)
    raise SystemExit(f"Gemini did not answer on any free model: {str(last)[:300]}\nFree limits reset at midnight Pacific time. Run it again after that.")
