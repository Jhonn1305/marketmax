"""Sonda 60: el Gorro URB de VEA - la promo que devuelve el endpoint.

El JSONL de VEA tiene:
    price       = 11990.0     (ficha)
    price_final = 2997.5      (-75%)
    promo_name  = "OFERTA Indumentaria | Ofertas Internas"

VEA_promotions.py SI borra price_final cada vez y lo recalcula, asi que no es
herencia como en Jumbo. El endpoint sigue devolviendo effectiveDiscount=0,75
para ese SKU. La pregunta es si esa promo es real o si el 75% es basura.

Se pide la promo cruda del item 3078754.
"""
import json

from curl_cffi import requests

URL = "https://www.vea.com.ar/_v/search-promotions"
SELLER = "jumboargentinav171sarmientoyalen"
H = {
    "Accept": "*/*",
    "Accept-Language": "es-AR,es;q=0.9",
    "Content-Type": "application/json",
    "Referer": "https://www.vea.com.ar/",
    "Origin": "https://www.vea.com.ar",
}

ITEM = "3078754"

print("=" * 78)
print(f"PROMO CRUDA del item {ITEM}")
print("=" * 78)
try:
    r = requests.post(URL, json={"seller": SELLER, "skus": [ITEM]},
                      impersonate="chrome", headers=H, timeout=60)
    print(f"  HTTP {r.status_code}")
    if r.status_code == 200:
        d = r.json() or {}
        print(json.dumps(d, ensure_ascii=False, indent=1)[:2500])
    else:
        print(f"  {r.text[:200]}")
except Exception as e:  # noqa: BLE001
    print(f"  FAIL {type(e).__name__}: {e}")

print("\n" + "=" * 78)
print("COMPARACION: otras prendas de la misma promo")
print("=" * 78)
filas = [json.loads(l) for l in
         open(r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl", encoding="utf-8")]
misma = [f for f in filas
         if f.get("promo_name") == "OFERTA Indumentaria  | Ofertas Internas"]
print(f"  productos con esa promo: {len(misma)}")

# los de mayor descuento, para ver si el 75% es normal en esa promo
misma.sort(key=lambda f: -(f.get("discount", "").count("7")))
print(f"\n  {'producto':<44} {'price':>10} {'final':>10} {'desc':>6}")
for f in misma[:12]:
    print(f"  {str(f.get('name'))[:44]:<44} {f.get('price'):>10,.0f} "
          f"{f.get('price_final') or 0:>10,.2f} {str(f.get('discount')):>6}")

from collections import Counter  # noqa: E402

c = Counter(f.get("discount") for f in misma)
print(f"\n  distribucion: {dict(c.most_common(8))}")
