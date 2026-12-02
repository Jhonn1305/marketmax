"""MARKETPLACE: Carrefour tiene vendedores externos, no solo "seller 1".

El hallazgo clave: la RAM Adata viene del seller `Producteca70438`, un
marketplace, NO de Carrefour. Y hay productos con el MISMO EAN en dos
productId distintos (1760833 y 1764022).

Esto rompe la comparacion:
  - un producto de marketplace de $3.201.533 se compara contra VEA/COTO
    como si fuera Carrefour
  - el mismo EAN aparece dos veces y gana el que se proceso primero

VEA y Jumbo filtran por sellerId == "1". Carrefour NO. Hay que medir:
  1. cuantos productos vienen de seller 1 vs marketplaces
  2. cuantos precios de marketplace hay hoy guardados
  3. cuantos EAN estan duplicados en el JSONL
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


def api(desde, hasta=49):
    ruta = (f"{CS}?sc=1&_from={desde}&_to={hasta}&fq="
            + urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
    with urllib.request.urlopen(
            urllib.request.Request(f"https://{HOST}{ruta}", headers=H), timeout=45) as r:
        return json.loads(r.read())


print("=== 1. sellers en una muestra grande del catalogo ===")
sellers = Counter()
con_precio_seller = Counter()
for desde in range(0, 3000, 50):
    try:
        d = api(desde)
    except Exception:
        break
    if not d:
        break
    for p in d:
        for item in p.get("items") or []:
            for s in item.get("sellers") or []:
                co = s.get("commertialOffer") or {}
                sid = str(s.get("sellerId"))
                sellers[sid] += 1
                if (co.get("Price") or 0) > 0:
                    con_precio_seller[sid] += 1

print(f"  {len(sellers)} sellers distintos")
for sid, n in sellers.most_common(12):
    print(f"    seller={sid:24} ofertas={n:<6} con_precio={con_precio_seller[sid]}")

print("\n=== 2. el JSONL actual: cuantos EAN duplicados? ===")
vistos = Counter()
total = 0
with (BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8") as f:
    for linea in f:
        if linea.strip():
            o = json.loads(linea)
            vistos[o["ean"]] += 1
            total += 1
dups = {e: n for e, n in vistos.items() if n > 1}
print(f"  {total} lineas, {len(vistos)} EAN unicos, {len(dups)} duplicados")

print("\n=== 3. cuantos productos del JSONL NO son del seller 1? ===")
# Recorrer las primeras paginas y mapear EAN -> seller con precio
ean_seller = {}
for desde in range(0, 3000, 50):
    try:
        d = api(desde)
    except Exception:
        break
    if not d:
        break
    for p in d:
        for item in p.get("items") or []:
            ean = (item.get("ean") or "").strip()
            if not ean:
                continue
            for s in item.get("sellers") or []:
                co = s.get("commertialOffer") or {}
                if (co.get("Price") or 0) > 0:
                    ean_seller.setdefault(ean, set()).add(str(s.get("sellerId")))

market = [e for e, ss in ean_seller.items() if ss and ss != {"1"}]
print(f"  EAN con precio: {len(ean_seller)}")
print(f"  EAN cuyo unico seller NO es 1: {len(market)}")
print(f"  ejemplos: {[(e, sorted(ean_seller[e])) for e in market[:8]]}")
