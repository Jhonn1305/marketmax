"""Sonda 73: el Lava autos Silisur - ¿de donde sale el $4.976?

Ficha de Carrefour:
    $ 8.449,35 c/u
    $ 12.999,00
    Precio sin Impuestos Nacionales: $ 10.742,98 c/u
    2do al 70% combinable

Nuestro: $4.976 con "-60%" y "34%Dto"

Cuentas a probar:
    8.449,35 / 4.976 = 1,6980
    12.999,00 / 4.976 = 2,6123
    Nuestro parece que aplico el 2do al 70% como si fuera unitario.

Se mira:
  1) la fila del JSONL de Carrefour
  2) el catalogo CON y SIN la cookie de la sucursal
  3) la linea del carrito (de donde sale el precio real)
  4) la base
"""
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"
SEGMENTO = (
    "eyJjYW1wYWlnbnMiOm51bGwsImNoYW5uZWwiOiIxIiwicHJpY2VUYWJsZXMiOm51bGwsInJlZ2lv"
    "bklkIjoiVTFjalkyRnljbVZtYjNWeVlYSXdNRFU1TzJOaGNuSmxabTkxY21GeU1EZzVPUT09IiwidXRt"
    "X2NhbXBhaWduIjpudWxsLCJ1dG1fc291cmNlIjpudWxsLCJ1dG1pX2NhbXBhaWduIjpudWxsLCJj"
    "dXJyZW5jeUNvZGUiOiJBUlMiLCJjdXJyZW5jeVN5bWJvbCI6IiQiLCJjb3VudHJ5Q29kZSI6IkFS"
    "RyIsImN1bHR1cmVJbmZvIjoiZXMtQVIiLCJhZG1pbl9jdWx0dXJlSW5mbyI6ImVzLUFSIiwiY2hh"
    "bm5lbFByaXZhY3kiOiJwdWJsaWMiLCJmYWNldHMiOiJkZWxpdmVyeVpvbmVzSGFzaD05NTBkMTA4"
    "NDk3MmM5NDMwMDE2ODc0MGQ4NjM1NDcwOTtwaWNrdXBQb2ludHNIYXNoPTMyOTljZTUzOWRhNzYx"
    "MWRmNTU5MDU1MDAzZWIyOGQ2O2NvdW50cnk9QVJHO2Nvb3JkaW5hdGVzPS02OC44NDc0NzcyLCAt"
    "MzIuOTIyNDcwNTsifQ")


def pedir(ruta, cookie=False, metodo="GET", cuerpo=None):
    h = {"User-Agent": UA, "Accept": "application/json",
         "Content-Type": "application/json"}
    if cookie:
        h["Cookie"] = f"vtex_segment={SEGMENTO}"
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo,
                                 headers=h)
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        return {"__error": f"{type(e).__name__}: {e}"}


print("=" * 78)
print("1) LA FILA DEL JSONL DE CARREFOUR")
print("=" * 78)
ruta = r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl"
hallados = []
for linea in open(ruta, encoding="utf-8"):
    d = json.loads(linea)
    n = (d.get("name") or "").lower()
    if "silisur" in n:
        hallados.append(d)
for d in hallados:
    for k in sorted(d):
        print(f"  {k:<16} = {d[k]!r}")
    print()

if not hallados:
    print("  NO esta en el JSONL")
    raise SystemExit(0)

sku = hallados[0].get("sku")
ean = hallados[0].get("ean")

print("=" * 78)
print("2) EL CATALOGO: sin cookie vs con cookie de la sucursal")
print("=" * 78)
for etiqueta, ck in (("SIN cookie", False), ("CON cookie", True)):
    d = pedir(f"/api/catalog_system/pub/products/search"
              f"?fq=alternateIds_Ean:{ean}&sc=1", cookie=ck)
    if "__error" in d:
        print(f"  {etiqueta}: {d['__error']}")
        continue
    print(f"\n  {etiqueta}:")
    for p in d:
        for it in p.get("items") or []:
            for s in it.get("sellers") or []:
                if str(s.get("sellerId")) != "1":
                    continue
                co = s.get("commertialOffer") or {}
                print(f"    IsAvailable  = {co.get('IsAvailable')}")
                print(f"    Price        = {co.get('Price')}")
                print(f"    ListPrice    = {co.get('ListPrice')}")
                print(f"    PriceWD      = {co.get('PriceWithoutDiscount')}")
                t = co.get("Teasers") or []
                for x in t:
                    print(f"    Teaser       = {x.get('Name')}")

print("\n" + "=" * 78)
print("3) EL CARRITO: precio con 50 unidades y con 2")
print("=" * 78)
for cant in (50, 2, 3):
    of = pedir("/api/checkout/pub/orderForm?sc=1")
    if "__error" in of:
        print(f"  {cant}u: no se pudo crear el carrito")
        continue
    oid = of["orderFormId"]
    d = pedir(f"/api/checkout/pub/orderForm/{oid}/items?sc=1", "POST",
              json.dumps({"orderItems": [
                  {"id": sku, "quantity": cant, "seller": "1"}]}))
    if "__error" in d:
        print(f"  {cant}u: {d['__error']}")
        continue
    for it in d.get("items") or []:
        q = it.get("quantity") or 0
        price = (it.get("price") or 0) / 100
        sell = (it.get("sellingPrice") or 0) / 100
        um = it.get("unitMultiplier") or 1
        print(f"  pedi {cant:>2} -> qty={q:<3} price={price:>10,.2f} "
              f"selling={sell:>10,.2f} um={um} "
              f"unitario={sell/q/um if q else 0:>8,.2f}")
        tags = it.get("priceTags") or []
        for t in tags:
            print(f"      tag: value={t.get('value')} "
                  f"raw={t.get('rawValue')} name={str(t.get('name'))[-30:]}")
    for m in (d.get("messages") or [])[:3]:
        print(f"      MSG {m.get('code')}")

print("\n" + "=" * 78)
print("4) LA BASE")
print("=" * 78)
import sqlite3

con = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
for r in con.execute(
        "select p.name, sp.store_id, sp.price, sp.discount, sp.available "
        "from products p join store_prices sp on sp.ean = p.ean "
        "where p.ean = ?", (ean,)):
    print("  ", r)

print("\n" + "=" * 78)
print("5) LAS CUENTAS")
print("=" * 78)
ficha = 8449.35
nuestro = 4976.0
lista = 12999.0
print(f"  ficha        : {ficha:>10,.2f}")
print(f"  lista        : {lista:>10,.2f}")
print(f"  nuestro      : {nuestro:>10,.2f}")
print(f"  ficha/nuestro: {ficha/nuestro:.4f}")
print(f"  lista/nuestro: {lista/nuestro:.4f}")
print(f"  ficha * 0,70 : {ficha*0.70:>10,.2f}   (si fuera 2do al 70% sobre la ficha)")
print(f"  lista * 0,70 : {lista*0.70:>10,.2f}")
print(f"  ficha * 0,589: {ficha*0.589:>10,.2f}")
print(f"  lista * 0,383: {lista*0.383:>10,.2f}")
