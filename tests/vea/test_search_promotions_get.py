"""test_search_promotions_get.py — replica el GET que funcionó en el navegador.

El navegador usa Accept: text/html (no application/json). Probamos variantes + params
para ver cuál devuelve {"promotions":{"generic":{"promotions":{"<skuId>":{...}}}}}.
"""
import json
from pathlib import Path
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))

state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
cookies = [c for c in state.get("cookies", []) if "vea.com.ar" in c.get("domain", "")]
header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)

SC = CFG.get("vea_salesChannel", "34")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.vea.com.ar/_v/search-promotions"

CASES = [
    ("Accept html + sc", f"?sc={SC}", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"),
    ("sin Accept", f"?sc={SC}", None),
    ("Accept json", f"?sc={SC}", "application/json"),
    ("skus=138938", f"?sc={SC}&skus=138938", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"),
    ("skuIds=138938", f"?sc={SC}&skuIds=138938", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"),
]

for label, qs, accept in CASES:
    headers = {"User-Agent": UA, "Cookie": header, "Accept-Language": "es-AR,es;q=0.9"}
    if accept:
        headers["Accept"] = accept
    r = requests.get(BASE + qs, impersonate="chrome", headers=headers, timeout=20)
    print(f"\n=== {label} ===\nHTTP {r.status_code} | {len(r.text)} chars")
    print(r.text[:600])
