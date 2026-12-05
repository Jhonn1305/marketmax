"""Sonda 54: la regla de centavos, calculada desde el total crudo del carrito.

Para no volver a adivinar, se mira la LINEA CRUDA de cada vino: price,
sellingPrice, quantity, unitMultiplier y priceDefinition. Con esos numeros se
prueba cada formula contra el precio de la ficha, y se elige la que coincide.

Fichas medidas antes:
    Vino Cabernet Reserva         9.433,33
    Vino Malbec Nave              4.419,33
    Espumante Salentein          12.133,33
    Vino Malbec Tierra del Fuego  8.000,00
    Vino cabernet franc Salentein 16.733,33
"""
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"

FICHAS = {
    "cabernet reserva": 9433.33,
    "malbec nave": 4419.33,
    "salentein brut": 12133.33,
    "tierra del f": 8000.00,
    "cabernet franc sale": 16733.33,
}


def pedir(ruta, metodo="GET", cuerpo=None, timeout=120):
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:  # noqa: BLE001
        return 0, ""


filas = [json.loads(l) for l in
         open(r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl",
              encoding="utf-8")]
elegidos = []
for clave, ficha in FICHAS.items():
    f = next((x for x in filas if clave in (x.get("name") or "").lower()), None)
    if f:
        elegidos.append((f["sku"], f["name"], ficha))

print(f"{len(elegidos)} vinos encontrados\n")

st, b = pedir("/api/checkout/pub/orderForm?sc=1")
oid = json.loads(b)["orderFormId"]
st2, b2 = pedir(f"/api/checkout/pub/orderForm/{oid}/items?sc=1", "POST",
                json.dumps({"orderItems": [
                    {"id": s, "quantity": 3, "seller": "1"}
                    for s, _n, _f in elegidos]}))
d = json.loads(b2)

print("=" * 92)
print("LINEAS CRUDAS (3 unidades, que es lo que activa el 3x2)")
print("=" * 92)
porid = {str(i.get("id")): i for i in d.get("items") or []}
for sku, nombre, ficha in elegidos:
    it = porid.get(sku)
    if not it:
        print(f"\n{nombre}: no entro al carrito")
        continue
    q = it.get("quantity")
    price = it.get("price")
    sell = it.get("sellingPrice")
    pd = it.get("priceDefinition") or {}
    total = pd.get("total")
    print(f"\n{nombre}")
    print(f"  qty={q}  um={it.get('unitMultiplier')}  ficha=${ficha:,.2f}")
    print(f"  price={price}  sellingPrice={sell}  priceDefinition.total={total}")

    # candidatos, todos en pesos
    c_sell = sell / 100
    c_sell_round = round(c_sell, 2)
    c_sell_trunc = int(c_sell * 100) / 100
    c_sell_up = -(-c_sell * 100 // 1) / 100
    c_total = (total / 100) / q if total else None
    c_total_round = round(c_total, 2) if c_total else None
    c_total_up = (-(-c_total * 100 // 1) / 100) if c_total else None

    def ok(v):
        return v is not None and abs(v - ficha) < 0.02

    print(f"  selling/100          = {c_sell:.4f}  {'<-- FICHA' if ok(c_sell_round) else ''}")
    if c_total is not None:
        print(f"  (total/100)/q        = {c_total:.4f}  {'<-- FICHA' if ok(c_total_round) else ''}")
        print(f"  techo de (total/100)/q = {c_total_up:.2f}  {'<-- FICHA' if ok(c_total_up) else ''}")
    print(f"  techo de selling/100 = {c_sell_up:.2f}  {'<-- FICHA' if ok(c_sell_up) else ''}")

print("\n" + "=" * 92)
print("VEREDICTO: cual de las 5 formulas acierta en los 5")
print("=" * 92)
formulas = {"round(selling/100)": 0, "techo(selling/100)": 0,
            "round(total/100/q)": 0, "techo(total/100/q)": 0}
for sku, nombre, ficha in elegidos:
    it = porid.get(sku)
    if not it:
        continue
    q = it.get("quantity")
    sell = it.get("sellingPrice") / 100
    total = ((it.get("priceDefinition") or {}).get("total") or 0) / 100
    if abs(round(sell, 2) - ficha) < 0.02:
        formulas["round(selling/100)"] += 1
    if abs((-(-sell * 100 // 1) / 100) - ficha) < 0.02:
        formulas["techo(selling/100)"] += 1
    if total and abs(round(total / q, 2) - ficha) < 0.02:
        formulas["round(total/100/q)"] += 1
    if total and abs((-(-(total / q) * 100 // 1) / 100) - ficha) < 0.02:
        formulas["techo(total/100/q)"] += 1
for k, v in formulas.items():
    print(f"  {k:<26} {v}/{len(elegidos)}")
