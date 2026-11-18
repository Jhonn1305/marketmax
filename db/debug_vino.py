import json
from urllib.request import Request, urlopen
from urllib.parse import quote
from pathlib import Path

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")
REGION_ID = CFG.get("vea_regionId", "")
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
CHECKOUT_URL = f"https://www.vea.com.ar/api/checkout/pub/orderForms/simulation?RnbBehavior=0&sc={SALES_CHANNEL}&regionId={quote(REGION_ID, safe='')}"

H_NO_COOKIE = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
H_CON_COOKIE = {
    "User-Agent": "Mozilla/5.0", 
    "Accept": "application/json",
    "Content-Type": "application/json",
    "Cookie": f"vtex_segment={SEGMENT_COOKIE}"
}

PRODUCT_ID = "393487" # Vino Cadus Tupungato

print("1. Obteniendo SKU del Vino Cadus...")
url = f"{CS}?fq=productId:{PRODUCT_ID}&sc={SALES_CHANNEL}"
with urlopen(Request(url, headers=H_NO_COOKIE)) as r:
    data = json.loads(r.read())
    if not data:
        print("No se encontró el producto.")
        exit()
    sku_id = data[0]["items"][0]["itemId"]
    print(f"   SKU ID: {sku_id}")

print("2. Consultando al Carrito (Simulación)...")
# Probamos mandando también el regionId explícito en el body
payload = {
    "items": [{"id": sku_id, "quantity": 1, "seller": "1"}],
    "country": "ARG",
    "postalCode": "5501",
    "sc": SALES_CHANNEL,
    "regionId": REGION_ID
}

req = Request(CHECKOUT_URL, data=json.dumps(payload).encode('utf-8'), headers=H_CON_COOKIE, method='POST')
with urlopen(req) as r:
    res = json.loads(r.read())

print("\n=== RESPUESTA CRUDA DEL CARRITO ===")
# Imprimimos solo las partes importantes para no llenar la consola
print(json.dumps({
    "items": res.get("items"),
    "logisticsInfo": res.get("logisticsInfo"),
    "messages": res.get("messages"),
    "purchaseConditions": res.get("purchaseConditions")
}, indent=2))