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
    "Content-Type": "application/json"
}
if SEGMENT_COOKIE:
    H["Cookie"] = f"vtex_segment={SEGMENT_COOKIE}"

PRODUCT_ID = "41911"

# 2. Obtener SKU y Seller
cs_url = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{PRODUCT_ID}&sc={SALES_CHANNEL}"
req_cs = Request(cs_url, headers=H)
with urlopen(req_cs) as r:
    p = json.loads(r.read())[0]

sku_id = p["items"][0]["itemId"]
seller_id = p["items"][0]["sellers"][0]["sellerId"]

# 3. Simular carrito CON EL PARÁMETRO RnbBehavior=0
print("Simulando carrito con RnbBehavior=0...")
sim_url = f"https://www.vea.com.ar/api/checkout/pub/orderForms/simulation?RnbBehavior=0&sc={SALES_CHANNEL}&regionId={quote(REGION_ID, safe='')}"

payload = {
    "items": [{"id": sku_id, "quantity": 1, "seller": seller_id}],
    "country": "ARG",
    "postalCode": "5501"
}

req_sim = Request(sim_url, data=json.dumps(payload).encode('utf-8'), headers=H, method='POST')

try:
    with urlopen(req_sim, timeout=15) as r:
        res = json.loads(r.read())
        
        items = res.get("items", [])
        if not items:
            print("❌ El carrito volvió vacío. Mensajes:", res.get("messages"))
        else:
            for item in items:
                print(f"\n✅ ¡El producto entró al carrito!")
                # El precio viene en centavos, lo dividimos por 100
                list_price = item.get('listPrice', 0) / 100
                selling_price = item.get('sellingPrice', 0) / 100
                
                print(f"Precio Lista: ${list_price:.2f}")
                print(f"Precio Final (con descuento): ${selling_price:.2f}")
                
                # Buscamos los descuentos en priceTags
                tags = item.get("priceTags", [])
                if tags:
                    print("\nDescuentos encontrados:")
                    for t in tags:
                        # Los valores de los tags también vienen en centavos
                        discount_value = abs(t.get('value', 0)) / 100
                        print(f"  - {t.get('name')}: -${discount_value:.2f}")
                else:
                    print("(No se aplicaron descuentos en esta simulación)")
                    
        # También revisamos los descuentos a nivel de carrito
        rates = res.get("ratesAndBenefitsData", {})
        if rates and rates.get("rateAndBenefitsIdentifiers"):
            print("\nPromociones a nivel de carrito:")
            for promo in rates["rateAndBenefitsIdentifiers"]:
                print(f"  - {promo.get('name')}")
                
except Exception as e:
    print(f"❌ Error: {e}")