import json
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from pathlib import Path

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")
REGION_ID = CFG.get("vea_regionId", "")
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

H_NO_COOKIE = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
H_CON_COOKIE = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Cookie": f"vtex_segment={SEGMENT_COOKIE}"}

JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
pid = None
ean = None

# Buscamos el Jugo Favinco en el JSONL
with open(JSONL_FILE, "r", encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if "Jugo Sabor Limón 500 Ml Favinco" in p["name"]:
            pid = p["id"]
            ean = p.get("ean")
            print(f"-> Encontrado en JSONL: {p['name']}")
            print(f"-> Precio actual guardado: ${p.get('price')}")
            break

if not pid:
    print("No se encontró el Jugo Favinco")
    exit()

print(f"\nAnalizando Jugo Favinco (ID: {pid}, EAN: {ean})...\n")

def get_prices(url, headers, label):
    try:
        with urlopen(Request(url, headers=headers), timeout=10) as r:
            data = json.loads(r.read())
            if data:
                for item in data[0].get("items", []):
                    for s in item.get("sellers", []):
                        if str(s.get("sellerId")) == "1":
                            off = s.get("commertialOffer", {})
                            print(f"--- {label} ---")
                            print(f"  Price:     ${off.get('Price')}")
                            print(f"  ListPrice: ${off.get('ListPrice')}")
                            print(f"  IsAvailable: {off.get('IsAvailable')}")
                            print(f"  UnitMultiplier: {item.get('unitMultiplier')}")
                            return
    except Exception as e:
        print(f"Error en {label}: {e}")

# 1. Catalog SIN cookie
url1 = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{pid}&sc={SALES_CHANNEL}"
get_prices(url1, H_NO_COOKIE, "Catalog SIN Cookie")

# 2. Catalog CON cookie
url2 = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{pid}&sc={SALES_CHANNEL}"
get_prices(url2, H_CON_COOKIE, "Catalog CON Cookie")

# 3. ISearch CON cookie (Lo que ve la web)
print("--- ISearch CON Cookie (Lo que ve la web) ---")
q = {"query": "Jugo Sabor Limón 500 Ml Favinco", "count": 5, "page": 1, "hideUnavailableItems": "true", "sc": SALES_CHANNEL, "regionId": REGION_ID}
url3 = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/?" + urlencode(q)
try:
    with urlopen(Request(url3, headers=H_CON_COOKIE), timeout=10) as r:
        data = json.loads(r.read())
        for p in data.get("products", []):
            if p["productId"] == pid:
                for item in p.get("items", []):
                    for s in item.get("sellers", []):
                        if str(s.get("sellerId")) == "1":
                            off = s.get("commertialOffer", {})
                            print(f"  Price:     ${off.get('Price')}")
                            print(f"  ListPrice: ${off.get('ListPrice')}")
                            print(f"  IsAvailable: {off.get('IsAvailable')}")
                break
except Exception as e:
    print(f"Error ISearch: {e}")