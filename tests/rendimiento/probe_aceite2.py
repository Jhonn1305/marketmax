"""El aceite: por que su fila de jumbo sobrevivio con available=0 y precio viejo.

load.py marca available=0 para los EAN que el super no trajo, PERO solo recorre
`rows_to_upsert` (los productos que aparecen en VEA o COTO). Un producto que
SOLO existe en Jumbo y hoy no vino, nunca entra a esa lista, asi que nunca se
actualiza.

Se comprueba: cuantas filas tienen available=0 y updated_at viejo, y de que
super son.
"""
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent.parent / "db" / "marketmax.db"
con = sqlite3.connect(DB)
cur = con.cursor()

AHORA = cur.execute("SELECT MAX(updated_at) FROM store_prices").fetchone()[0]
print("updated_at mas reciente:", AHORA)

print("\n--- filas por super y estado ---")
for sid in ("vea", "coto", "jumbo"):
    for avail in (0, 1):
        viejas = cur.execute(
            "SELECT COUNT(*) FROM store_prices WHERE store_id=? AND available=? AND updated_at < ?",
            (sid, avail, AHORA)).fetchone()[0]
        tot = cur.execute(
            "SELECT COUNT(*) FROM store_prices WHERE store_id=? AND available=?",
            (sid, avail)).fetchone()[0]
        print(f"  {sid:6} available={avail}: {tot:<7} (con updated_at viejo: {viejas})")

print("\n--- el aceite ---")
for r in cur.execute(
        "SELECT store_id, price, available, updated_at, discount FROM store_prices WHERE ean=?",
        ("7790070265104",)):
    print(f"  {r[0]:6} ${r[1]:<9} stock={r[2]} {r[3]} dto={r[4]}")

print("\n--- cuantas filas de jumbo con available=0 tienen updated_at viejo ---")
n = cur.execute(
    "SELECT COUNT(*) FROM store_prices WHERE store_id='jumbo' AND available=0 AND updated_at < ?",
    (AHORA,)).fetchone()[0]
print(f"  {n}")

print("\n--- de esas, cuantas NO estan en el JSONL actual de jumbo? ---")
import json
eans_jl = set()
with open(Path(__file__).resolve().parent.parent.parent / "JUMBO" / "jumbo_catalogo_v1.jsonl",
          encoding="utf-8") as f:
    for l in f:
        eans_jl.add(json.loads(l)["ean"])
viejas = [r[0] for r in cur.execute(
    "SELECT ean FROM store_prices WHERE store_id='jumbo' AND available=0 AND updated_at < ?",
    (AHORA,))]
fuera = [e for e in viejas if e not in eans_jl]
print(f"  con updated_at viejo: {len(viejas)}, de esos fuera del JSONL: {len(fuera)}")

con.close()
