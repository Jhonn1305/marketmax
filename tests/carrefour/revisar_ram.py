"""La RAM Adata: catalogo $320.153 vs web $3.201.533. Exactamente x10.

Eso NO es variacion de precio: es un error de escala en un producto. Hay que
encontrar la causa antes de seguir.

Sospechas:
  a) el producto tiene VARIOS items/sellers y se eligio uno con precio/10
  b) hay dos productos con el mismo EAN (un EAN repetido) y se guardo el otro
  c) el precio en el catalogo viene distinto al de la ficha (real del sitio)

Se revisan TODOS los items y sellers del producto en la API, y el EAN que se
guardo.
"""
import base64
import json
import re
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

# Encontrar el producto en el JSONL
objetivo = None
with (BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8") as f:
    for linea in f:
        if "Adata 16GB" in linea or "adata-16gb" in linea.lower():
            o = json.loads(linea)
            objetivo = o
            break

if not objetivo:
    print("no se encontro en el JSONL")
    raise SystemExit(1)

print("=== lo que se guardo en el JSONL ===")
for k in ("ean", "id", "sku", "name", "price", "list_price", "discount", "link"):
    print(f"  {k:12} {objetivo.get(k)}")


def seg(region):
    return base64.b64encode(json.dumps({
        "channel": "1", "regionId": region, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()


def api(fq, to=9):
    H = {"User-Agent": UA, "Accept": "application/json",
         "Cookie": f"vtex_segment={seg(REGION_MZ)}"}
    ruta = f"{CS}?sc=1&_from=0&_to={to}&fq=" + urllib.parse.quote(fq, safe=":[]")
    with urllib.request.urlopen(
            urllib.request.Request(f"https://{HOST}{ruta}", headers=H), timeout=45) as r:
        return json.loads(r.read())


print("\n=== consulta por EAN en la API ===")
d = api(f"alternateIds_Ean:{objetivo['ean']}")
print(f"  productos devueltos: {len(d or [])}")
for p in d or []:
    print(f"  productId={p.get('productId')} {p.get('productName')[:60]}")
    for item in p.get("items") or []:
        print(f"    item={item.get('itemId')} ean={item.get('ean')} "
              f"mult={item.get('unitMultiplier')} unit={item.get('measurementUnit')}")
        for s in item.get("sellers") or []:
            co = s.get("commertialOffer") or {}
            print(f"      seller={s.get('sellerId')} Price={co.get('Price')} "
                  f"ListPrice={co.get('ListPrice')} disp={co.get('IsAvailable')}")

print("\n=== consulta por nombre (por si hay duplicado) ===")
d2 = api("name:" + objetivo["name"][:40].replace(" ", "+"))
for p in d2 or []:
    for item in p.get("items") or []:
        s = (item.get("sellers") or [{}])[0]
        co = s.get("commertialOffer") or {}
        print(f"  {p.get('productId'):>10} ean={item.get('ean'):15} "
              f"price={co.get('Price'):>12} {str(p.get('productName'))[:44]}")

print("\n=== la ficha en la web ===")
req = urllib.request.Request(objetivo["link"], headers={"User-Agent": UA})
with urllib.request.urlopen(req, timeout=45) as r:
    html = r.read().decode("utf-8", "replace")
m = re.search(r'"@type"\s*:\s*"Product".{0,3000}?"price"\s*:\s*"?([\d.,]+)"?', html, re.S)
print(f"  JSON-LD price = {m.group(1) if m else '?'}")
for m2 in re.finditer(r'"sku"\s*:\s*"([^"]+)"', html):
    print(f"  sku = {m2.group(1)}")
    break
