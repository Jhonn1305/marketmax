"""Estado final y verificacion de que la pagina tiene datos coherentes."""
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent.parent / "db" / "marketmax.db"
con = sqlite3.connect(DB)
cur = con.cursor()

print("=== por super ===")
for sid in ("vea", "coto", "jumbo"):
    filas, stock, dto = cur.execute(
        "SELECT COUNT(*), SUM(available), "
        "SUM(CASE WHEN discount IS NOT NULL AND discount != '' THEN 1 ELSE 0 END) "
        "FROM store_prices WHERE store_id = ?", (sid,)).fetchone()
    print(f"  {sid:6} filas={filas:<7} con_stock={stock:<7} con_descuento={dto}")

print("\n=== comparables (con stock y precio en >=2 supers) ===")
n = cur.execute("""
    SELECT COUNT(*) FROM (
        SELECT ean FROM store_prices WHERE price IS NOT NULL AND available = 1
        GROUP BY ean HAVING COUNT(*) >= 2)""").fetchone()[0]
print(f"  {n}")

print("\n=== combinaciones ===")
for comb, k in cur.execute("""
    SELECT grupos, COUNT(*) FROM (
        SELECT ean, GROUP_CONCAT(store_id) AS grupos FROM store_prices
        WHERE price IS NOT NULL AND available = 1
        GROUP BY ean HAVING COUNT(*) >= 2)
    GROUP BY grupos ORDER BY 2 DESC LIMIT 8"""):
    print(f"  {comb:20} {k}")

print("\n=== el aceite ===")
for r in cur.execute(
        "SELECT store_id, price, available, discount FROM store_prices WHERE ean=?",
        ("7790070265104",)):
    print(f"  {r[0]:6} precio={r[1]} stock={r[2]} dto={r[3]}")

print("\n=== productos activos ===")
print("  activos:", cur.execute("SELECT COUNT(*) FROM products WHERE quarantine=0").fetchone()[0])
print("  cuarentena:", cur.execute("SELECT COUNT(*) FROM products WHERE quarantine=1").fetchone()[0])

print("\n=== integridad: precios absurdos con stock ===")
for sid, k in cur.execute(
        "SELECT store_id, COUNT(*) FROM store_prices WHERE available=1 AND (price < 100 OR price > 50000000) "
        "GROUP BY store_id"):
    print(f"  {sid}: {k}")

print("\n=== historial de hoy ===")
print("  filas:", cur.execute("SELECT COUNT(*) FROM price_history WHERE date = date('now')").fetchone()[0])

con.close()
