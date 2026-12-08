"""Cuanto se pierde hoy por exigir la frase literal, y cuanto se gana con un
buscador que no dependa de la letra exacta."""
import sqlite3
import sys
import time
import unicodedata

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
c = db.cursor()


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


filas = c.execute(
    "SELECT name, brand, cats FROM products WHERE name != 'Sin nombre'").fetchall()
print(f"productos con nombre: {len(filas)}")

# 1. Tildes: cuantos productos se pierden al escribir sin tildes.
sin_tilde = 0
for name, brand, _ in filas:
    if norm(name) != name.lower() or norm(brand or "") != (brand or "").lower():
        sin_tilde += 1
print(f"\n1. Con tildes/ñ en nombre o marca: {sin_tilde} "
      f"({sin_tilde*100/len(filas):.1f}%)")
q = "serenisima"
hoy = c.execute(
    "SELECT COUNT(*) FROM products WHERE (name LIKE ? OR brand LIKE ?) "
    "AND name != 'Sin nombre'", (f"%{q}%", f"%{q}%")).fetchone()[0]
bien = sum(1 for n, b, _ in filas if q in norm(n) or q in norm(b or ""))
print(f"   buscar '{q}':  hoy (LIKE) = {hoy}   |   sin tildes = {bien}")
print(f"   -> se pierden {bien-hoy} productos por el acento de 'Serenísima'")

# 2. Orden de palabras: cuantos hay con las mismas palabras en otro orden.
print("\n2. Orden de las palabras")
for frase in ["leche entera", "shampoo sedal", "yerba mate", "papel higienico"]:
    partes = frase.split()
    lit = c.execute(
        "SELECT COUNT(*) FROM products WHERE (name LIKE ? OR brand LIKE ?) "
        "AND name != 'Sin nombre'", (f"%{frase}%", f"%{frase}%")).fetchone()[0]
    todas = sum(1 for n, b, _ in filas
                if all(p in norm(n) or p in norm(b or "") for p in partes))
    print(f"   '{frase}': literal hoy = {lit}   |   todas las palabras = {todas}")

# 3. Cuanto tarda un escaneo completo en Python (si fuera viable).
t = time.time()
n = 0
for name, brand, cats in filas:
    if "leche" in norm(name):
        n += 1
print(f"\n3. Escaneo completo en Python: {time.time()-t:.3f} s ({n} coincidencias)")
