"""test_region_price.py — por qué VEA.py guarda un price distinto al catalog seller1.

Compara catalog_system con y sin regionId, y muestra todos los sellers.
"""
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

BASE_DIR = Path(__file__).resolve().parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")
REGION = CFG.get("vea_regionId", "")

targets = []
with open(JSONL_FILE, encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        n = p.get("name") or ""
        if "Cargador De Pared" in n or "Papel Crep" in n:
            targets.append(p)

def dump(pid, region=None):
    url = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{pid}&sc={SC}"
    if region:
        url += f"&regionId={quote(region, safe='')}"
    data = json.loads(urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}), timeout=20).read())
    for p in data:
        for item in p.get("items", []):
            for s in item.get("sellers", []):
                off = s.get("commertialOffer", {})
                print(f"    item={item.get('itemId')} seller={s.get('sellerId')} ({s.get('sellerName')}) "
                      f"Price={off.get('Price')} ListPrice={off.get('ListPrice')}")

for p in targets:
    print(f"\n=== {p['name']} (productId={p['id']}, item_id={p.get('item_id')}, jsonl_price={p.get('price')}) ===")
    print("  SIN regionId:")
    dump(p["id"])
    print("  CON regionId:")
    dump(p["id"], REGION)
