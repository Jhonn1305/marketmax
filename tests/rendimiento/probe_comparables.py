"""Comparables: 18011 antes, 13715 despues de limpiar precios muertos.

El conteo viejo decia: "productos con precio no nulo en >=2 supers". Eso
INCLUIA filas sin stock que conservaban el precio de ayer. Si se limpio el
precio de las filas muertas, el numero baja... pero baja a lo REAL.

Comprobacion: cuantos productos tienen precio en >=2 supers Y al menos uno
con stock. Ese es el numero que importa para comparar.
"""
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent.parent / "db" / "marketmax.db"
con = sqlite3.connect(DB)
cur = con.cursor()

print("--- definiciones de 'comparable' ---")
q1 = cur.execute("""
    SELECT COUNT(*) FROM (
        SELECT ean FROM store_prices WHERE price IS NOT NULL
        GROUP BY ean HAVING COUNT(*) >= 2)""").fetchone()[0]
print(f"  con precio en >=2 supers (metrica vieja): {q1}")

q2 = cur.execute("""
    SELECT COUNT(*) FROM (
        SELECT ean FROM store_prices WHERE price IS NOT NULL AND available = 1
        GROUP BY ean HAVING COUNT(*) >= 2)""").fetchone()[0]
print(f"  con precio Y STOCK en >=2 supers:         {q2}")

q3 = cur.execute("""
    SELECT COUNT(*) FROM (
        SELECT ean FROM store_prices WHERE price IS NOT NULL
        GROUP BY ean
        HAVING COUNT(*) >= 2 AND SUM(available) >= 1)""").fetchone()[0]
print(f"  con precio en >=2, stock en al menos 1:   {q3}")

print("\n--- cuantos productos por super, con stock y precio ---")
for sid in ("vea", "coto", "jumbo"):
    n = cur.execute(
        "SELECT COUNT(*) FROM store_prices WHERE store_id=? AND available=1 AND price IS NOT NULL",
        (sid,)).fetchone()[0]
    m = cur.execute(
        "SELECT COUNT(*) FROM store_prices WHERE store_id=? AND available=1",
        (sid,)).fetchone()[0]
    print(f"  {sid:6} con_stock={m:<7} con_stock_y_precio={n}")

print("\n--- filas sin stock que conservan precio (no deberia haber) ---")
n = cur.execute(
    "SELECT COUNT(*) FROM store_prices WHERE available=0 AND price IS NOT NULL").fetchone()[0]
print(f"  {n}")

print("\n--- combinaciones de supers para comparar ---")
for comb, n in cur.execute("""
    SELECT grupos, COUNT(*) FROM (
        SELECT ean, GROUP_CONCAT(store_id) AS grupos FROM store_prices
        WHERE price IS NOT NULL AND available = 1
        GROUP BY ean HAVING COUNT(*) >= 2)
    GROUP BY grupos ORDER BY 2 DESC"""):
    print(f"  {comb:20} {n}")

con.close()
