"""Precios sospechosos en Carrefour: electro muy caro con nombre barato.

Ejemplo: "Prensa Ajo San Ignacio Línea Gizmo Acero Inox" a $17.080.709.
Un prensa-ajos no cuesta eso. Puede ser:
  a) un error REAL del sitio (lleno de precios absurdos en electro)
  b) un producto mal formado (precio de otro producto)

Esto importa porque si el precio esta mal, la comparacion con VEA/COTO dice
que Carrefour es carisimo y la fila se pinta con su color por error.

Se cuentan los casos donde el precio es >100x el promedio de su categoria, y se
mira si VEA/COTO tienen el mismo producto a un precio normal (lo que probaria
que el dato de Carrefour esta mal).
"""
import json
import sqlite3
import statistics
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
DB = BASE / "db" / "marketmax.db"

por_ean = {}
with (BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8") as f:
    for linea in f:
        if linea.strip():
            o = json.loads(linea)
            por_ean[o["ean"]] = o

con = sqlite3.connect(DB)

print("=== el prensa-ajos: qué dicen los otros supers? ===")
for ean in ("7791073883760",):
    o = por_ean.get(ean, {})
    print(f"  {ean}  {o.get('name')}")
    print(f"    Carrefour JSONL: price={o.get('price')} list={o.get('list_price')} "
          f"discount={o.get('discount')}")
    for r in con.execute("SELECT store_id, price, available FROM store_prices WHERE ean=?", (ean,)):
        print(f"    {r[0]:10} price={r[1]} stock={r[2]}")

print("\n=== productos de Carrefour con precio en el 0.1% mas alto ===")
filas = con.execute(
    "SELECT sp.ean, sp.price, sp.discount FROM store_prices sp "
    "WHERE sp.store_id='carrefour' AND sp.price IS NOT NULL "
    "ORDER BY sp.price DESC LIMIT 40").fetchall()
for ean, precio, dto in filas[:20]:
    o = por_ean.get(ean, {})
    nombre = str(o.get("name") or "")[:46]
    print(f"  ${precio:>14,.0f}  {nombre}")

print("\n=== ¿VEA o COTO venden esos productos mas barato? ===")
caros = [e for e, _, _ in filas]
for ean in caros:
    otros = con.execute(
        "SELECT store_id, price FROM store_prices WHERE ean=? AND store_id!='carrefour' "
        "AND price IS NOT NULL", (ean,)).fetchall()
    if not otros:
        continue
    cf = con.execute("SELECT price FROM store_prices WHERE ean=? AND store_id='carrefour'",
                     (ean,)).fetchone()[0]
    minimo = min(p for _, p in otros)
    if minimo > 0 and cf / minimo > 10:
        o = por_ean.get(ean, {})
        print(f"  {str(o.get('name'))[:38]:38} CF ${cf:>12,.0f} vs "
              f"{[f'{s}=${p:,.0f}' for s, p in otros]}  -> {cf / minimo:.0f}x")

print("\n=== resumen por categoria de Carrefour ===")
cat_precio = {}
for ean, o in por_ean.items():
    cats = o.get("cats") or [["?"]]
    c = cats[0][0].split("/")[1] if cats and cats[0] and cats[0][0].count("/") > 1 else "?"
    if o.get("price"):
        cat_precio.setdefault(c, []).append(o["price"])
for c, ps in sorted(cat_precio.items(), key=lambda x: -statistics.median(x[1]))[:8]:
    print(f"  {c[:32]:32} n={len(ps):<6} mediana=${statistics.median(ps):>12,.0f} "
          f"max=${max(ps):>14,.0f}")

con.close()
