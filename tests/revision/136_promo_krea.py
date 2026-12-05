"""Sonda 57: QUE DEVUELVE search-promotions para el Pack KREA.

El Pack KREA quedo con price_final = 1.632,80 (40% de 4.082) y discount -60%.
La ficha de Jumbo dice $4.082, precio regular. O sea que el descuento del 60%
no lo paga nadie.

Se llama al endpoint con el SKU del item (3084280) y se imprime la promo
CRUDA tal cual viene, para ver de donde salen el 0,60 y el 0,40.
"""
import json

from curl_cffi import requests

SELLER = "jumboargentinaj5202martinez"
URL = "https://www.jumbo.com.ar/_v/search-promotions"
H = {
    "Accept": "*/*",
    "Accept-Language": "es-AR,es;q=0.9",
    "Content-Type": "application/json",
    "Referer": "https://www.jumbo.com.ar/",
    "Origin": "https://www.jumbo.com.ar",
}

SKU_ITEM = "3084280"      # el sku del JSONL
SKU_PEDIDO = "51220789040"   # el que muestra la ficha
PRODUCT_ID = "3085049"

for etiqueta, sku in (("sku del JSONL", SKU_ITEM),
                      ("sku de la ficha", SKU_PEDIDO),
                      ("productId", PRODUCT_ID)):
    print("=" * 78)
    print(f"{etiqueta}: {sku}")
    print("=" * 78)
    try:
        r = requests.post(URL, json={"seller": SELLER, "skus": [sku]},
                          impersonate="chrome", headers=H, timeout=60)
    except Exception as e:  # noqa: BLE001
        print(f"  FAIL {type(e).__name__}: {e}")
        continue
    print(f"  HTTP {r.status_code}")
    if r.status_code != 200:
        print(f"  {r.text[:200]}")
        continue
    d = r.json() or {}
    promos = d.get("promotions") or {}
    if not promos:
        print("  SIN PROMOS para este sku")
    for canal, contenido in promos.items():
        print(f"\n  canal {canal}:")
        for k, info in (contenido.get("promotions") or {}).items():
            print(f"    {k}: {json.dumps(info, ensure_ascii=False)[:300]}")
    print()

# tambien el lote completo como lo hace el script, para ver que devuelve
print("=" * 78)
print("LOTE de 3 SKUs, como lo hace Jumbo_promotions.py")
print("=" * 78)
r = requests.post(URL, json={"seller": SELLER,
                             "skus": [SKU_ITEM, "3084448", "343447"]},
                  impersonate="chrome", headers=H, timeout=60)
print(f"  HTTP {r.status_code}")
if r.status_code == 200:
    d = r.json() or {}
    for canal, contenido in (d.get("promotions") or {}).items():
        ks = list((contenido.get("promotions") or {}).keys())
        print(f"  {canal}: {len(ks)} promos -> {ks[:6]}")
