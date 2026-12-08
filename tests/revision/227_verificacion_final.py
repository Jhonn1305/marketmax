"""Verificacion final: algun super tiene el precio de una promo condicional
ya aplicada? Se compara el MISMO producto entre supers.

Si un super aplicara el promedio de un 3x2, su precio seria ~33% mas bajo que
en los demas. Si muestra la gondola, esta en linea.
"""
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

print("=== productos con promo condicional: precio relativo al resto ===")
print(f"{'super':<10} {'con cond.':>10} {'ratio med.':>11} {'<0.75 (sospechoso)':>20}")
print("-" * 56)

for sid in ["vea", "jumbo", "coto", "carrefour", "atomo"]:
    filas = db.execute("""
        SELECT ean, price FROM store_prices
        WHERE store_id=? AND price IS NOT NULL AND available=1
          AND (discount LIKE '%x%' OR discount LIKE '%2da%' OR discount LIKE '%2do%')
    """, (sid,)).fetchall()
    ratios = []
    for ean, p in filas:
        otros = [x for (x,) in db.execute(
            "SELECT price FROM store_prices WHERE ean=? AND store_id!=? "
            "AND price IS NOT NULL AND available=1", (ean, sid)) if x]
        if otros:
            ratios.append(p / (sum(otros) / len(otros)))
    if not ratios:
        print(f"{sid:<10} {len(filas):>10} {'-':>11} {'sin comparables':>20}")
        continue
    ratios.sort()
    med = ratios[len(ratios) // 2]
    bajos = sum(1 for r in ratios if r < 0.75)
    print(f"{sid:<10} {len(filas):>10} {med:>11.3f} {bajos:>20}")

print()
print("=== los casos mas sospechosos de todos (ratio < 0.75) ===")
for sid in ["vea", "jumbo", "coto"]:
    filas = db.execute("""
        SELECT ean, price, discount FROM store_prices
        WHERE store_id=? AND price IS NOT NULL AND available=1
          AND (discount LIKE '%x%' OR discount LIKE '%2da%')
    """, (sid,)).fetchall()
    for ean, p, dto in filas:
        otros = [x for (x,) in db.execute(
            "SELECT price FROM store_prices WHERE ean=? AND store_id!=? "
            "AND price IS NOT NULL AND available=1", (ean, sid)) if x]
        if not otros:
            continue
        r = p / (sum(otros) / len(otros))
        if r < 0.75:
            nombre = db.execute("SELECT name FROM products WHERE ean=?",
                                (ean,)).fetchone()[0]
            print(f"  {sid:<10} {dto:<10} ratio={r:.3f}  ${p:>9}  {nombre[:40]}")
