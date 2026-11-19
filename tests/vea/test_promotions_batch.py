"""test_promotions_batch.py — POST /_v/search-promotions con el body EXACTO.

Body: {"seller":"jumboargentinav171sarmientoyalen","skus":["<skuId>", ...]}
Probamos 1 SKU y un batch para confirmar si devuelve promos de varios de una vez.
"""
import json
from pathlib import Path
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"

state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
cookies = [c for c in state.get("cookies", []) if "vea.com.ar" in c.get("domain", "")]
cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)

SELLER = "jumboargentinav171sarmientoyalen"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
H = {
    "Accept": "*/*",
    "Accept-Language": "es-AR,es;q=0.9",
    "Content-Type": "application/json",
    "Referer": "https://www.vea.com.ar/",
    "Origin": "https://www.vea.com.ar",
    "User-Agent": UA,
    "Cookie": cookie_header,
}
URL = "https://www.vea.com.ar/_v/search-promotions"

def post(skus):
    r = requests.post(URL, json={"seller": SELLER, "skus": skus},
                      impersonate="chrome", headers=H, timeout=20)
    print(f"HTTP {r.status_code} | {len(r.text)} chars")
    if r.status_code != 200:
        print(r.text[:300])
        return None
    return r.json()

def dump_promos(d):
    g = d.get("promotions", {}).get("generic", {}).get("promotions", {})
    print(f"promos devueltas: {len(g)}")
    for k, v in g.items():
        print(f"  sku {k}: {v.get('name')} | effectiveDiscount={v.get('effectiveDiscount')}")
    return g

print("=== 1 SKU (Tostador 138938) ===")
d = post(["138938"])
if d: dump_promos(d)

print("\n=== Batch de SKUs conocidos ===")
skus = ["138938", "10276", "42125", "31495", "32547", "10277"]
d = post(skus)
if d: dump_promos(d)
