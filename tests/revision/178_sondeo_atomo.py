"""Atomo trae el nombre como slug con SKU y EAN adentro. Que se guarda."""
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

print("=== nombres de atomo (8) ===")
for (n,) in db.execute(
        "SELECT name FROM products WHERE ean IN "
        "(SELECT ean FROM store_prices WHERE store_id='atomo') LIMIT 8"):
    print("  ", repr(n[:90]))

print()
print("=== nombres CON '.Html' o '.html' ===")
tot = db.execute(
    "SELECT COUNT(*) FROM products WHERE name LIKE '%.Html%' "
    "OR name LIKE '%.html%' OR name LIKE '%.htm%'").fetchone()[0]
print("  total:", tot)

print()
print("=== links de atomo (5) ===")
for (l,) in db.execute(
        "SELECT link FROM store_prices WHERE store_id='atomo' LIMIT 5"):
    print("  ", l)

print()
print("=== que campos tiene store_prices ===")
for r in db.execute("PRAGMA table_info(store_prices)"):
    print("  ", r[1], r[2])
