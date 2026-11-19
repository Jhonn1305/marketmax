"""test_search_promotions.py — prueba /_v/search-promotions (regla de promo por SKU).

Si este endpoint devuelve las promociones (art coccion / -25% / effectiveDiscount),
tenemos la regla server-side y calculamos el precio con descuento sin Playwright.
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
REGION = CFG.get("vea_regionId", "")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
H = {"Accept": "application/json", "User-Agent": UA, "Cookie": header}

BASES = [
    "https://www.vea.com.ar/_v/search-promotions",
    "https://www.vea.com.ar/api/io/_v/api/intelligent-search/search-promotions",
]

def probe(url):
    try:
        r = requests.get(url, impersonate="chrome", headers=H, timeout=20)
        return r.status_code, r.text
    except Exception as e:
        return "ERR", str(e)

for base in BASES:
    for suffix, label in [("", "sin filtro"), (f"?skuId=138938", "skuId=138938"),
                          (f"?skuId=138938&sc={SC}", "skuId+sc")]:
        url = base + suffix
        code, text = probe(url)
        print(f"\n=== {label} ===\n{url}\nHTTP {code} | {len(text)} chars")
        print(text[:800])
