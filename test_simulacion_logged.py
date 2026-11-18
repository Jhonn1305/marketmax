"""test_simulacion_logged.py — la simulacion de checkout con sesion LOGUEADA da el descuento actual?

La conversacion ya probo la simulacion con la cookie ANONIMA y devolvio precio base (sin
descuento). Ahora que la sesion esta logueada (VtexIdclientAutCookie_veaargentina), vale
reintentar: el descuento de campana puede depender de la sesion.
"""
import json
from pathlib import Path
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))

state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
cookies = [c for c in state.get("cookies", []) if "vea.com.ar" in c.get("domain", "")]
cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)

SC = CFG.get("vea_salesChannel", "34")
REGION = CFG.get("vea_regionId", "")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

PID = "142027"  # Tostador Ilko

# 1. Obtener el SKU (itemId) del catalogo
cat = requests.get(
    f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{PID}&sc={SC}",
    impersonate="chrome", headers={"Cookie": cookie_header, "User-Agent": UA}, timeout=15,
).json()
sku = cat[0]["items"][0]["itemId"]
print(f"SKU (itemId): {sku}")

# 2. Simulacion con sesion logueada
url = f"https://www.vea.com.ar/api/checkout/pub/orderForms/simulation?RnbBehavior=0&sc={SC}&regionId={REGION}"
payload = {"items": [{"id": sku, "quantity": 1, "seller": "1"}], "country": "ARG", "postalCode": "5501"}

r = requests.post(url, json=payload, impersonate="chrome", headers={
    "Cookie": cookie_header,
    "User-Agent": UA,
    "Content-Type": "application/json",
    "Accept": "application/json",
}, timeout=20)

data = r.json()
if data.get("items"):
    item = data["items"][0]
    selling = item.get("sellingPrice", 0) / 100
    listing = item.get("listPrice", 0) / 100
    tags = [t.get("name") for t in item.get("priceTags", [])]
    print(f"sellingPrice: ${selling:,.2f}")
    print(f"listPrice:    ${listing:,.2f}")
    print(f"priceTags:    {tags}")
    if selling < listing:
        print(f"-> DESCUENTO: -{int((listing - selling) / listing * 100)}%")
    else:
        print("-> Sin descuento en la simulacion.")
else:
    print(f"Respuesta sin items: {data}")
