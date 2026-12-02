"""El hermetico San Remo: la web dice $2.500 y MarketMax muestra $1.750.

2500 x 0.7 = 1750 EXACTO. O sea que se guardo el precio YA rebajado como si fuera
el de gondola, y ademas se le aplico un -30% encima.

Hay que encontrar:
  1. el producto exacto (por la URL del usuario o por nombre)
  2. que dice la API AHORA: Price, ListPrice, PriceWithoutDiscount
  3. de donde salio el -30%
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
    try:
        with urllib.request.urlopen(
                urllib.request.Request(f"https://{HOST}{ruta}", headers=H), timeout=45) as r:
            return json.loads(r.read())
    except Exception as e:
        print(f"  [api] {fq[:50]} -> {type(e).__name__} {getattr(e,'code','')}")
        return []


print("=== buscar en el JSONL ===")
cands = []
with (BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8") as f:
    for linea in f:
        o = json.loads(linea)
        n = (o.get("name") or "").lower()
        if "herm" in n and ("rosa" in n or "sanremo" in n or "san remo" in n):
            cands.append(o)
for o in cands:
    print(f"  ean={o['ean']:<15} price={o['price']:<10} list={o.get('list_price')} "
          f"dto={o.get('discount')}  {o['name'][:50]}")
    print(f"      {o.get('link')}")

print("\n=== la API por cada EAN encontrado ===")
for o in cands:
    d = api(f"alternateIds_Ean:{o['ean']}")
    for p in d or []:
        for item in p.get("items") or []:
            for s in item.get("sellers") or []:
                co = s.get("commertialOffer") or {}
                sid = str(s.get("sellerId"))
                if (co.get("Price") or 0) <= 0:
                    continue
                print(f"  {p.get('productName')[:50]}")
                print(f"    seller={sid} Price={co.get('Price')} "
                      f"ListPrice={co.get('ListPrice')} "
                      f"PriceWithoutDiscount={co.get('PriceWithoutDiscount')}")
                for t in (co.get("PromotionTeasers") or []):
                    print(f"       teaser: {t.get('Name')}")

print("\n=== busca amplia por nombre en la API (san remo hermetico) ===")
for termino in ("hermetico+rectangular", "hermetico+rosa"):
    ruta = (f"{CS}?sc=1&_from=0&_to=19&fq="
            + urllib.parse.quote("P:[1 TO 99999999]", safe=":[]")
            + "&ft=" + termino)
    try:
        with urllib.request.urlopen(
                urllib.request.Request(f"https://{HOST}{ruta}", headers=H), timeout=45) as r:
            d = json.loads(r.read())
    except Exception as e:
        print(f"  {termino}: {type(e).__name__}")
        continue
    print(f"  '{termino}': {len(d)} resultados")
    for p in d[:6]:
        item = (p.get("items") or [{}])[0]
        s = (item.get("sellers") or [{}])[0]
        co = s.get("commertialOffer") or {}
        print(f"    {p.get('productName')[:52]:52} ean={item.get('ean')} "
              f"Price={co.get('Price')} list={co.get('ListPrice')}")
