"""Activar Carrefour y revisar que paso con la cuarentena.

La carga dio Baneados=37031 (antes 17343). Eso es el doble: al entrar Carrefour
como cuarto super, la regla "sin stock en ambos super" cambio de sentido.
Hay que entender que paso ANTES de dejarlo asi.
"""
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent.parent / "db" / "marketmax.db"
con = sqlite3.connect(DB)
cur = con.cursor()

print("=== stores ===")
for r in cur.execute("SELECT id, nombre, color, orden, activo FROM stores"):
    print(f"  {r}")

print("\n=== cuarentena por motivo ===")
for motivo, n in cur.execute(
        "SELECT quarantine_reason, COUNT(*) FROM products WHERE quarantine=1 "
        "GROUP BY quarantine_reason ORDER BY 2 DESC LIMIT 8"):
    print(f"  {n:>6}  {motivo}")

print("\n=== filas por super ===")
for r in cur.execute(
        "SELECT store_id, COUNT(*), SUM(available), "
        "SUM(CASE WHEN discount IS NOT NULL AND discount!='' THEN 1 ELSE 0 END) "
        "FROM store_prices GROUP BY store_id"):
    print(f"  {r[0]:10} filas={r[1]:<7} con_stock={r[2]:<7} con_descuento={r[3]}")

print("\n=== comparables (stock y precio en >=2 supers) ===")
n = cur.execute("""
    SELECT COUNT(*) FROM (
        SELECT ean FROM store_prices WHERE price IS NOT NULL AND available=1
        GROUP BY ean HAVING COUNT(*) >= 2)""").fetchone()[0]
print(f"  {n}")

print("\n=== combinaciones ===")
for comb, k in cur.execute("""
    SELECT grupos, COUNT(*) FROM (
        SELECT ean, GROUP_CONCAT(store_id) AS grupos FROM store_prices
        WHERE price IS NOT NULL AND available=1
        GROUP BY ean HAVING COUNT(*) >= 2)
    GROUP BY grupos ORDER BY 2 DESC LIMIT 12"""):
    print(f"  {comb:32} {k}")

con.close()
