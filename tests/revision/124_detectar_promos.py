"""Sonda 45: ¿se puede detectar cuando el carrito adelanta una promo condicional?

En la sonda 123 dos productos de 20 salieron mal:
    Pepsi     carrito 1.500,08  web 1.500,00   (redondeo del 3x2)
    Milka     carrito 1.194,19  web 1.492,67   (el carrito aplico el 3x2 solo)

Hipotesis: el carrito METIO la promo condicional (3x2, 2do al 70%) en
`sellingPrice` aunque se pidieron pocas unidades, y la ficha muestra el precio
de gondola.

Para detectarlo hay que encontrar una diferencia ESTRUCTURAL entre:
    (a) descuento real de gondola  -> el precio es el que paga cualquiera
    (b) promo condicional adelantada -> solo vale comprando N

Lo que trae cada linea de carrito:
    price          lista
    sellingPrice   lo que cobra
    priceTags      los descuentos aplicados, con nombre e identificador
    priceDefinition / sellingPrices
    quantity

Idea a medir: los productos con promo condicional tienen el `identifier` del
promo en el nombre del priceTag, y el catálogo trae ese mismo nombre en
`Teasers`. Se busca una marca que separe (a) de (b) sin mirar la ficha.

Esta sonda:
  1) junta los 2.550 SKUs con su linea de carrito completa
  2) separa en tres grupos: carrito == catalogo / carrito < catalogo / > catalogo
  3) para cada grupo mira QUE trae de distinto (priceTags, teasers, ratio)
  4) abre 12 fichas de los que el carrito BAJA y las clasifica a mano con la
     marca encontrada
"""
import asyncio
import json
import random
import re
import urllib.error
import urllib.request
from collections import Counter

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
        return e.code, ""
    except Exception:  # noqa: BLE001
        return 0, ""


print("=" * 78)
print("1) JUNTAR CATALOGO + CARRITO")
print("=" * 78)
M, vistos = [], set()
d = 0
while d <= 2500:
    st, b = pedir(f"/api/catalog_system/pub/products/search?_from={d}&_to={d+49}&sc=1")
    if st not in (200, 206):
        break
    for p in json.loads(b):
        for it in (p.get("items") or []):
            sku = str(it.get("itemId") or "")
            if not sku or sku in vistos or not p.get("link"):
                continue
            s1 = next((s for s in (it.get("sellers") or [])
                       if str(s.get("sellerId")) == "1"), None)
            if not s1:
                continue
            co = s1.get("commertialOffer") or {}
            if (co.get("Price") or 0) <= 0:
                continue
            vistos.add(sku)
            M.append({
                "sku": sku, "nombre": p.get("productName"), "link": p["link"],
                "um": it.get("unitMultiplier") or 1,
                "cat": float(co["Price"]),
                "cat_list": co.get("ListPrice"),
                "teasers": [str(t.get("Name") or t.get("<Name>k__BackingField") or "")
                            for t in (co.get("Teasers") or [])],
            })
    d += 50

car = {}
for i in range(0, len(M), 300):
    lote = M[i:i + 300]
    st, b = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        continue
    o = json.loads(b).get("orderFormId")
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST",
                    json.dumps({"orderItems": [
                        {"id": x["sku"], "quantity": 8, "seller": "1"} for x in lote]}))
    if st2 != 200:
        continue
    for it in json.loads(b2).get("items") or []:
        car[str(it.get("id"))] = it
print(f"  catalogo {len(M)} | carrito {len(car)}")

reg = []
for x in M:
    it = car.get(x["sku"])
    if not it:
        continue
    precio = (it.get("price") or 0) / 100
    sell = (it.get("sellingPrice") or 0) / 100
    q = it.get("quantity") or 1
    tags = it.get("priceTags") or []
    reg.append({
        **x,
        "price": precio, "sell": sell, "qty": q,
        "tags": [(t.get("name") or "", t.get("value"), t.get("isPercentual"))
                 for t in tags],
        "n_tags": len(tags),
        "pd": it.get("priceDefinition") or {},
        "sell_x_qty": sell * q,
    })

print("\n" + "=" * 78)
print("2) LOS TRES GRUPOS Y SUS MARCAS")
print("=" * 78)
ok = [r for r in reg if abs(r["sell"] - r["cat"]) < 0.02]
baja = [r for r in reg if r["sell"] < r["cat"] - 0.02]
sube = [r for r in reg if r["sell"] > r["cat"] + 0.02]
for nombre, g in (("IGUALES", ok), ("CARRITO MAS BARATO", baja),
                  ("CARRITO MAS CARO", sube)):
    if not g:
        print(f"\n  {nombre}: 0")
        continue
    con_tag = sum(1 for r in g if r["n_tags"])
    con_teaser = sum(1 for r in g if any(r["teasers"]))
    print(f"\n  {nombre}: {len(g)}")
    print(f"    con priceTags   : {con_tag} ({con_tag/len(g)*100:.0f}%)")
    print(f"    con Teasers     : {con_teaser} ({con_teaser/len(g)*100:.0f}%)")
    if g:
        ratios = [r["cat"] / r["sell"] for r in g if r["sell"]]
        ratios.sort()
        print(f"    ratio cat/sell  : min {ratios[0]:.4f} mediana "
              f"{ratios[len(ratios)//2]:.4f} max {ratios[-1]:.4f}")

print("\n" + "=" * 78)
print("3) ¿QUE TIENE EL priceTag? (muestra de cada grupo)")
print("=" * 78)
for nombre, g in (("IGUALES", ok), ("MAS BARATO", baja), ("MAS CARO", sube)):
    print(f"\n  --- {nombre}")
    for r in g[:4]:
        print(f"    {r['nombre'][:34]:<34} cat {r['cat']:>9,.0f} "
              f"sell {r['sell']:>9,.2f} q {r['qty']}")
        print(f"        tags: {r['tags']}")
        if r["teasers"]:
            print(f"        teasers: {r['teasers'][:1]}")

print("\n" + "=" * 78)
print("4) ¿EL NOMBRE DEL priceTag APARECE EN LOS Teasers DEL CATALOGO?")
print("=" * 78)
hit = miss = 0
ej_hit, ej_miss = [], []
for r in reg:
    if not r["teasers"] or not r["tags"]:
        continue
    tg = " ".join(n for n, _, _ in r["tags"])
    tz = " ".join(r["teasers"])
    # comparar por el "slug" del teaser: PROMO-3x2 / PROMO-2do al 70%
    m = re.search(r"PROMO-([A-Za-z0-9 ]{3,20})", tz)
    if not m:
        continue
    clave = m.group(1).strip().lower()
    if clave.replace(" ", "") in tg.lower().replace("#", "") or clave in tg.lower():
        hit += 1
        if len(ej_hit) < 3:
            ej_hit.append((r["nombre"][:26], clave, tg[-30:]))
    else:
        miss += 1
        if len(ej_miss) < 3:
            ej_miss.append((r["nombre"][:26], clave, tg[-30:]))
print(f"  el nombre de la promo condicional aparece en el priceTag: "
      f"{hit} si / {miss} no")
for e in ej_hit:
    print(f"    SI  {e[0]:<26} promo={e[1]!r} tag=...{e[2]!r}")
for e in ej_miss:
    print(f"    NO  {e[0]:<26} promo={e[1]!r} tag=...{e[2]!r}")

print("\n" + "=" * 78)
print("5) EL REDONDEO: sell * qty ¿da un numero redondo?")
print("=" * 78)
def redondez(v):
    """Cuanto le sobra despues de redondear a 2 decimales."""
    return abs(v - round(v, 2))
for nombre, g in (("IGUALES", ok), ("MAS BARATO", baja)):
    cents = [round((r["sell"] * r["qty"]) % 1, 2) for r in g if r["qty"]]
    print(f"  {nombre}: cantidad de productos con centavos al multiplicar")
    print(f"     con centavos: {sum(1 for c in cents if c > 0.001)}/{len(cents)}")

# guardar los mas baratos para la sonda de fichas
with open("carrito_descuentos.json", "w", encoding="utf-8") as f:
    json.dump([{k: r[k] for k in ("sku", "nombre", "link", "cat", "sell",
                                  "price", "qty", "teasers")} for r in baja],
              f, ensure_ascii=False)
print(f"\nguardados {len(baja)} 'mas baratos' en carrito_descuentos.json")
