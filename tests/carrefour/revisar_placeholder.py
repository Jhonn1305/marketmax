"""El precio $9.999.999 se repite en productos muy distintos. ¿Placeholder?

Si el sitio pone un valor de relleno a productos sin precio real (o con variantes
sin configurar), no es un precio: es "sin precio". Meterlo en la comparacion
hace que Carrefour parezca carisimo y que la fila se pinte de su color.

Se cuenta cuantas veces aparece un mismo precio redondo en productos distintos.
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
DB = BASE / "db" / "marketmax.db"

por_ean = {}
with (BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8") as f:
    for linea in f:
        if linea.strip():
            o = json.loads(linea)
            por_ean[o["ean"]] = o

con = sqlite3.connect(DB)
filas = con.execute(
    "SELECT ean, price FROM store_prices WHERE store_id='carrefour' AND price IS NOT NULL"
).fetchall()
con.close()

print(f"=== {len(filas)} precios de Carrefour ===")

# Precios que se repiten exactamente muchas veces
c = Counter(round(p, 2) for _, p in filas)
print("\n--- precios exactos mas repetidos ---")
for precio, n in c.most_common(15):
    if n < 3:
        break
    nombres = [str(por_ean[e].get("name"))[:34] for e, p in filas
               if round(p, 2) == precio][:3]
    print(f"  ${precio:>12,.2f}  x{n:<4} {nombres}")

print("\n--- ¿cuantos tienen precio terminado en 999.999 o 999? ---")
sospechosos = [p for _, p in filas if p >= 1_000_000 and str(int(p)).endswith("999999")]
print(f"  terminan en 999.999: {len(sospechosos)}")

print("\n--- ¿el precio sospechoso tiene stock? ---")
con = sqlite3.connect(DB)
n_disp = con.execute(
    "SELECT COUNT(*) FROM store_prices WHERE store_id='carrefour' "
    "AND price >= 1000000 AND available=1").fetchone()[0]
n_tot = con.execute(
    "SELECT COUNT(*) FROM store_prices WHERE store_id='carrefour' "
    "AND price >= 1000000").fetchone()[0]
print(f"  sobre $1M: {n_tot} filas, {n_disp} con stock")
con.close()

# Comparar el mismo producto en otro super
print("\n--- de los caros, cuantos estan en otro super y a que precio ---")
con = sqlite3.connect(DB)
comparables = 0
for ean, precio in filas:
    if precio < 1_000_000:
        continue
    otros = con.execute("SELECT store_id, price FROM store_prices WHERE ean=? "
                        "AND store_id!='carrefour' AND price IS NOT NULL", (ean,)).fetchall()
    if otros:
        comparables += 1
        if comparables <= 5:
            print(f"  {str(por_ean.get(ean, {}).get('name'))[:34]:34} CF ${precio:,.0f} "
                  f"vs {[f'{s}=${p:,.0f}' for s, p in otros]}")
print(f"  con otro super disponible: {comparables} de {n_tot}")
con.close()
