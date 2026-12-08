"""Control de calidad de los nombres recuperados: que no sea basura."""
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

print("=== totales ===")
tot = db.execute("SELECT COUNT(*) FROM products").fetchone()[0]
sin = db.execute(
    "SELECT COUNT(*) FROM products WHERE name='Sin nombre'").fetchone()[0]
print(f"  productos           : {tot}")
print(f"  sin nombre          : {sin}")

print()
print("=== posibles nombres basura ===")
# 1. Solo digitos o solo numeros/unidades
r = db.execute(
    "SELECT COUNT(*) FROM products WHERE name GLOB '[0-9 .]*'").fetchone()[0]
print(f"  empiezan con numero : {r}")
# 2. Muy cortos (menos de 4 caracteres utiles)
r = db.execute(
    "SELECT COUNT(*) FROM products WHERE LENGTH(TRIM(name)) < 4").fetchone()[0]
print(f"  <4 caracteres       : {r}")
# 3. Con el ID de Carrefour todavia pegado (7+ digitos + letra al final)
r = db.execute(
    "SELECT COUNT(*) FROM products WHERE name GLOB '* [0-9][0-9][0-9][0-9][0-9][0-9][0-9]'"
).fetchone()[0]
print(f"  con numero largo al final: {r}")
# 4. Codigos de COTO tipo R-00247555
r = db.execute(
    "SELECT COUNT(*) FROM products WHERE name LIKE 'r-%' OR name LIKE 'R-%'").fetchone()[0]
print(f"  codigos de COTO     : {r}")

print()
print("=== nombres sospechosos (muestra) ===")
for (n,) in db.execute(
        "SELECT name FROM products WHERE LENGTH(TRIM(name)) < 6 LIMIT 12"):
    print("   ", repr(n))

print()
print("=== como quedaron los 4 ejemplos del usuario ===")
for ean in ["7500435204026", "7798181510113", "7795735601013", "7795735601006"]:
    r = db.execute("SELECT name, brand FROM products WHERE ean=?", (ean,)).fetchone()
    print(f"   {ean}: {r if r else 'NO ESTA'}")
