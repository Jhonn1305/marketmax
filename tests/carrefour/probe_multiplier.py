"""Carrefour, paso 25: unitMultiplier. Es un bug clasico de comparacion.

Banana: unitMultiplier = 0.5.
El precio de la API ($3599) es por MEDIO kilo? o por kilo?
La web muestra $2299 que es el precio de BA, no de MZA, y ademas es por kg.

Si el precio es por la unidad de venta (0.5 kg) y se compara contra VEA/COTO
que venden por kg, la banana de Carrefour pareceria el doble (o la mitad) de
caro. Hay que saber como interpretarlo.

Prueba:
  1. cuantos productos tienen unitMultiplier != 1
  2. que dice la web de ese producto (precio y "por kg")
  3. el campo UnitMultiplier + MeasurementUnit que trae VTEX
"""
import base64
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "utils")
)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
SESION = Path(__file__).resolve().parent / "carrefour_sesion.json"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")
CS = "/api/catalog_system/pub/products/search"


def segmento(region_id):
    return base64.b64encode(json.dumps({
        "channel": "1", "regionId": region_id, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()


if __name__ == "__main__":
    cookies = {c["name"]: c["value"]
               for c in json.loads(SESION.read_text(encoding="utf-8"))["cookies"]}
    H = {"User-Agent": UA, "Accept": "application/json",
         "Cookie": f"vtex_session={cookies['vtex_session']}; "
                   f"vtex_segment={segmento(REGION_MZ)}"}

    import collections
    mults = collections.Counter()
    ejemplos = {}
    total = 0
    for desde in range(0, 2000, 50):
        ruta = (f"{CS}?sc=1&_from={desde}&_to={desde + 49}&fq="
                + urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    f"https://{HOST}{ruta}", headers=H), timeout=45) as r:
                d = json.loads(r.read())
        except Exception as e:
            print(f"  error en {desde}: {type(e).__name__}")
            break
        if not d:
            break
        for p in d:
            total += 1
            for item in p.get("items") or []:
                m = item.get("unitMultiplier")
                mu = item.get("measurementUnit")
                mults[(m, mu)] += 1
                if m not in (1, 1.0) and (m, mu) not in ejemplos:
                    co = ((item.get("sellers") or [{}])[0].get("commertialOffer") or {})
                    ejemplos[(m, mu)] = (p.get("productName"), item.get("ean"),
                                         co.get("Price"), co.get("ListPrice"))

    print(f"=== de {total} productos, combinaciones (unitMultiplier, measurementUnit) ===")
    for (m, mu), n in mults.most_common(10):
        print(f"  unitMultiplier={str(m):<6} measurementUnit={str(mu):<10} {n:>5} items")
        if (m, mu) in ejemplos:
            nom, ean, pr, lp = ejemplos[(m, mu)]
            print(f"      ej: {str(nom)[:50]} ean={ean} price={pr} list={lp}")
