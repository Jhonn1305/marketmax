"""VEA y Jumbo con '2da': el precio guardado es unitario o ya el promedio?"""
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

for sid in ["vea", "jumbo", "coto"]:
    print(f"=== {sid.upper()} con promos condicionales ===")
    filas = db.execute("""
        SELECT ean, price, discount FROM store_prices
        WHERE store_id=? AND price IS NOT NULL AND available=1
          AND (discount LIKE '%x%' OR discount LIKE '%2da%')
    """, (sid,)).fetchall()
    if not filas:
        print("  (ninguna)")
        print()
        continue

    ratios = []
    for ean, p, _dto in filas:
        otros = [x for (x,) in db.execute(
            "SELECT price FROM store_prices WHERE ean=? AND store_id!=? "
            "AND price IS NOT NULL AND available=1", (ean, sid)) if x]
        if otros:
            ratios.append(p / (sum(otros) / len(otros)))
    ratios.sort()
    if ratios:
        med = ratios[len(ratios) // 2]
        print(f"  {len(filas)} filas, {len(ratios)} comparables")
        print(f"  ratio MEDIANO vs otros supers: {med:.3f}")
        if med < 0.75:
            print("  -> SOSPECHOSO: parece el promedio ya aplicado")
        elif med < 0.95:
            print("  -> algo mas barato que el resto (normal si tiene promo)")
        else:
            print("  -> en linea con el resto: es el precio UNITARIO (correcto)")
    print()
