"""Por que el aceite sigue con el precio viejo de Jumbo ($5362.5)?

El JSONL nuevo NO lo tiene (esta sin stock). Pero la base muestra precio
$5362.5 con updated_at 19:18 (la corrida anterior), mientras VEA y COTO tienen
20:21. O sea: Jumbo no lo volvio a escribir.

Se revisa:
  1. esta el EAN en el JSONL de Jumbo?
  2. que hace load.py con las filas que ya no vienen (marca available=0?)
  3. cuantas filas de jumbo quedaron con updated_at viejo
"""
import json
import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
DB = BASE / "db" / "marketmax.db"
EAN = "7790070265104"

print("--- 1. esta el aceite en el JSONL de Jumbo? ---")
en_jl = False
with open(BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl", encoding="utf-8") as f:
    for l in f:
        o = json.loads(l)
        if o.get("ean") == EAN:
            en_jl = True
            print(f"  SI: {o['name']} ${o['price']} available={o['available']}")
print(f"  en el JSONL: {en_jl}")

con = sqlite3.connect(DB)
cur = con.cursor()

print("\n--- 3. filas de jumbo con updated_at viejo ---")
for upd, n in cur.execute(
        "SELECT updated_at, COUNT(*) FROM store_prices WHERE store_id='jumbo' "
        "GROUP BY updated_at ORDER BY 1 DESC LIMIT 5"):
    print(f"  {upd} -> {n}")

print("\n--- por super, updated_at maximo ---")
for sid, mx, n in cur.execute(
        "SELECT store_id, MAX(updated_at), COUNT(*) FROM store_prices GROUP BY store_id"):
    print(f"  {sid:6} max={mx} filas={n}")

print("\n--- filas de jumbo con stock=1 (deberian ser ~11014 del scrape nuevo) ---")
print(cur.execute("SELECT COUNT(*) FROM store_prices WHERE store_id='jumbo' AND available=1").fetchone())

print("\n--- filas de jumbo que NO estan en el JSONL nuevo ---")
eans_jl = set()
with open(BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl", encoding="utf-8") as f:
    for l in f:
        eans_jl.add(json.loads(l)["ean"])
viejas = [r[0] for r in cur.execute(
    "SELECT ean FROM store_prices WHERE store_id='jumbo' AND available=1")]
no_en_jl = [e for e in viejas if e not in eans_jl]
print(f"  con available=1 y fuera del JSONL: {len(no_en_jl)} de {len(viejas)}")

con.close()
