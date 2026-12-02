"""Los 5989 sin EAN: en que PARTE del catalogo aparecen?

La muestra de las primeras 300 de cada categoria da solo 1.2% sin EAN. El
barrido completo dio 15.5%. O sea que aparecen en las paginas PROFUNDAS.

Sospechas:
  a) al paginar profundo (o al partir por rango de precio), VTEX devuelve
     productos DISTINTOS (sin EAN) - quiza variantes de servicios.
  b) los tramos de precio altos son servicios/electro sin EAN.
  c) el "sin EAN" es en realidad un EAN en OTRO formato (letras, guiones).

Se cuenta sin EAN por TRAMO DE PRECIO y se miran los ejemplos.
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


def get(fqs, desde, hasta=49):
    p = [f"_from={desde}", f"_to={hasta}", "sc=1"]
    p += ["fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs]
    with urllib.request.urlopen(
            urllib.request.Request(f"https://{HOST}{CS}?{'&'.join(p)}", headers=H),
            timeout=45) as r:
        return json.loads(r.read())


def ean_de(p):
    for i in p.get("items") or []:
        e = (i.get("ean") or "").strip()
        if e and e.isdigit() and 8 <= len(e) <= 14:
            return e
    return None


if __name__ == "__main__":
    TRAMOS = [(1, 500), (500, 1000), (1000, 2000), (2000, 3500), (3500, 5000),
              (5000, 8000), (8000, 12000), (12000, 20000), (20000, 40000),
              (40000, 100000), (100000, 500000), (500000, 99999999)]

    print(f"{'tramo de precio':22} {'revisados':>10} {'sin EAN':>8} {'%':>6}")
    print("-" * 55)
    ejemplos = Counter()
    for lo, hi in TRAMOS:
        rev = sin = 0
        for desde in range(0, 400, 50):
            try:
                d = get([f"P:[{lo} TO {hi}]"], desde)
            except Exception:
                break
            if not d:
                break
            for p in d:
                rev += 1
                if not ean_de(p):
                    sin += 1
                    ejemplos[f"{lo}-{hi}"] += 1
        if rev:
            print(f"{f'{lo}-{hi}':22} {rev:>10} {sin:>8} {100 * sin / rev:>5.1f}%")

    print("\n=== ejemplos de sin EAN en tramos altos ===")
    for lo, hi in [(40000, 100000), (100000, 500000), (500000, 99999999)]:
        try:
            d = get([f"P:[{lo} TO {hi}]"], 0)
        except Exception:
            continue
        n = 0
        for p in d or []:
            if ean_de(p):
                continue
            item = (p.get("items") or [{}])[0]
            co = ((item.get("sellers") or [{}])[0].get("commertialOffer") or {})
            print(f"  [{lo}-{hi}] {str(p.get('productName'))[:44]:44} "
                  f"price={co.get('Price')} ean={item.get('ean')!r} "
                  f"ref={item.get('referenceId')}")
            n += 1
            if n >= 3:
                break
