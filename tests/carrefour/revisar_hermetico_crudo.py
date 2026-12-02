"""El hermetico: por que su Price guardado es 1750 si la API dice 2500.

Se mira el producto CRUDO, todos sus items y sellers, sin parsear. Si hay
varios items, `slim()` elegia el (av, -precio) "mejor", que con el signo
negativo elige el precio MAS ALTO... pero el ejemplo dice 1750 < 2500.
Hay que ver que hay realmente.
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
EAN = "7896359015160"

ruta = (f"{CS}?sc=1&_from=0&_to=4&fq="
        + urllib.parse.quote(f"alternateIds_Ean:{EAN}", safe=":[]"))
with urllib.request.urlopen(
        urllib.request.Request(f"https://{HOST}{ruta}", headers=H), timeout=45) as r:
    d = json.loads(r.read())

print(f"=== {len(d)} producto(s) para EAN {EAN} ===")
for p in d:
    print(f"\nproductId={p.get('productId')}  {p.get('productName')}")
    for item in p.get("items") or []:
        print(f"  item={item.get('itemId')} ean={item.get('ean')} "
              f"unitMult={item.get('unitMultiplier')}")
        for s in item.get("sellers") or []:
            co = s.get("commertialOffer") or {}
            print(f"    seller={str(s.get('sellerId')):18} name={str(s.get('sellerName'))[:18]:18} "
                  f"Price={co.get('Price')} List={co.get('ListPrice')} "
                  f"PriceWithoutDiscount={co.get('PriceWithoutDiscount')} "
                  f"disp={co.get('IsAvailable')}")

# Comparar: un producto del mismo lote con descuento real?
print("\n=== control: uno de los que si tienen descuento real ===")
EAN2 = "7896359015115"   # Hermetico cuadrado 920cc: JSONL price=2730 list=3900
ruta2 = (f"{CS}?sc=1&_from=0&_to=4&fq="
         + urllib.parse.quote(f"alternateIds_Ean:{EAN2}", safe=":[]"))
with urllib.request.urlopen(
        urllib.request.Request(f"https://{HOST}{ruta2}", headers=H), timeout=45) as r:
    d2 = json.loads(r.read())
for p in d2:
    print(f"productId={p.get('productId')}  {p.get('productName')}")
    for item in p.get("items") or []:
        for s in item.get("sellers") or []:
            co = s.get("commertialOffer") or {}
            if (co.get("Price") or 0) <= 0:
                continue
            print(f"    seller={s.get('sellerId')} Price={co.get('Price')} "
                  f"List={co.get('ListPrice')} "
                  f"PWD={co.get('PriceWithoutDiscount')}")

# Y un tercero con discount fuerte y comprobado
print("\n=== control 2: parlantes (JSONL 19000 / lista 29000) ===")
EAN3 = None
for linea in (Path(__file__).resolve().parent.parent.parent / "CARREFOUR"
              / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8"):
    o = json.loads(linea)
    if "Parlantes Genius" in o.get("name", ""):
        EAN3 = o["ean"]
        print(f"  JSONL: price={o['price']} list={o.get('list_price')} dto={o.get('discount')}")
        break
if EAN3:
    ruta3 = (f"{CS}?sc=1&_from=0&_to=4&fq="
             + urllib.parse.quote(f"alternateIds_Ean:{EAN3}", safe=":[]"))
    with urllib.request.urlopen(
            urllib.request.Request(f"https://{HOST}{ruta3}", headers=H), timeout=45) as r:
        d3 = json.loads(r.read())
    for p in d3:
        for item in p.get("items") or []:
            for s in item.get("sellers") or []:
                co = s.get("commertialOffer") or {}
                if (co.get("Price") or 0) <= 0:
                    continue
                print(f"    API: seller={s.get('sellerId')} Price={co.get('Price')} "
                      f"List={co.get('ListPrice')} PWD={co.get('PriceWithoutDiscount')}")
