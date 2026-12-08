"""De donde sale la variacion -25 del Vaso: que hay en el historial."""
import sqlite3
import sys
from datetime import date

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
EAN = "7891155669333"

print("=== historial del Vaso (con descuento guardado) ===")
for r in db.execute(
        "SELECT date, store_id, price FROM price_history WHERE ean=? "
        "ORDER BY date DESC", (EAN,)):
    print("  ", r)

print()
print("=== historial de un producto SIN promo, para comparar ===")
r = db.execute("""
    SELECT ph.ean, COUNT(*) FROM price_history ph
    JOIN store_prices sp ON sp.ean = ph.ean AND sp.store_id = ph.store_id
    WHERE sp.discount IS NULL
    GROUP BY ph.ean HAVING COUNT(*) > 3 LIMIT 1""").fetchone()
if r:
    for x in db.execute(
            "SELECT date, store_id, price FROM price_history WHERE ean=? "
            "ORDER BY date DESC LIMIT 8", (r[0],)):
        print("  ", x)

print()
print("=== cuantos productos tienen saltos de precio por promo en el historial ===")
# Productos cuyo historial tiene un dia con el precio de lista y otro con el
# descontado: la 'variacion' los leeria como un cambio real de precio.
n = db.execute("""
    SELECT COUNT(DISTINCT ph.ean) FROM price_history ph
    JOIN store_prices sp ON sp.ean = ph.ean AND sp.store_id = ph.store_id
    WHERE sp.discount IS NOT NULL AND sp.discount != ''
      AND ph.date >= date('now', '-30 days')
""").fetchone()[0]
print(f"  productos con promo activa y dias en el historial: {n}")
