"""Nivel 0: cuanto mejora normalizar tildes + exigir todas las palabras en
cualquier orden, con las consultas reales del usuario."""
import sqlite3
import sys
import unicodedata

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
c = db.cursor()


def norm(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


filas = c.execute(
    "SELECT name, brand FROM products WHERE name != 'Sin nombre'").fetchall()

CONSULTAS = [
    "queso crema",
    "queso untable",
    "puro de tomate",
    "pure de tomate",
    "leche entera",
    "shampoo sedal",
    "papel higienico",
    "serenisima",
    "lavandina",
    "fideos",
]

print(f"{'consulta':<20} {'hoy':>6} {'nivel0':>7}   efecto")
print("-" * 62)
for q in CONSULTAS:
    lit = c.execute(
        "SELECT COUNT(*) FROM products WHERE (name LIKE ? OR brand LIKE ?) "
        "AND name != 'Sin nombre'", (f"%{q}%", f"%{q}%")).fetchone()[0]
    partes = [norm(w) for w in q.split() if w.strip()]
    con = sum(1 for n, b in filas
              if all(p in norm(n) or p in norm(b) for p in partes))
    d = con - lit
    ef = f"+{d}" if d > 0 else ("=" if d == 0 else str(d))
    print(f"{q:<20} {lit:>6} {con:>7}   {ef}")

print()
print("=== que devuelve 'queso crema' hoy vs nivel 0 ===")
print("-- HOY (literal) --")
for (n,) in c.execute(
        "SELECT name FROM products WHERE name LIKE '%queso crema%' "
        "AND name != 'Sin nombre' LIMIT 10"):
    print("  ", n[:88])
partes = ["queso", "crema"]
hits = [(n, b) for n, b in filas
        if all(p in norm(n) or p in norm(b) for p in partes)]
print(f"-- NIVEL 0 ({len(hits)}) --")
for n, b in hits[:14]:
    print("  ", n[:88], "|", (b or "")[:20])
