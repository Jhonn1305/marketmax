"""Marketplace: medir rapido cuantos EAN tienen precio SOLO de un marketplace.

La version anterior recorria tramos de precio en serie y tardaba >10 min.
Ahora se baja el catalogo con el mismo plan que usa el scraper (paralelo) y se
clasifica cada EAN por seller. Tarda ~1 min.
"""
import base64
import json
import sys
import urllib.parse
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "utils"))
from http_rapido import pedir_varios  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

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

TRAMOS = [(1, 500), (500, 1000), (1000, 2000), (2000, 3500), (3500, 5000),
          (5000, 8000), (8000, 12000), (12000, 20000), (20000, 40000),
          (40000, 100000), (100000, 500000), (500000, 99999999)]


def ruta(desde, fq):
    return (f"{CS}?_from={desde}&_to={desde + 49}&sc=1&fq="
            + urllib.parse.quote(fq, safe=":[]"))


if __name__ == "__main__":
    tareas = []
    for lo, hi in TRAMOS:
        for desde in range(0, 2550, 50):
            tareas.append(ruta(desde, f"P:[{lo} TO {hi}]"))
    print(f"{len(tareas)} paginas, descargando en paralelo...")

    cuerpos = pedir_varios(HOST, H, tareas, hilos=16, timeout=60)
    print(f"descargadas: {sum(1 for c in cuerpos if c)}")

    vistos = set()
    solo_cf = con_ambos = solo_mkt = sin_precio = 0
    sellers = Counter()
    ejemplos = []

    for cuerpo in cuerpos:
        if not cuerpo:
            continue
        try:
            d = json.loads(cuerpo)
        except ValueError:
            continue
        for p in d:
            for item in p.get("items") or []:
                ean = (item.get("ean") or "").strip()
                if not ean or ean in vistos:
                    continue
                vistos.add(ean)
                cf = None
                mkt = []
                for s in item.get("sellers") or []:
                    co = s.get("commertialOffer") or {}
                    pr = co.get("Price") or 0
                    if pr <= 0:
                        continue
                    sid = str(s.get("sellerId"))
                    if sid == "1":
                        cf = pr
                    else:
                        mkt.append((sid, pr))
                        sellers[sid] += 1
                if cf and mkt:
                    con_ambos += 1
                elif cf:
                    solo_cf += 1
                elif mkt:
                    solo_mkt += 1
                    if len(ejemplos) < 8:
                        ejemplos.append((ean, p.get("productName"), mkt))
                else:
                    sin_precio += 1

    print(f"\n  EAN unicos: {len(vistos)}")
    print(f"  solo Carrefour (seller 1) : {solo_cf}")
    print(f"  solo marketplace          : {solo_mkt}")
    print(f"  Carrefour + marketplace   : {con_ambos}")
    print(f"  sin precio                : {sin_precio}")
    pct = 100 * solo_mkt / max(len(vistos), 1)
    print(f"  -> el marketplace pesa {pct:.2f}% del catalogo")
    print(f"\n  sellers de marketplace: {len(sellers)}")
    for sid, n in sellers.most_common(10):
        print(f"    {sid:28} {n}")
    print("\n  ejemplos solo-marketplace:")
    for ean, nom, mkt in ejemplos:
        print(f"    {ean:15} {str(nom)[:44]:44} {mkt}")
