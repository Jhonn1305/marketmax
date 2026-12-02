"""El caso exacto del usuario: hermetico San Remo rosa 430cc.

Web (con sesion): $2.500,00
JSONL: price=1750 list=2500 dto=-30%
Recien consultado por EAN: Price=2500 List=2500

Entonces el JSONL NO coincide con la API. Hay que ver si el precio 1750 sale
de un ITEM DISTINTO (el producto tiene varios items/variantes) o de otra
pagina del catalogo.

Se prueba el mismo producto por 4 caminos y con todos sus items.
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


def get(**kw):
    p = [f"_from={kw.get('desde',0)}", f"_to={kw.get('hasta',9)}", "sc=1"]
    for f in kw.get("fqs", []):
        p.append("fq=" + urllib.parse.quote(f, safe=":[]"))
    url = f"https://{HOST}{CS}?{'&'.join(p)}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=45) as r:
        return json.loads(r.read())


def todos_los_items(p):
    out = []
    for item in p.get("items") or []:
        for s in item.get("sellers") or []:
            co = s.get("commertialOffer") or {}
            if (co.get("Price") or 0) <= 0:
                continue
            out.append({
                "item": item.get("itemId"), "ean": item.get("ean"),
                "seller": str(s.get("sellerId")),
                "Price": co.get("Price"), "List": co.get("ListPrice"),
                "PWD": co.get("PriceWithoutDiscount"),
                "disp": co.get("IsAvailable"),
            })
    return out


print("=== A. por EAN (unico producto) ===")
d = get(fqs=[f"alternateIds_Ean:{EAN}"])
for p in d:
    print(f"  productId={p.get('productId')} {p.get('productName')}")
    for it in todos_los_items(p):
        print(f"    {it}")

print("\n=== B. mismo producto con page=2 / otra ventana ===")
d = get(fqs=[f"alternateIds_Ean:{EAN}"], desde=0, hasta=49)
for p in d:
    print(f"  productId={p.get('productId')}: {todos_los_items(p)}")

print("\n=== C. por productId sin filtro ===")
pid = d[0].get("productId") if d else None
if pid:
    for p in get(fqs=[f"productId:{pid}"], hasta=9):
        print(f"  {p.get('productName')}: {todos_los_items(p)}")

print("\n=== D. busqueda por texto (como un usuario) ===")
for q in ("hermetico", "san remo"):
    url = (f"https://{HOST}{CS}?_from=0&_to=19&sc=1&ft={urllib.parse.quote(q)}")
    try:
        with urllib.request.urlopen(
                urllib.request.Request(url, headers=H), timeout=45) as r:
            dd = json.loads(r.read())
    except Exception as e:
        print(f"  '{q}': {type(e).__name__}")
        continue
    for p in dd:
        if str(p.get("productId")) == str(pid):
            print(f"  '{q}' -> {p.get('productName')}: {todos_los_items(p)}")
            break

print("\n=== E. el JSONL guardado ===")
for linea in (Path(__file__).resolve().parent.parent.parent / "CARREFOUR"
              / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8"):
    if EAN in linea:
        o = json.loads(linea)
        print(f"  price={o['price']} list={o.get('list_price')} dto={o.get('discount')}")
        print(f"  sku guardado={o.get('sku')} id={o.get('id')}")
        break
