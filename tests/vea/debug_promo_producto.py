"""debug_promo_producto.py <id_o_ean> — diagnostico de un producto con descuento raro.

Muestra: JSONL (price/discount/item_id), catalog_system fresco (Price/ListPrice/itemId)
y la promo de /_v/search-promotions para ese itemId.
"""
import json
import sys
from pathlib import Path
from urllib.request import Request, urlopen
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")
SELLER = "jumboargentinav171sarmientoyalen"

if len(sys.argv) < 2:
    print("Uso: debug_promo_producto.py <id_o_ean>")
    sys.exit(1)
arg = sys.argv[1]

item_id = pid = None
with open(JSONL_FILE, encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        nombre = (p.get("name") or "").lower()
        if p.get("id") == arg or p.get("ean") == arg or arg.lower() in nombre:
            pid = p["id"]
            item_id = p.get("item_id")
            print("=== JSONL ===")
            for k in ("id", "item_id", "name", "price", "discount", "promo_name", "ean"):
                print(f"  {k}: {p.get(k)}")
            break
if not pid:
    print("No encontrado en JSONL")
    sys.exit(1)

print("\n=== catalog_system fresco ===")
url = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{pid}&sc={SC}"
cat = json.loads(urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}), timeout=20).read())
for pp in cat:
    for item in pp.get("items", []):
        for s in item.get("sellers", []):
            off = s.get("commertialOffer", {})
            print(f"  itemId={item.get('itemId')} seller={s.get('sellerId')} ({s.get('sellerName')}) "
                  f"Price={off.get('Price')} ListPrice={off.get('ListPrice')}")

print("\n=== promo ===")
state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
cookies = [c for c in state.get("cookies", []) if "vea.com.ar" in c.get("domain", "")]
header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
r = requests.post("https://www.vea.com.ar/_v/search-promotions",
                  json={"seller": SELLER, "skus": [str(item_id)]},
                  impersonate="chrome",
                  headers={"Accept": "*/*", "Content-Type": "application/json",
                           "Cookie": header, "User-Agent": "Mozilla/5.0"}, timeout=20)
print(f"  HTTP {r.status_code}: {r.text[:500]}")
