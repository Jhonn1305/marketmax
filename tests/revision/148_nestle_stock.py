"""Sonda 62: el Chocolate Nestle semi amargo aparece CON STOCK y sin estarlo.

Sintoma (usuario): la pagina muestra Carrefour $596 con "-75%" por encima de
COTO, pero la ficha de Carrefour dice "No Disponible".

En la ficha:
    $ 8.836,00 por 100 G.       <- ojo, es por 100 gramos, no por el producto
    2do al 80% Carrefour credito
    Precio sin Impuestos Nacionales: $ 1.825,62 c/u
    No Disponible

8.836 / 100 = 88,36 el gramo... y el producto es de 25 grs.
25 grs * 88,36 = 2.209. Pero el "sin impuestos" dice 1.825,62 c/u.

Y nuestro 596: 8.836 * 0,0675? Hay que medirlo.

Se mira:
  1) la fila del JSONL de Carrefour
  2) la linea del carrito (es lo que decide el stock)
  3) el catalogo crudo: unitMultiplier, measurementUnit
"""
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"

print("=" * 78)
print("1) LA FILA DEL JSONL DE CARREFOUR")
print("=" * 78)
ruta = r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl"
hallados = []
for linea in open(ruta, encoding="utf-8"):
    d = json.loads(linea)
    n = (d.get("name") or "").lower()
    if "semiamargo" in n or ("semi amargo" in n and "nestle" in n):
        hallados.append(d)
for d in hallados:
    for k in sorted(d):
        print(f"  {k:<16} = {d[k]!r}")
    print()

print("=" * 78)
print("2) LA BASE: que dice SQLite")
print("=" * 78)
import sqlite3

con = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
for d in hallados:
    for r in con.execute(
            "select store_id, price, discount, available from store_prices "
            "where ean = ?", (d["ean"],)):
        print(f"  ean={d['ean']} {r[0]}: price={r[1]} disc={r[2]} avail={r[3]}")

print("\n" + "=" * 78)
print("3) EL CATALOGO CRUDO: unidad y precio")
print("=" * 78)
for d in hallados:
    u = (f"{BASE}/api/catalog_system/pub/products/search"
         f"?fq=alternateIds_Ean:{d['ean']}&sc=1")
    req = urllib.request.Request(u)
    req.add_header("User-Agent", UA)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            prod = json.loads(r.read().decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        print(f"  {d['ean']}: FAIL {type(e).__name__}")
        continue
    for p in prod:
        for it in p.get("items") or []:
            print(f"  item {it.get('itemId')} um={it.get('unitMultiplier')} "
                  f"mu={it.get('measurementUnit')}")
            for s in it.get("sellers") or []:
                co = s.get("commertialOffer") or {}
                print(f"    seller {s.get('sellerId')} "
                      f"Price={co.get('Price')} "
                      f"List={co.get('ListPrice')} "
                      f"Available={co.get('IsAvailable')}")

print("\n" + "=" * 78)
print("4) EL CARRITO: ¿entra? ¿con cuanta cantidad?")
print("=" * 78)
for d in hallados:
    st, b = (None, None)
    try:
        req = urllib.request.Request(f"{BASE}/api/checkout/pub/orderForm?sc=1")
        req.add_header("User-Agent", UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            of = json.loads(r.read().decode())
        oid = of["orderFormId"]
        cuerpo = json.dumps({"orderItems": [
            {"id": d["sku"], "quantity": 50, "seller": "1"}]}).encode()
        req2 = urllib.request.Request(
            f"{BASE}/api/checkout/pub/orderForm/{oid}/items?sc=1",
            data=cuerpo, method="POST")
        for k, v in (("User-Agent", UA), ("Accept", "application/json"),
                     ("Content-Type", "application/json")):
            req2.add_header(k, v)
        with urllib.request.urlopen(req2, timeout=90) as r2:
            dc = json.loads(r2.read().decode())
    except Exception as e:  # noqa: BLE001
        print(f"  {d['name'][:40]}: FAIL {type(e).__name__}: {e}")
        continue
    items = dc.get("items") or []
    print(f"  {d['name'][:48]}")
    if not items:
        print("    NO ENTRO al carrito -> sin stock")
    for it in items:
        q = it.get("quantity")
        print(f"    qty={q} price={it.get('price')/100:,.2f} "
              f"selling={it.get('sellingPrice')/100:,.2f} "
              f"um={it.get('unitMultiplier')}")
    for m in (dc.get("messages") or [])[:4]:
        print(f"    MSG {m.get('code')}: {str(m.get('text'))[:80]}")

print("\n" + "=" * 78)
print("5) LAS CUENTAS")
print("=" * 78)
for d in hallados:
    print(f"  {d['name'][:44]}")
    print(f"    nuestro price     : {d.get('price')}")
    print(f"    nuestro list_price: {d.get('list_price')}")
    print(f"    ficha dice        : 8.836,00 por 100 G.")
    for x in (d.get("price") or 0, 8836.0):
        if x:
            print(f"    8.836 / {x} = {8836.0/x:.4f}")
