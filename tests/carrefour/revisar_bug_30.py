"""El bug del -30%: se esta aplicando un descuento que NO existe.

La API dice Price=2500 ListPrice=2500 (sin oferta).
El JSONL guardo price=1750 list=2500 dto=-30%.

1750 = 2500 x 0.7. O sea: en algun momento se tomo el ListPrice como precio
real y se le aplico un 30% de descuento que no venia de ningun lado.

Donde esta? En `slim()` de Carrefour.py:
    precio, lista, disp, co = _oferta(item)
    if precio is None or (av, -pr) > (disp, -precio):
        precio, lista, disp, co = pr, lp, av, offer
Cuando hay VARIOS items, se elige el de MEJOR (av, -precio). Si un item viejo
tiene (True, -1750) gana sobre (True, -2500): se queda con el precio mas CARO
como "mejor" por el -precio... no, al reves: -1750 > -2500, asi que gana 1750.

Ese 1750 puede venir de una variante o de otro seller con promo. Hay que
revisar:
  1. cuantos items tiene cada producto
  2. si el JSONL de hoy sigue teniendo el 1750 (recien se regenero)
  3. si el calculo de descuento es correcto en general
"""
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
JSONL = BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl"

print("=== el hermetico en el JSONL ACTUAL ===")
for linea in JSONL.open(encoding="utf-8"):
    if "7896359015160" in linea:
        o = json.loads(linea)
        print(f"  price={o['price']} list={o.get('list_price')} dto={o.get('discount')}")
        print(f"  {o['name']}")
        break
else:
    print("  no esta")

print("\n=== la base (store_prices) ===")
con = sqlite3.connect(BASE / "db" / "marketmax.db")
for r in con.execute("SELECT store_id, price, available FROM store_prices WHERE ean=?",
                     ("7896359015160",)):
    print(f"  {r[0]:10} price={r[1]} stock={r[2]}")

print("\n=== cuantos productos de Carrefour tienen descuento en el JSONL ===")
total = con_dto = 0
dto_counter = Counter()
ejemplos = []
for linea in JSONL.open(encoding="utf-8"):
    o = json.loads(linea)
    total += 1
    if o.get("discount"):
        con_dto += 1
        dto_counter[o["discount"]] += 1
        if len(ejemplos) < 12:
            ejemplos.append((o["name"], o["price"], o.get("list_price"), o["discount"]))
print(f"  {total} productos, {con_dto} con descuento "
      f"({100 * con_dto / max(total, 1):.1f}%)")
print(f"  descuentos mas comunes: {dict(dto_counter.most_common(10))}")
print("\n  ejemplos:")
for n, p, l, d in ejemplos:
    print(f"    ${p:<10} lista ${l:<10} {d:>5}  {str(n)[:46]}")
con.close()
