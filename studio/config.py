import json, os
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text())
CACHE = Path(os.getenv("TS_CACHE") or ROOT / ".cache"); CACHE.mkdir(parents=True, exist_ok=True)
OUT = ROOT / "output"; OUT.mkdir(exist_ok=True)
SR = 48000
