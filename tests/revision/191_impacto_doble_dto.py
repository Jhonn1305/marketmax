"""Cuantos productos tienen discount Y price ya descontado (doble descuento)."""
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

print("=== filas con descuento por super ===")
for sid, tot, con in db.execute("""
    SELECT store_id, COUNT(*),
           SUM(CASE WHEN discount IS NOT NULL AND discount != '' THEN 1 ELSE 0 END)
    FROM store_prices WHERE price IS NOT NULL GROUP BY store_id ORDER BY store_id"""):
    print(f"  {sid:<10} {tot:>6} con precio   {con:>6} con discount "
          f"({con*100/tot if tot else 0:.1f}%)")

print()
print("=== el bug afecta a cuantos: precio que queda bajo el 30% del guardado ===")
for sid, in db.execute("SELECT id FROM stores WHERE activo=1 ORDER BY orden"):
    n = db.execute("""
        SELECT COUNT(*) FROM store_prices
        WHERE store_id=? AND price IS NOT NULL AND discount IS NOT NULL
          AND discount LIKE '%[0-9]%' AND CAST(REPLACE(discount,'-','') AS REAL) > 70
    """, (sid,)).fetchone()[0]
    print(f"  {sid:<10} {n:>5} con dto > 70% (ahi el doble descuento es grave)")

print()
print("=== muestra: price guardado vs price*(1-dto) ===")
for r in db.execute("""
    SELECT store_id, ean, price, discount FROM store_prices
    WHERE discount IS NOT NULL AND discount LIKE '%-%' AND price > 0
    LIMIT 8"""):
    sid, ean, p, dto = r
    import re
    m = re.search(r"(\d+(?:[.,]\d+)?)", dto)
    if not m: continue
    pct = float(m.group(1).replace(',', '.')) / 100
    print(f"  {sid:<10} price={p:>9}  dto={dto:<8} -> servidor usaria {p*(1-pct):>9.2f}")
