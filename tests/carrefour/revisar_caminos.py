"""¿La busqueda paginada devuelve precios distintos que la consulta por EAN?

El JSONL se arma con la busqueda paginada (products/search?...&_from/_to).
La verificacion se hace por EAN (fq=alternateIds_Ean).

Si esos dos caminos devuelven precios distintos para el MISMO producto, el
scraper esta guardando el precio de otro lado (listado de ofertas, cache de
pagina, o campo distinto).

Prueba decisiva: pedir el MISMO producto por los dos caminos y comparar precio,
ListPrice y PriceWithoutDiscount.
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

# El producto del bug: Molde para Torta Ilko (jsonl 20650 / api 29500)
CASO = {"nombre": "Molde para Torta Ilko", "ean": None,
        "jsonl_price": 20650.0, "jsonl_list": 29500.0}


def get(fqs, desde=0, hasta=4):
    p = [f"_from={desde}", f"_to={hasta}", "sc=1"]
    p += ["fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs]
    with urllib.request.urlopen(
            urllib.request.Request(f"https://{HOST}{CS}?{'&'.join(p)}", headers=H),
            timeout=45) as r:
        return json.loads(r.read())


def resumen(p):
    for item in p.get("items") or []:
        for s in item.get("sellers") or []:
            if str(s.get("sellerId")) != "1":
                continue
            co = s.get("commertialOffer") or {}
            if (co.get("Price") or 0) > 0:
                return {"item": item.get("itemId"), "Price": co.get("Price"),
                        "List": co.get("ListPrice"),
                        "PWD": co.get("PriceWithoutDiscount")}
    return None


print("=== 1. encontrar el EAN del Molde Ilko en el JSONL ===")
for linea in (Path(__file__).resolve().parent.parent.parent / "CARREFOUR"
              / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8"):
    o = json.loads(linea)
    if "Molde para Torta Ilko" in o.get("name", ""):
        CASO["ean"] = o["ean"]
        CASO["jsonl_price"] = o["price"]
        CASO["jsonl_list"] = o.get("list_price")
        print(f"  ean={o['ean']} jsonl price={o['price']} list={o.get('list_price')} "
              f"dto={o.get('discount')}")
        print(f"  {o['name']}")
        print(f"  link={o.get('link')}")
        break

if not CASO["ean"]:
    print("  no encontrado")
    raise SystemExit(1)

print("\n=== 2. por EAN (fq=alternateIds_Ean) ===")
d = get([f"alternateIds_Ean:{CASO['ean']}"])
for p in d:
    print(f"  {p.get('productName')}")
    print(f"    {resumen(p)}")

print("\n=== 3. por productId ===")
pid = None
for p in d:
    pid = p.get("productId")
if pid:
    d2 = get([f"productId:{pid}"])
    for p in d2:
        print(f"  {p.get('productName')}")
        print(f"    {resumen(p)}")

print("\n=== 4. busqueda paginada por categoria (como hace el scraper) ===")
# Hogar suele tenerlo; se busca en las primeras paginas
encontrado = False
for cat in ("71", "161"):
    for desde in range(0, 2550, 50):
        dd = get([f"C:{cat}", "P:[1 TO 99999999]"], desde, desde + 49)
        if not dd:
            break
        for p in dd:
            if p.get("productId") == pid:
                print(f"  encontrado en categoria {cat}, _from={desde}")
                print(f"    {resumen(p)}")
                encontrado = True
                break
        if encontrado:
            break
    if encontrado:
        break
if not encontrado:
    print("  no aparecio en las primeras paginas de esas categorias")

print("\n=== 5. productos/search CON fq=P: (el filtro de precio del scraper) ===")
d3 = get([f"productId:{pid}", "P:[1 TO 99999999]"])
for p in d3:
    print(f"  con fq=P: {resumen(p)}")
d4 = get([f"productId:{pid}"])
for p in d4:
    print(f"  sin fq=P: {resumen(p)}")
