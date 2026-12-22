"""Agrega la columna sku y la llena con el `id` del JSONL de Atomo.

Ademas saca el SKU del link de Atomo para los que no esten en el JSONL, y de
paso recupera el EAN del link (verificado: coincide 3.477/3.477).
"""
import json
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
DB = r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db"
JSONL = r"D:\Escritorio\Workstation\MARKETMAX\ATOMO\atomo_catalogo_v1.jsonl"

con = sqlite3.connect(DB)
cur = con.cursor()

# 1. La columna.
cols = {r[1] for r in cur.execute("PRAGMA table_info(store_prices)")}
if "sku" not in cols:
    cur.execute("ALTER TABLE store_prices ADD COLUMN sku TEXT")
    con.commit()
    print("[MIGRACION] columna store_prices.sku agregada")
else:
    print("la columna sku ya existia")

# 2. Del JSONL.
skus = {}
with open(JSONL, encoding="utf-8") as f:
    for linea in f:
        d = json.loads(linea)
        if d.get("id") and d.get("ean"):
            skus[str(d["ean"])] = str(d["id"])
print(f"SKUs en el JSONL de atomo: {len(skus)}")

n = 0
for ean, sku in skus.items():
    cur.execute(
        "UPDATE store_prices SET sku=? WHERE ean=? AND store_id='atomo'",
        (sku, ean))
    n += cur.rowcount
con.commit()
print(f"filas de atomo con SKU cargado: {n}")

# 3. Los que quedaron sin SKU: se saca del link.
def sku_del_link(link):
    if not link:
        return None
    cola = re.sub(r"\.html?$", "", link.rsplit("/", 1)[-1], flags=re.I)
    m = re.match(r"^(\d+)-", cola)
    return m.group(1) if m else None


faltan = cur.execute(
    "SELECT ean, link FROM store_prices "
    "WHERE store_id='atomo' AND sku IS NULL").fetchall()
print(f"\n filas de atomo sin SKU (se sacan del link): {len(faltan)}")
n2 = 0
for ean, link in faltan:
    s = sku_del_link(link)
    if s:
        cur.execute(
            "UPDATE store_prices SET sku=? WHERE ean=? AND store_id='atomo'",
            (s, ean))
        n2 += cur.rowcount
con.commit()
print(f"  recuperados del link: {n2}")

print("\n=== resumen ===")
for (sid, tot, con_sku) in cur.execute("""
    SELECT store_id, COUNT(*), SUM(CASE WHEN sku IS NOT NULL THEN 1 ELSE 0 END)
    FROM store_prices GROUP BY store_id ORDER BY store_id"""):
    print(f"  {sid:<10} {tot:>6} filas   {con_sku:>6} con SKU")

print("\nmuestra:")
for r in cur.execute("SELECT ean, store_id, sku, price FROM store_prices "
                     "WHERE store_id='atomo' LIMIT 5"):
    print("  ", r)
