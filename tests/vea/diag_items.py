"""diag_items.py — todos los items/sellers/prices de los productos Papel Crepé.

Muestra por qué slim() pudo capturar un price distinto al seller 1 (2999).
"""
import json
from pathlib import Path
from urllib.request import Request, urlopen

BASE_DIR = Path(__file__).resolve().parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")

targets = []
with open(JSONL_FILE, encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if "Papel Crep" in (p.get("name") or ""):
            targets.append(p)

for p in targets:
    print(f"\n=== {p['name']} (productId={p['id']}, item_id={p.get('item_id')}, jsonl_price={p.get('price')}) ===")
    url = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{p['id']}&sc={SC}"
    data = json.loads(urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}), timeout=20).read())
    for pp in data:
        for item in pp.get("items", []):
            print(f"  item itemId={item.get('itemId')} ean={item.get('ean')} name={item.get('name')}")
            for s in item.get("sellers", []):
                off = s.get("commertialOffer", {})
                print(f"    seller={s.get('sellerId')} ({s.get('sellerName')}) Price={off.get('Price')} IsAvailable={off.get('IsAvailable')}")
