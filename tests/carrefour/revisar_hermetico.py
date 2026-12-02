"""El hermetico de San Remo: la web dice $2.500 y el catalogo dice $1.750.

EAN / producto: Hermetico rectangular linea rosa 430 cc (San Remo).
En la web con sesion: $2.500,00.
En MarketMax: $1.750 con -30%.

La diferencia es exactamente 30%: 2500 * 0.7 = 1750. O sea que el precio que se
guardo es el precio CON DESCUENTO de una promo, no el de gondola.

Hay que ver:
  1. que dice la API hoy para ese producto
  2. si la oferta -30% es real (ListPrice) o si el Price ya viene rebajado
     por una promo que despues se aplica otra vez
  3. si el producto de la ficha y el del catalogo son el mismo (puede haber
     dos "hermetico rosa" distintos)
"""
import base64
import json
import sys
import urllib.parse
import urllib.request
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


def api(fq, to=9):
    ruta = (f"{CS}?sc=1&_from=0&_to={to}&fq=" + urllib.parse.quote(fq, safe=":[]"))
    with urllib.request.urlopen(
            urllib.request.Request(f"https://{HOST}{ruta}", headers=H), timeout=45) as r:
        return json.loads(r.read())


print("=== lo que hay guardado en el JSONL (hermetico) ===")
for linea in (BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8"):
    if "erm.tico" in linea and "osa" in linea:
        o = json.loads(linea)
        print(f"  ean={o['ean']} id={o.get('id')} sku={o.get('sku')}")
        print(f"  {o['name']}")
        print(f"  price={o['price']} list={o.get('list_price')} dto={o.get('discount')}")
        print(f"  link={o.get('link')}")
        break

print("\n=== la API por 'hermetico rosa' ===")
d = api("fts:hermetico rosa", 20)
vistos = set()
for p in d or []:
    for item in p.get("items") or []:
        s = (item.get("sellers") or [{}])[0]
        co = s.get("commertialOffer") or {}
        ean = item.get("ean")
        if ean in vistos:
            continue
        vistos.add(ean)
        print(f"  {p.get('productName')[:56]}")
        print(f"    ean={ean} item={item.get('itemId')} seller={s.get('sellerId')}")
        print(f"    Price={co.get('Price')} ListPrice={co.get('ListPrice')} "
              f"PriceWithoutDiscount={co.get('PriceWithoutDiscount')} "
              f"disp={co.get('IsAvailable')}")
        teasers = co.get("PromotionTeasers") or []
        if teasers:
            for t in teasers:
                print(f"      teaser: {t.get('Name')}")
