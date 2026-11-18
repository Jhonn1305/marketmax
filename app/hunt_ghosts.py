import json
import random
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")
REGION_ID = CFG.get("vea_regionId", "")
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

H_CON_COOKIE = {
    "User-Agent": "Mozilla/5.0", 
    "Accept": "application/json",
    "Cookie": f"vtex_segment={SEGMENT_COOKIE}"
}

print("Buscando 5 productos candidatos a fantasmas...")
fantasmas = []
with open(JSONL_FILE, "r", encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if p.get("price") and p["price"] > 0 and p.get("available") is False:
            fantasmas.append(p)

random.shuffle(fantasmas)
muestra = fantasmas[:5]

print(f"Analizando el JSON crudo de {len(muestra)} fantasmas...\n")

for p in muestra:
    pid = p["id"]
    print(f"=====================================================")
    print(f"PRODUCTO: {p['name']} (ID: {pid})")
    print(f"Precio en nuestro JSONL: ${p['price']}")
    
    url = f"{CS}?fq=productId:{pid}&sc={SALES_CHANNEL}&regionId={quote(REGION_ID, safe='')}"
    try:
        with urlopen(Request(url, headers=H_CON_COOKIE), timeout=10) as r:
            data = json.loads(r.read())
            if data:
                for item in data[0].get("items", []):
                    for s in item.get("sellers", []):
                        if str(s.get("sellerId")) == "1":
                            off = s.get("commertialOffer", {})
                            print(f"  -> Price de la API: {off.get('Price')}")
                            print(f"  -> IsAvailable: {off.get('IsAvailable')}")
                            print(f"  -> AvailableQuantity: {off.get('AvailableQuantity')}")
                            print(f"  -> SellerName: {s.get('sellerName')}")
                            print(f"  -> SellerDefault: {s.get('sellerDefault')}")
    except Exception as e:
        print(f"  -> Error: {e}")
    print()