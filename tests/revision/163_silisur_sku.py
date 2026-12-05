"""Sonda 74: que paso con el SKU 16630 (Lava autos Silisur).

Hallazgos previos:
    JSONL      : price=4.975,96   list=7.500   ean=7796399000563  sku=16630
    API sin ck : Price=8.100
    API con ck : Price=11.199
    carrito    : HTTP 400
    base       : carrefour 4.975,96  -34%  avail=1

Se investiga:
  A) ¿el SKU 16630 existe todavia? buscar por skuId / EAN / el link
  B) por que el carrito da 400 (¿el seller? ¿el formato?)
  C) de donde salio el 4.975,96 (¿alguna corrida anterior?)
  D) el nombre: la pagina muestra "Shampoo Lava Coche..." pero Carrefour
     dice "Lava autos Silisur con silicona 600 cc." ¿de donde sale?
"""
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"
SKU = "16630"
EAN = "7796399000563"


def pedir(ruta, metodo="GET", cuerpo=None, con_cookie=False, timeout=90):
    h = {"User-Agent": UA, "Accept": "application/json",
         "Content-Type": "application/json"}
    if con_cookie:
        from tests.revision.cookie import SEGMENTO  # noqa: F401
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo,
                                 headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:400]
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"


print("=" * 78)
print("A) ¿EL SKU 16630 EXISTE TODAVIA?")
print("=" * 78)
for etiqueta, ruta in (
        ("por skuId", f"/api/catalog_system/pub/products/search?fq=skuId:{SKU}&sc=1"),
        ("por EAN", f"/api/catalog_system/pub/products/search?fq=alternateIds_Ean:{EAN}&sc=1"),
        ("ISearch (el que usa la web)",
         f"/api/io/_v/api/intelligent-search/product_search?query={EAN}&count=3&sc=1"),
):
    st, b = pedir(ruta)
    print(f"\n  {etiqueta}: HTTP {st}")
    if st in (200, 206) and b:
        try:
            d = json.loads(b)
        except ValueError:
            print(f"    respuesta no JSON: {b[:150]}")
            continue
        if isinstance(d, dict):
            prods = d.get("products") or []
        else:
            prods = d
        print(f"    productos: {len(prods)}")
        for p in prods[:3]:
            print(f"      {str(p.get('productName'))[:50]}  "
                  f"id={p.get('productId')}")
    else:
        print(f"    {b[:150]}")

print("\n" + "=" * 78)
print("B) EL CARRITO: por que 400")
print("=" * 78)
st, b = pedir("/api/checkout/pub/orderForm?sc=1")
print(f"  crear carrito: HTTP {st}")
if st == 200:
    oid = json.loads(b)["orderFormId"]
    print(f"  orderFormId: {oid}")
    for etiqueta, cuerpo in (
            ("1 unidad", {"orderItems": [{"id": SKU, "quantity": 1, "seller": "1"}]}),
            ("2 unidades", {"orderItems": [{"id": SKU, "quantity": 2, "seller": "1"}]}),
            ("sin seller", {"orderItems": [{"id": SKU, "quantity": 1}]}),
            ("seller 1 string",
             {"orderItems": [{"id": SKU, "quantity": 1, "seller": "1"}]}),
    ):
        st2, b2 = pedir(f"/api/checkout/pub/orderForm/{oid}/items?sc=1",
                        "POST", json.dumps(cuerpo))
        print(f"\n  {etiqueta}: HTTP {st2}")
        print(f"    {b2[:250] if st2 != 200 else 'OK'}")
        if st2 == 200:
            for it in json.loads(b2).get("items") or []:
                print(f"      qty={it.get('quantity')} "
                      f"price={(it.get('price') or 0)/100:,.2f} "
                      f"selling={(it.get('sellingPrice') or 0)/100:,.2f}")

print("\n" + "=" * 78)
print("C) EL HISTORIAL DE PRECIOS EN LA BASE")
print("=" * 78)
import sqlite3

con = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
print("  price_history para este EAN:")
for r in con.execute(
        "select date, price, available, list from price_history "
        "where ean = ? order by date desc limit 10", (EAN,)):
    print("   ", r)
print("\n  datos del producto:")
for r in con.execute(
        "select ean, name, brand, updated_at, quarantine from products "
        "where ean = ?", (EAN,)):
    print("   ", r)
print("\n  nombre en VEA / Jumbo / COTO para el mismo EAN:")
for r in con.execute(
        "select store_id, price, link from store_prices where ean = ?", (EAN,)):
    print("   ", r)
