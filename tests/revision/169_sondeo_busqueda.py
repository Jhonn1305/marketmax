"""Sondeo del buscador actual: cuanto devuelve el LIKE literal vs lo que hay."""
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
c = db.cursor()

print("=== nombres con 'leche' (12) ===")
for (n,) in c.execute("SELECT name FROM products WHERE name LIKE '%leche%' LIMIT 12"):
    print("  ", n[:95])

print()
print("=== los 7 de 'leche entera' ===")
for (n,) in c.execute("SELECT name FROM products WHERE name LIKE '%leche entera%'"):
    print("  ", n[:95])

print()
print("=== nombres con 'shampoo' (8) ===")
for (n,) in c.execute("SELECT name FROM products WHERE name LIKE '%shampoo%' LIMIT 8"):
    print("  ", n[:95])

print()
print("=== marcas top 15 ===")
for (b, n) in c.execute(
        "SELECT brand, COUNT(*) n FROM products WHERE brand IS NOT NULL AND brand!='' "
        "GROUP BY brand ORDER BY n DESC LIMIT 15"):
    print(f"   {n:6}  {b[:50]}")

print()
print("=== categorias distintas (muestra 15) ===")
for (k,) in c.execute("SELECT DISTINCT cats FROM products WHERE cats IS NOT NULL LIMIT 15"):
    print("  ", k[:95])
