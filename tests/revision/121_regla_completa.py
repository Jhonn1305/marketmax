"""Sonda 42: la regla escrita en codigo, validada sobre TODO el catalogo.

Regla a probar (sale de la sonda 120: la ficha muestra el precio del catalogo):

    unitMultiplier == 1   ->  usar `sellingPrice`
    unitMultiplier != 1   ->  usar el `Price` del catalogo (el carrito lo
                              multiplica por el multiplicador)

Y el stock, igual para los dos: `quantity` del carrito.

Se valida en los 2.550 productos que deja paginar el catalogo, comparando
contra las tres fuentes:
    ganador: unitMultiplier==1 ? sellingPrice : catalogo
"""
import json
import statistics
import urllib.error
import urllib.request

from collections import Counter  # noqa: E402

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"


def pedir(ruta, metodo="GET", cuerpo=None, timeout=120):
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(
        ruta if ruta.startswith("http") else BASE + ruta,
        data=datos, method=metodo)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:200]
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"[:150]


# ---------------------------------------------------------- catalogo
M = []
vistos = set()
d = 0
while d <= 2500:
    st, b = pedir(f"/api/catalog_system/pub/products/search?_from={d}&_to={d+49}&sc=1")
    if st not in (200, 206):
        break
    for p in json.loads(b):
        for it in (p.get("items") or []):
            sku = str(it.get("itemId") or "")
            if not sku or sku in vistos:
                continue
            sellers = it.get("sellers") or []
            s1 = next((s for s in sellers if str(s.get("sellerId")) == "1"), None)
            if not s1:
                continue
            co = s1.get("commertialOffer") or {}
            if (co.get("Price") or 0) <= 0:
                continue
            vistos.add(sku)
            M.append({"sku": sku, "nombre": p.get("productName"),
                      "um": it.get("unitMultiplier") or 1,
                      "seller": "1", "cat": float(co["Price"]),
                      "cat_list": co.get("ListPrice")})
    d += 50
print(f"catalogo: {len(M)} SKUs de Carrefour (seller 1) con precio")
print(f"  con unitMultiplier != 1: {sum(1 for x in M if x['um'] != 1)}")

# ---------------------------------------------------------- carrito
print("\npidiendo el carrito (300 por pedido, 8 unidades de cada uno)...")
car = {}
fallidos = 0
lotes = [M[i:i + 300] for i in range(0, len(M), 300)]
for n, lote in enumerate(lotes, 1):
    st, b = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        fallidos += 1
        continue
    o = json.loads(b).get("orderFormId")
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST",
                    json.dumps({"orderItems": [
                        {"id": x["sku"], "quantity": 8, "seller": x["seller"]}
                        for x in lote]}))
    if st2 != 200:
        fallidos += 1
        continue
    for it in json.loads(b2).get("items") or []:
        car[str(it.get("id"))] = it
    if n % 2 == 0:
        print(f"  {n}/{len(lotes)} carritos")
print(f"  {len(car)} lineas, {fallidos} carritos fallidos")

# ---------------------------------------------------------- regla
print("\n" + "=" * 78)
print("REGLA: unitMultiplier==1 -> sellingPrice | !=1 -> catalogo")
print("=" * 78)
gan = {}
for x in M:
    it = car.get(x["sku"])
    if not it:
        gan[x["sku"]] = ("sin_carrito", None)
        continue
    sp = (it.get("sellingPrice") or 0) / 100
    um = it.get("unitMultiplier") or x["um"]
    if um == 1:
        gan[x["sku"]] = ("selling", sp)
    else:
        gan[x["sku"]] = ("catalogo", x["cat"])

# sanity: multiplicador del carrito == multiplicador del catalogo
dif_um = [x for x in M if x["sku"] in car
          and (car[x["sku"]].get("unitMultiplier") or 1) != x["um"]]
print(f"  multiplicador carrito != catalogo: {len(dif_um)}")

pesados = [x for x in M if x["um"] != 1 and x["sku"] in car]
ki = [x for x in M if x["um"] == 1 and x["sku"] in car]

print(f"\n  productos por kilo (um != 1): {len(pesados)}")
ratios = [car[x["sku"]]["sellingPrice"] / (x["cat"] * 100) for x in pesados
          if car[x["sku"]].get("sellingPrice")]
if ratios:
    print(f"    selling/(catalogo*100): mediana {statistics.median(ratios):.4f} "
          f"min {min(ratios):.4f} max {max(ratios):.4f}")
    exactos = sum(1 for x in pesados
                  if abs(car[x["sku"]]["sellingPrice"] / 100 - x["cat"] * x["um"]) < 0.02)
    print(f"    selling == catalogo * um en {exactos}/{len(pesados)}")
    ok_um = sum(1 for x, r in zip(pesados, ratios) if abs(r - x["um"]) < 0.005)
    print(f"    selling == catalogo * um (por ratio) en {ok_um}/{len(pesados)}")

print(f"\n  productos por unidad (um == 1): {len(ki)}")
igual = sum(1 for x in ki
            if abs(car[x["sku"]]["sellingPrice"] / 100 - x["cat"]) < 0.02)
menor = sum(1 for x in ki
            if car[x["sku"]]["sellingPrice"] / 100 < x["cat"] - 0.02)
mayor = sum(1 for x in ki
            if car[x["sku"]]["sellingPrice"] / 100 > x["cat"] + 0.02)
print(f"    carrito == catalogo : {igual}")
print(f"    carrito MAS BARATO  : {menor}   <- el carrito sabe de ofertas")
print(f"    carrito MAS CARO    : {mayor}  <- ojo")

# stock
con_stock = [x for x in M if x["sku"] in car and (car[x["sku"]].get("quantity") or 0) > 0]
sin_stock = [x for x in M if x["sku"] not in car]
print(f"\n  STOCK: con stock {len(con_stock)} | sin stock / no entro {len(sin_stock)}")
qs = Counter(min(car[x["sku"]]["quantity"], 50) for x in con_stock)
print(f"    cantidad pedida fue 8; entraron con: "
      f"{sorted(Counter(car[x['sku']]['quantity'] for x in con_stock).items())[:10]}")

# muestra de como queda el precio final
print("\n" + "=" * 78)
print("MUESTRA: precio que se guardaria")
print("=" * 78)
print(f"  {'producto':<34} {'um':>5} {'fuente':>9} {'catalogo':>11} {'carrito':>11} "
      f"{'FINAL':>11} {'stock':>6}")
for x in (pesados[:8] + ki[:10]):
    it = car.get(x["sku"])
    if not it:
        continue
    sp = (it.get("sellingPrice") or 0) / 100
    f, v = gan[x["sku"]]
    print(f"  {str(x['nombre'])[:34]:<34} {x['um']:>5} {f:>9} {x['cat']:>11,.2f} "
          f"{sp:>11,.2f} {(v or 0):>11,.2f} {it.get('quantity'):>6}")
