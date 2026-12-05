"""Sonda 58: dimensionar el problema de price_final en Jumbo.

El Pack KREA tiene price_final = 1.632,80 (4.082 x 0,40) y discount "-60%",
pero la ficha dice $4.082 y el endpoint de promociones HOY no devuelve nada
para ese SKU. O sea que el descuento del JSONL quedo viejo.

Preguntas:
  1) cuantos productos de Jumbo tienen price_final y de que % son
  2) el descuento del JSONL, ¿lo sigue devolviendo el endpoint hoy?
  3) ¿que muestra la ficha de una muestra de esos productos?

Para (2) no se pueden pedir 18.000 SKUs; se toma una muestra de 300 y se
compara con lo que dice el JSONL.
"""
import json
import random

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

RUTA = r"D:\Escritorio\MARKETMAX\JUMBO\jumbo_catalogo_v1.jsonl"
filas = [json.loads(l) for l in open(RUTA, encoding="utf-8")]
print(f"productos en el JSONL: {len(filas)}")

con_final = [f for f in filas if f.get("price_final") is not None]
con_desc = [f for f in filas if f.get("discount")]
print(f"  con price_final : {len(con_final)} ({len(con_final)/len(filas)*100:.1f}%)")
print(f"  con discount    : {len(con_desc)} ({len(con_desc)/len(filas)*100:.1f}%)")

print("\n" + "=" * 78)
print("1) DISTRIBUCION DE DESCUENTOS EN EL JSONL")
print("=" * 78)
from collections import Counter  # noqa: E402

c = Counter(f.get("discount") for f in con_desc)
for k, v in c.most_common(15):
    print(f"  {k:<8} {v:>6}")

print("\n" + "=" * 78)
print("2) ¿EL ENDPOINT SIGUE DEVOLVIENDO ESAS PROMOS? (muestra de 300)")
print("=" * 78)
random.seed(555)
muestra = random.sample(con_final, min(300, len(con_final)))
skus = [str(f.get("sku")) for f in muestra if str(f.get("sku") or "").isdigit()]
print(f"  pidiendo {len(skus)} SKUs con promo en el JSONL...")

siguen = van = 0
por_sku = {}
LOTE = 500
for i in range(0, len(skus), LOTE):
    lote = skus[i:i + LOTE]
    try:
        r = requests.post(URL, json={"seller": SELLER, "skus": lote},
                          impersonate="chrome", headers=H, timeout=90)
        if r.status_code != 200:
            print(f"    lote {i//LOTE}: HTTP {r.status_code}")
            continue
        d = r.json() or {}
        for canal, contenido in (d.get("promotions") or {}).items():
            for k, info in (contenido.get("promotions") or {}).items():
                por_sku.setdefault(str(k), []).append((canal, info))
    except Exception as e:  # noqa: BLE001
        print(f"    lote {i//LOTE}: FAIL {type(e).__name__}")

print(f"  el endpoint devolvio promo para {len(por_sku)} de {len(skus)} SKUs")

print("\n" + "=" * 78)
print("3) COMPARACION: lo que dice el JSONL vs lo que dice el endpoint HOY")
print("=" * 78)
print(f"  {'producto':<34} {'price':>9} {'final jsonl':>12} {'desc':>7} "
      f"{'hoy':>10}")
ejemplos = 0
for f in muestra:
    sku = str(f.get("sku"))
    hoy = por_sku.get(sku)
    if ejemplos >= 12:
        break
    ejemplos += 1
    marca = "SIGUE" if hoy else "YA NO"
    print(f"  {str(f.get('name'))[:34]:<34} {f.get('price'):>9,.0f} "
          f"{f.get('price_final'):>12,.2f} {str(f.get('discount')):>7} {marca:>10}")

sin_hoy = sum(1 for f in muestra if str(f.get("sku")) not in por_sku)
print(f"\n  de la muestra de {len(muestra)}: {sin_hoy} YA NO tienen promo hoy "
      f"({sin_hoy/len(muestra)*100:.0f}%)")
print(f"  {len(muestra)-sin_hoy} si tienen promo hoy")
