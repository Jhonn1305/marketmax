"""La respuesta CRUDA de la API de promociones de Jumbo para el Vaso."""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
from curl_cffi import requests

URL = "https://www.jumbo.com.ar/_v/search-promotions"
SELLER = "jumboargentinaj5202martinez"
H = {
    "Accept": "*/*",
    "Accept-Language": "es-AR,es;q=0.9",
    "Content-Type": "application/json",
    "Referer": "https://www.jumbo.com.ar/",
    "Origin": "https://www.jumbo.com.ar",
}

for sku in ["3081017"]:
    r = requests.post(URL, json={"seller": SELLER, "skus": [sku]},
                      impersonate="chrome", headers=H, timeout=60)
    print("HTTP", r.status_code)
    d = r.json()
    promos = (d.get("promotions") or {}).get("generic", {}).get("promotions", {})
    p = promos.get(sku)
    if not p:
        print("  sin promo para", sku)
        print("  claves de la respuesta:", list(d.keys()))
        continue
    for k, v in p.items():
        print(f"  {k}: {v}")
