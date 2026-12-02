"""Probar el UPDATE a mano para ver cuantas filas afecta."""
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent.parent / "db" / "marketmax.db"
con = sqlite3.connect(DB)
cur = con.cursor()

antes = cur.execute(
    "SELECT COUNT(*) FROM store_prices WHERE available = 0 AND price IS NOT NULL").fetchone()[0]
print("antes:", antes)

cur.execute(
    "UPDATE store_prices SET price = NULL, unit_price = NULL, discount = NULL "
    "WHERE store_id = ? AND available = 0 AND price IS NOT NULL", ("vea",))
print("rowcount vea:", cur.rowcount)
cur.execute(
    "UPDATE store_prices SET price = NULL, unit_price = NULL, discount = NULL "
    "WHERE store_id = ? AND available = 0 AND price IS NOT NULL", ("coto",))
print("rowcount coto:", cur.rowcount)
con.commit()

despues = cur.execute(
    "SELECT COUNT(*) FROM store_prices WHERE available = 0 AND price IS NOT NULL").fetchone()[0]
print("despues:", despues)

print("\nfilas sin stock, por super:")
for r in cur.execute(
        "SELECT store_id, available, COUNT(*), SUM(price IS NOT NULL) "
        "FROM store_prices GROUP BY store_id, available"):
    print(f"  {r[0]:6} avail={r[1]} filas={r[2]:<7} con_precio={r[3]}")

con.close()
