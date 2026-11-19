"""diag_10.py — 10 productos: JSONL vs catalog_system (seller 1) vs promo.

Compara el precio base que guarda el JSONL contra el que devuelve catalog_system
y la promo, para ver dónde se desvía el monto.
"""
import json
import random
from pathlib import Path
from urllib.request import Request, urlopen
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")
SELLER = "jumboargentinav171sarmientoyalen"

state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
cookies = [c for c in state.get("cookies", []) if "vea.com.ar" in c.get("domain", "")]
header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
H = {"Accept": "*/*", "Content-Type": "application/json", "Cookie": header,
     "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}

productos = []
with open(JSONL_FILE, encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if p.get("available") and p.get("item_id"):
            productos.append(p)

conocidos = [p for p in productos if "Papel Crep" in (p.get("name") or "") or "Cargador De Pared" in (p.get("name") or "")]
resto = [p for p in productos if p not in conocidos]
random.seed(7)
muestra = (conocidos + random.sample(resto, max(0, 10 - len(conocidos))))[:10]

ids = [str(p["item_id"]) for p in muestra]
r = requests.post("https://www.vea.com.ar/_v/search-promotions",
                  json={"seller": SELLER, "skus": ids},
                  impersonate="chrome", headers=H, timeout=60)
promos = r.json().get("promotions", {}).get("generic", {}).get("promotions", {}) if r.status_code == 200 else {}

for p in muestra:
    print(f"\n=== {p['name']} ===")
    print(f"  EAN={p.get('ean')} item_id={p.get('item_id')}")
    print(f"  JSONL: price={p.get('price')} discount={p.get('discount')}")
    try:
        cat = json.loads(urlopen(Request(
            f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{p['id']}&sc={SC}",
            headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}), timeout=20).read())
        for pp in cat:
            for item in pp.get("items", []):
                for s in item.get("sellers", []):
                    if str(s.get("sellerId")) == "1":
                        off = s.get("commertialOffer", {})
                        print(f"  catalog seller1: itemId={item.get('itemId')} Price={off.get('Price')} ListPrice={off.get('ListPrice')}")
    except Exception as e:
        print(f"  catalog ERR {e}")
    promo = promos.get(str(p.get("item_id")))
    if promo:
        print(f"  promo: {promo.get('name')} | type={promo.get('categoryType')} value={promo.get('value')} eff={promo.get('effectiveDiscount')}")
    else:
        print("  promo: ninguna")
