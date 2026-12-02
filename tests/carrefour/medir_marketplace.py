"""Marketplace: Carrefour vende cosas de vendedores externos (TecnoB, etc.).

Importa para el proyecto porque:
  - si un producto SOLO lo vende un marketplace, no es "precio de Carrefour"
  - el precio puede no tener el mismo comportamiento (stock, entrega)

VEA y Jumbo filtran por sellerId == "1". Carrefour hoy NO filtra.

Hay que medir cuanto pesa: cuantos productos tienen precio SOLO de un
marketplace (no del seller 1). Si es poco, se puede ignorar; si es mucho, hay
que filtrarlo.

Se recorre todo el catalogo (barato: solo las paginas del seller por EAN) usando
la API con los 4 sellers posibles.
"""
import base64
import json
import sys
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
CS = "/api/catalog_system/pub/products/search"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")
seg = base64.b64encode(json.dumps({
    "channel": "1", "regionId": REGION_MZ, "currencyCode": "ARS",
    "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
    "channelPrivacy": "public"}).encode()).decode()
H = {"User-Agent": UA, "Accept": "application/json", "Cookie": f"vtex_segment={seg}"}


def pagina(desde, fq="P:[1 TO 99999999]"):
    ruta = (f"{CS}?sc=1&_from={desde}&_to={desde + 49}&fq="
            + urllib.parse.quote(fq, safe=":[]"))
    with urllib.request.urlopen(
            urllib.request.Request(f"https://{HOST}{ruta}", headers=H), timeout=60) as r:
        return json.loads(r.read())


if __name__ == "__main__":
    print("=== recorriendo el catalogo por TRAMOS DE PRECIO para llegar a todo ===")
    TRAMOS = [(1, 500), (500, 1000), (1000, 2000), (2000, 3500), (3500, 5000),
              (5000, 8000), (8000, 12000), (12000, 20000), (20000, 40000),
              (40000, 100000), (100000, 500000), (500000, 99999999)]

    solo_market = []
    con_market_y_cf = 0
    solo_cf = 0
    sin_precio = 0
    vistos = set()
    sellers_vistos = Counter()

    for lo, hi in TRAMOS:
        desde = 0
        while desde < 2550:
            try:
                d = pagina(desde, f"P:[{lo} TO {hi}]")
            except Exception:
                break
            if not d:
                break
            for p in d:
                for item in p.get("items") or []:
                    ean = (item.get("ean") or "").strip()
                    if not ean or ean in vistos:
                        continue
                    vistos.add(ean)
                    cf_price = None
                    mkt = []
                    for s in item.get("sellers") or []:
                        co = s.get("commertialOffer") or {}
                        pr = co.get("Price") or 0
                        sid = str(s.get("sellerId"))
                        if pr <= 0:
                            continue
                        if sid == "1":
                            cf_price = pr
                        else:
                            mkt.append((sid, pr))
                            sellers_vistos[sid] += 1
                    if cf_price and mkt:
                        con_market_y_cf += 1
                    elif cf_price:
                        solo_cf += 1
                    elif mkt:
                        solo_market.append((ean, p.get("productName"), mkt))
                    else:
                        sin_precio += 1
            desde += 50

    print(f"\n  EAN unicos revisados: {len(vistos)}")
    print(f"  solo Carrefour (seller 1)      : {solo_cf}")
    print(f"  solo marketplace               : {len(solo_market)}")
    print(f"  Carrefour + marketplace        : {con_market_y_cf}")
    print(f"  sin precio                     : {sin_precio}")
    print(f"\n  sellers de marketplace vistos: {len(sellers_vistos)}")
    for sid, n in sellers_vistos.most_common(10):
        print(f"    {sid:28} {n}")

    print(f"\n  ejemplos solo-marketplace:")
    for ean, nom, mkt in solo_market[:10]:
        print(f"    {ean:15} {str(nom)[:46]:46} {mkt}")
