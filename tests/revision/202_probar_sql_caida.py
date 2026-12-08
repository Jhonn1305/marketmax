"""Probar la subconsulta de caida directo contra SQLite."""
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

CAIDA = """
COALESCE((
  SELECT MAX(1.0 - (sp2.price * 1.0 / ph2.maxp))
  FROM store_prices sp2
  JOIN (
    SELECT store_id AS sid, MAX(price) AS maxp
    FROM price_history
    WHERE ean = p.ean AND available = 1
      AND date >= date('2026-12-07', '-30 days')
      AND date <= '2026-12-07'
    GROUP BY store_id
  ) ph2 ON ph2.sid = sp2.store_id
  WHERE sp2.ean = p.ean AND sp2.available = 1
    AND sp2.price IS NOT NULL AND sp2.price > 0
    AND ph2.maxp > sp2.price
), 0)
"""

try:
    for n, c in db.execute(f"""
        SELECT p.name, {CAIDA} AS caida
        FROM products p
        WHERE EXISTS (SELECT 1 FROM store_prices sp
                      WHERE sp.ean = p.ean AND sp.available = 1
                        AND sp.price IS NOT NULL)
        ORDER BY caida DESC LIMIT 8"""):
        print(f"  {n[:44]:<46} {c*100:5.1f}%")
except Exception as e:
    print("ERROR:", e)
