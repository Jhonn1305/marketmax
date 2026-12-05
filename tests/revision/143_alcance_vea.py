"""Sonda 61: alcance del problema de price_final en VEA.

El Gorro URB tiene price_final = 2997,5 (un -75%) pero el endpoint de promos
NO devuelve nada para su item. Hay que saber cuantos productos de VEA estan
igual: con descuento aplicado en el JSONL pero sin promo en el endpoint HOY.

Se toma una muestra grande (1.000 productos con descuento) y se consulta el
endpoint. Con el porcentaje se estima el daño total.
"""
import json
import random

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

RUTA = r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl"
filas = [json.loads(l) for l in open(RUTA, encoding="utf-8")]
print(f"productos VEA en el JSONL: {len(filas)}")

con_dto = [f for f in filas if f.get("discount")]
print(f"  con discount    : {len(con_dto)} ({len(con_dto)/len(filas)*100:.1f}%)")
con_final = [f for f in filas
             if f.get("price_final") is not None
             and f.get("price") and f["price_final"] < f["price"]]
print(f"  con price_final < price : {len(con_final)}")

from collections import Counter  # noqa: E402

print("\n  distribucion de descuentos:")
for k, v in Counter(f.get("discount") for f in con_dto).most_common(12):
    print(f"    {k:<8} {v:>5}")

print("\n  distribucion de promo_name:")
for k, v in Counter(f.get("promo_name") for f in con_dto).most_common(10):
    print(f"    {str(k)[:56]:<56} {v:>5}")

# ---- consultar el endpoint por una muestra ----
random.seed(777)
muestra = random.sample(con_final, min(1000, len(con_final)))
ids = [str(f.get("item_id")) for f in muestra if str(f.get("item_id") or "").isdigit()]
print(f"\nconsultando el endpoint por {len(ids)} item_id...")

por_item = {}
LOTE = 500
for i in range(0, len(ids), LOTE):
    lote = ids[i:i + LOTE]
    try:
        r = requests.post(URL, json={"seller": SELLER, "skus": lote},
                          impersonate="chrome", headers=H, timeout=90)
        if r.status_code != 200:
            print(f"  lote {i//LOTE}: HTTP {r.status_code}")
            continue
        d = r.json() or {}
        for canal, contenido in (d.get("promotions") or {}).items():
            for k, info in (contenido.get("promotions") or {}).items():
                por_item.setdefault(str(k), []).append((canal, info))
    except Exception as e:  # noqa: BLE001
        print(f"  lote {i//LOTE}: FAIL {type(e).__name__}")

siguen = [f for f in muestra if str(f.get("item_id")) in por_item]
vencidas = [f for f in muestra if str(f.get("item_id")) not in por_item]
print(f"\n  de {len(muestra)} con descuento:")
print(f"    el endpoint SI devuelve promo : {len(siguen)} "
      f"({len(siguen)/len(muestra)*100:.0f}%)")
print(f"    el endpoint NO devuelve nada : {len(vencidas)} "
      f"({len(vencidas)/len(muestra)*100:.0f}%)  <- sospechosas")

# comparar el % aplicado con el que devuelve el endpoint
print("\n  comparacion del porcentaje aplicado vs el del endpoint:")
igual_pct = distinto = 0
for f in siguen[:200]:
    eff = None
    for canal, info in por_item.get(str(f.get("item_id")), []):
        e = info.get("effectiveDiscount")
        if e:
            try:
                eff = abs(float(e))
            except (TypeError, ValueError):
                pass
    if eff is None:
        continue
    aplicado = f.get("price_final") and f.get("price")
    if not aplicado:
        continue
    real = (1 - f["price_final"] / f["price"])
    if abs(real - eff) < 0.02:
        igual_pct += 1
    else:
        distinto += 1
print(f"    mismo porcentaje: {igual_pct} | distinto: {distinto}")
