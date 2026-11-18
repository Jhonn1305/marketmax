import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode, quote

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")
REGION_ID = CFG.get("vea_regionId", "")
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
IS = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/"

H_NO_COOKIE = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
H_CON_COOKIE = {
    "User-Agent": "Mozilla/5.0", 
    "Accept": "application/json",
    "Cookie": f"vtex_segment={SEGMENT_COOKIE}"
}

# 1. Buscar en el JSONL
print("1. Buscando Albahaca en el archivo JSONL local...")
target_product = None
with open(JSONL_FILE, "r", encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if "Albahaca Italiana" in p["name"]:
            target_product = p
            break

if not target_product:
    print("❌ No se encontró la Albahaca en el JSONL.")
    exit()

pid = target_product["id"]
ean = target_product.get("ean")
print(f"   -> Encontrada: {target_product['name']}")
print(f"   -> ID: {pid} | EAN: {ean}")
print(f"   -> Estado en JSONL: available={target_product.get('available')}, price={target_product.get('price')}")

# 2. Consultar Catalog System (Sin cookie)
print("\n2. Consultando Catalog System (Precio)...")
url_cs = f"{CS}?fq=productId:{pid}&sc={SALES_CHANNEL}"
try:
    with urlopen(Request(url_cs, headers=H_NO_COOKIE), timeout=10) as r:
        data = json.loads(r.read())
        if data:
            for item in data[0].get("items", []):
                for s in item.get("sellers", []):
                    if str(s.get("sellerId")) == "1":
                        off = s.get("commertialOffer", {})
                        print(f"   -> Price: {off.get('Price')}")
                        print(f"   -> IsAvailable: {off.get('IsAvailable')}")
                        print(f"   -> AvailableQuantity: {off.get('AvailableQuantity')}")
except Exception as e:
    print(f"   -> Error: {e}")

# 3. Consultar ISearch (Con cookie, hideUnavailable=true)
print("\n3. Consultando ISearch (Stock Real)...")
q = {
    "query": ean,
    "count": 1,
    "page": 1,
    "hideUnavailableItems": "true",
    "sc": SALES_CHANNEL,
    "regionId": REGION_ID
}
url_is = IS + "?" + urlencode(q)
try:
    with urlopen(Request(url_is, headers=H_CON_COOKIE), timeout=10) as r:
        data = json.loads(r.read())
        encontrado = False
        for p in data.get("products", []):
            if p["productId"] == pid:
                encontrado = True
                break
        print(f"   -> ¿Aparece en ISearch?: {encontrado}")
        if not encontrado:
             print("   -> (Significa que NO TIENE STOCK en Mendoza)")
except Exception as e:
    print(f"   -> Error: {e}")