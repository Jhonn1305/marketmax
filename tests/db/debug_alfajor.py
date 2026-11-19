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

PID = "41911"
EAN = "7791696011113"

H_NO_COOKIE = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
H_CON_COOKIE = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Cookie": f"vtex_segment={SEGMENT_COOKIE}"}

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
IS = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/"

def print_stock_info(label, data):
    print(f"\n--- {label} ---")
    if not data:
        print("  ❌ No devolvió datos o está vacío.")
        return
    
    found = False
    for p in data:
        if str(p.get("productId")) == PID:
            found = True
            for item in p.get("items", []):
                mult = item.get("unitMultiplier")
                for s in item.get("sellers", []):
                    if str(s.get("sellerId")) == "1":
                        off = s.get("commertialOffer", {})
                        print(f"  Price: ${off.get('Price')}")
                        print(f"  IsAvailable: {off.get('IsAvailable')}")
                        print(f"  AvailableQuantity: {off.get('AvailableQuantity')}")
                        print(f"  unitMultiplier: {mult}")
    if not found:
        print("  ⚠️ El producto NO está en esta respuesta.")

print("=== DEBUG DEFINITIVO DEL ALFAJOR ===")

# 1. Catalog SIN Cookie
url_cs = f"{CS}?fq=productId:{PID}&sc={SALES_CHANNEL}"
with urlopen(Request(url_cs, headers=H_NO_COOKIE)) as r:
    print_stock_info("Catalog System (SIN Cookie)", json.loads(r.read()))

# 2. Catalog CON Cookie
with urlopen(Request(url_cs, headers=H_CON_COOKIE)) as r:
    print_stock_info("Catalog System (CON Cookie)", json.loads(r.read()))

# 3. ISearch (Ocultando no disponibles - Como hace VEA.py)
q_hidden = {"query": EAN, "count": 1, "page": 1, "hideUnavailableItems": "true", "sc": SALES_CHANNEL, "regionId": REGION_ID}
url_is_hidden = IS + "?" + urlencode(q_hidden)
with urlopen(Request(url_is_hidden, headers=H_CON_COOKIE)) as r:
    data = json.loads(r.read()).get("products", [])
    print_stock_info("ISearch (hideUnavailableItems=TRUE)", data)

# 4. ISearch (Mostrando TODO - Para ver si existe pero está oculto)
q_all = {"query": EAN, "count": 1, "page": 1, "hideUnavailableItems": "false", "sc": SALES_CHANNEL, "regionId": REGION_ID}
url_is_all = IS + "?" + urlencode(q_all)
with urlopen(Request(url_is_all, headers=H_CON_COOKIE)) as r:
    data = json.loads(r.read()).get("products", [])
    print_stock_info("ISearch (hideUnavailableItems=FALSE)", data)