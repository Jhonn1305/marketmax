"""Estado de la base despues de la carga: filas, stock y descuentos por super."""
import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
DB = BASE / "db" / "marketmax.db"

con = sqlite3.connect(DB)
cur = con.cursor()

print("--- por super (store_prices) ---")
for sid in ("vea", "coto", "jumbo"):
    filas, stock, dto = cur.execute(
        "SELECT COUNT(*), SUM(available), "
        "SUM(CASE WHEN discount IS NOT NULL AND discount != '' THEN 1 ELSE 0 END) "
        "FROM store_prices WHERE store_id = ?", (sid,)).fetchone()
    print(f"  {sid:6} filas={filas:<7} con_stock={stock:<7} con_descuento={dto}")

print("\n--- productos ---")
act = cur.execute(
    "SELECT COUNT(*) FROM products WHERE quarantine = 0").fetchone()[0]
cuar = cur.execute(
    "SELECT COUNT(*) FROM products WHERE quarantine = 1").fetchone()[0]
print(f"  activos={act}  en_cuarentena={cuar}")

print("\n--- el aceite (EAN 7790070265104) ---")
rows = cur.execute(
    "SELECT p.name, s.store_id, s.price, s.available, s.updated_at "
    "FROM products p LEFT JOIN store_prices s ON s.ean = p.ean WHERE p.ean = ?",
    ("7790070265104",)).fetchall()
if not rows:
    print("  no esta en la base")
for r in rows:
    print(f"  {str(r[0])[:42]:42} {str(r[1]):6} ${r[2]} stock={r[3]} ({r[4]})")

print("\n--- cuarentena por motivo ---")
for motivo, n in cur.execute(
        "SELECT quarantine_reason, COUNT(*) FROM products WHERE quarantine = 1 "
        "GROUP BY quarantine_reason ORDER BY 2 DESC LIMIT 8"):
    print(f"  {n:>6}  {motivo}")

print("\n--- precios con descuento por super (muestra) ---")
for r in cur.execute(
        "SELECT store_id, ean, price, discount FROM store_prices "
        "WHERE discount IS NOT NULL AND discount != '' AND store_id='jumbo' LIMIT 5"):
    print(f"  {r[0]:6} {r[1]:15} ${r[2]:<10} {r[3]}")

con.close()
