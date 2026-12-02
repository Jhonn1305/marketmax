"""¿De donde salieron los descuentos de Carrefour? La API dice List == Price.

En los 3 productos revisados la API devuelve Price == ListPrice ==
PriceWithoutDiscount: NO hay oferta. Pero el JSONL tiene:
    hermetico  price=1750  list=2500  -30%   (la API dice 2500/2500)
    cuadrado   price=2730  list=3900  -30%   (la API dice 3900/3900)
    parlantes  price=19000 list=29000 -34%   (la API dice 24900/24900)

O sea: el precio guardado NO coincide con la API de hoy. Puede ser:
  a) el catalogo cambio entre el scrape y ahora
  b) `slim()` esta tomando datos de OTRO lado

Se recorre el JSONL y se compara contra la API para una muestra. Si difieren
sistematicamente, el scraper esta roto.
"""
import base64
import json
import random
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "utils"))
from http_rapido import pedir_varios  # noqa: E402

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

JSONL = BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl"


def ruta_ean(ean):
    return (f"{CS}?_from=0&_to=4&sc=1&fq="
            + urllib.parse.quote(f"alternateIds_Ean:{ean}", safe=":[]"))


if __name__ == "__main__":
    filas = []
    with JSONL.open(encoding="utf-8") as f:
        for linea in f:
            if linea.strip():
                o = json.loads(linea)
                if o.get("available") and o.get("price"):
                    filas.append(o)

    random.seed(11)
    muestra = random.sample(filas, 40)
    print(f"comparando 40 productos al azar contra la API\n")

    cuerpos = pedir_varios(HOST, H, [ruta_ean(f["ean"]) for f in muestra],
                           hilos=8, timeout=45)

    igual = distinto = 0
    con_dto_guardado = sin_dto_api = 0
    ejemplos = []
    for f, c in zip(muestra, cuerpos):
        if not c:
            continue
        try:
            d = json.loads(c)
        except ValueError:
            continue
        api_price = api_list = None
        for p in d:
            for item in p.get("items") or []:
                for s in item.get("sellers") or []:
                    if str(s.get("sellerId")) != "1":
                        continue
                    co = s.get("commertialOffer") or {}
                    if (co.get("Price") or 0) > 0:
                        api_price = co.get("Price")
                        api_list = co.get("ListPrice")
                        break
                if api_price:
                    break
            if api_price:
                break
        if api_price is None:
            continue

        if abs(api_price - f["price"]) < 0.02:
            igual += 1
        else:
            distinto += 1
            if len(ejemplos) < 10:
                ejemplos.append((f["name"][:40], f["price"], f.get("list_price"),
                                 f.get("discount"), api_price, api_list))

        if f.get("discount"):
            con_dto_guardado += 1
            if api_list is None or abs(api_price - api_list) < 0.02:
                sin_dto_api += 1

    print(f"  precio IGUAL a la API      : {igual}")
    print(f"  precio DISTINTO a la API   : {distinto}")
    print(f"\n  de los que tienen descuento guardado: {con_dto_guardado}")
    print(f"  ...pero la API NO tiene descuento   : {sin_dto_api}")

    print("\n  ejemplos de diferencia (jsonl -> api):")
    print(f"  {'producto':40} {'jsonl':>10} {'lista':>10} {'dto':>6} {'api':>10} {'apiList':>10}")
    for n, p, l, dto, ap, al in ejemplos:
        print(f"  {n:40} {p:>10} {str(l):>10} {str(dto):>6} {ap:>10} {str(al):>10}")
