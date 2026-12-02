"""Carrefour, paso 26: unitMultiplier — como lo tratan VEA y COTO (control).

Si en VEA y COTO el precio ya viene POR KILO aunque el multiplier sea 0.5, y en
Carrefour pasa lo mismo, entonces NO hay que dividir ni multiplicar: el precio
es comparable directo. Esto se comprueba comparando el MISMO producto en los
tres supers.

Banana es el caso ideal: es el mismo producto en todos lados.
"""
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "utils"))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"

# Lo que ya tenemos scrapeado
for nombre, archivo, campo in (
        ("VEA", BASE / "VEA" / "vea_catalogo_v4.jsonl", "unit_multiplier"),
        ("COTO", BASE / "COTO" / "coto_catalogo_v1.jsonl", "unit_multiplier"),
        ("Jumbo", BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl", "unit_multiplier")):
    if not archivo.exists():
        continue
    ejemplos = []
    with open(archivo, encoding="utf-8") as f:
        for linea in f:
            o = json.loads(linea)
            m = o.get(campo)
            if m not in (1, 1.0, None):
                ejemplos.append((o.get("name"), o.get("ean"), o.get("price"), m))
            if len(ejemplos) >= 5:
                break
    print(f"=== {nombre}: productos con {campo} != 1 ===")
    if ejemplos:
        for nom, ean, pr, m in ejemplos:
            print(f"  {str(nom)[:46]:46} ean={ean} price={pr} mult={m}")
    else:
        print("  (ninguno en el JSONL: el scraper los normaliza a 1)")

# Y el mismo producto en la base
import sqlite3
con = sqlite3.connect(BASE / "db" / "marketmax.db")
print("\n=== Banana (EAN 2508844000005) en la base de los tres ===")
for r in con.execute("SELECT store_id, price, unit_price, available FROM store_prices "
                     "WHERE ean = '2508844000005'"):
    print(f"  {r[0]:6} price={r[1]} unit_price={r[2]} stock={r[3]}")
print("\n=== Queso cremoso Puyehue (2505587000002) ===")
for r in con.execute("SELECT store_id, price, unit_price, available FROM store_prices "
                     "WHERE ean = '2505587000002'"):
    print(f"  {r[0]:6} price={r[1]} unit_price={r[2]} stock={r[3]}")
con.close()

# Que hace Carrefour con la banana: precio por kg o por 0.5 kg?
print("\n=== Carrefour: banana precio real ===")
import base64
SESION = BASE / "tests" / "carrefour" / "carrefour_sesion.json"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")
seg = base64.b64encode(json.dumps({
    "channel": "1", "regionId": REGION_MZ, "currencyCode": "ARS",
    "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
    "channelPrivacy": "public"}).encode()).decode()
cookies = {c["name"]: c["value"]
           for c in json.loads(SESION.read_text(encoding="utf-8"))["cookies"]}
H = {"User-Agent": UA, "Accept": "application/json",
     "Cookie": f"vtex_session={cookies['vtex_session']}; vtex_segment={seg}"}
ruta = ("/api/catalog_system/pub/products/search?sc=1&_from=0&_to=4&fq="
        + urllib.parse.quote("alternateIds_Ean:2508844000005", safe=":[]"))
req = urllib.request.Request(f"https://www.carrefour.com.ar{ruta}", headers=H)
with urllib.request.urlopen(req, timeout=45) as r:
    d = json.loads(r.read())
if d:
    p = d[0]
    print(f"  nombre: {p.get('productName')}")
    print(f"  descripcion: {str(p.get('description'))[:100]}")
    for item in p.get("items") or []:
        co = ((item.get("sellers") or [{}])[0].get("commertialOffer") or {})
        print(f"  itemId={item.get('itemId')} ean={item.get('ean')} "
              f"unitMultiplier={item.get('unitMultiplier')} "
              f"measurementUnit={item.get('measurementUnit')} "
              f"unitFactor={item.get('unitFactor')}")
        print(f"  Price={co.get('Price')} ListPrice={co.get('ListPrice')}")
        print(f"  -> si Price es por kg: ${co.get('Price')}/kg")
        print(f"  -> si Price es por media unidad: ${(co.get('Price') or 0) * 2}/kg")
    # unitMultiplierUnrounded y demas campos de unidad
    for k in ("unitMultiplierUnrounded", "measurementUnitUnavailable"):
        if k in p:
            print(f"  {k}={p.get(k)}")
