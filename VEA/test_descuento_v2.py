import json
from urllib.request import Request, urlopen
from pathlib import Path
from urllib.parse import quote

# 1. Cargar configuración
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")
REGION_ID = CFG.get("vea_regionId", "")
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")

H = {
    "User-Agent": "Mozilla/5.0", 
    "Accept": "application/json",
    "Content-Type": "application/json",
    "Cookie": f"vtex_segment={SEGMENT_COOKIE}"
}

PRODUCT_ID = "41911"
SKU_ID = "39075"

print("=== MÉTODO 1: API de Búsqueda Inteligente (ISearch) ===")
# A veces, la API de búsqueda ya trae el precio con descuento si la cookie es correcta.
search_url = f"https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/?query=Alfajor%20Santafesino&sc={SALES_CHANNEL}&regionId={quote(REGION_ID, safe='')}"
req = Request(search_url, headers=H)
with urlopen(req) as r:
    res = json.loads(r.read())
    for p in res.get("products", []):
        if p["productId"] == PRODUCT_ID:
            # Buscamos los precios en los items
            for item in p.get("items", []):
                for seller in item.get("sellers", []):
                    if seller["sellerId"] == "1":
                        offer = seller["commertialOffer"]
                        print(f"Precio en ISearch: ${offer.get('Price')}")
                        print(f"Precio Lista en ISearch: ${offer.get('ListPrice')}")

print("\n=== MÉTODO 2: Simulación con Marketing Data (Cyber) ===")
sim_url = f"https://www.vea.com.ar/api/checkout/pub/orderForms/simulation?RnbBehavior=0&sc={SALES_CHANNEL}&regionId={quote(REGION_ID, safe='')}"

payload = {
    "items": [{"id": SKU_ID, "quantity": 1, "seller": "1"}],
    "country": "ARG",
    "postalCode": "5501",
    # 🔥 INYECTAMOS EL CONTEXTO DEL CYBER
    "marketingData": {
        "utmSource": "cyber",
        "utmMedium": "ecommerce",
        "utmCampaign": "cyber20"
    }
}

req_sim = Request(sim_url, data=json.dumps(payload).encode('utf-8'), headers=H, method='POST')
with urlopen(req_sim) as r:
    res = json.loads(r.read())
    for item in res.get("items", []):
        # VTEX devuelve los precios en centavos
        print(f"Precio Lista (Simulación): ${item.get('listPrice', 0)/100}")
        print(f"Precio Final (Simulación): ${item.get('sellingPrice', 0)/100}")
        
        # Ver si capturó el descuento
        tags = item.get("priceTags", [])
        if tags:
            print("Descuentos encontrados:")
            for t in tags:
                print(f"  - {t.get('name')}: -${abs(t.get('value', 0))/100}")