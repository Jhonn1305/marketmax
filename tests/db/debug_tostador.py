import json
from urllib.request import Request, urlopen
from urllib.parse import urlencode, quote
from pathlib import Path

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")
REGION_ID = CFG.get("vea_regionId", "")
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

IS = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/"
H_CON_COOKIE = {"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Cookie": f"vtex_segment={SEGMENT_COOKIE}"}

PID = "142027"
NOMBRE = "Tostador Manual Aluminio 1 Un Ilko"

print("1. Buscando en ISearch por nombre...")
q = {
    "query": NOMBRE, 
    "count": 5, 
    "page": 1, 
    "hideUnavailableItems": "true", 
    "sc": SALES_CHANNEL, 
    "regionId": REGION_ID
}
url = IS + "?" + urlencode(q)

try:
    with urlopen(Request(url, headers=H_CON_COOKIE), timeout=10) as r:
        data = json.loads(r.read())
        
        encontrado = False
        for p in data.get("products", []):
            if p["productId"] == PID:
                encontrado = True
                print(f"   -> ¡Encontrado! Nombre: {p['productName']}")
                
                for item in p.get("items", []):
                    for s in item.get("sellers", []):
                        if str(s.get("sellerId")) == "1":
                            off = s.get("commertialOffer", {})
                            print("\n=== PRECIOS EN ISEARCH ===")
                            print(f"  Price (Precio final):    ${off.get('Price')}")
                            print(f"  ListPrice (Precio lista):${off.get('ListPrice')}")
                            print(f"  PriceWithoutDiscount:    ${off.get('PriceWithoutDiscount')}")
                            
                            teasers = off.get("Teasers", [])
                            if teasers:
                                print("  🎁 TEASERS:")
                                for t in teasers:
                                    print(f"    - {t.get('name')} | {t.get('conditions')} -> {t.get('effects')}")
                            else:
                                print("  (Sin Teasers)")
                break
                
        if not encontrado:
            print("   -> ❌ No lo encontró en ISearch con ese nombre exacto.")
            
except Exception as e:
    print(f"Error: {e}")