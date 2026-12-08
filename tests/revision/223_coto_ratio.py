"""COTO: el 2x1 baja el precio unitario o solo aplica al comprar 2?

Compara el precio de COTO con el de otros supers para el mismo producto.
Si COTO mostrara el precio del 2x1 (promedio), seria ~50% mas barato que los
otros. Si muestra la gondola, estaria en linea.
"""
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

print("=== COTO con 2x1: cuanto se aparta del precio de los otros supers ===")
filas = db.execute("""
    SELECT ean, price FROM store_prices
    WHERE store_id='coto' AND discount='2x1' AND price IS NOT NULL
""").fetchall()

ratios = []
for ean, p_coto in filas:
    otros = [p for (p,) in db.execute(
        "SELECT price FROM store_prices WHERE ean=? AND store_id!='coto' "
        "AND price IS NOT NULL AND available=1", (ean,)) if p]
    if not otros:
        continue
    ratio = p_coto / (sum(otros) / len(otros))
    ratios.append((ratio, ean, p_coto))

ratios.sort()
print(f"  productos comparables: {len(ratios)}")
if ratios:
    medio = ratios[len(ratios) // 2][0]
    print(f"  ratio MEDIANO de COTO vs el promedio de los otros: {medio:.3f}")
    print()
    print("  Interpretacion:")
    print("    ~1.00 = COTO muestra el precio de GONDOLA (el 2x1 se aplica al comprar 2)")
    print("    ~0.50 = COTO muestra el PROMEDIO del 2x1 (bug: precio ya rebajado)")
    print()
    print("  los 5 mas baratos vs los otros supers:")
    for r, ean, p in ratios[:5]:
        print(f"    ratio={r:.3f}  COTO=${p}")
    print("  los 5 mas caros:")
    for r, ean, p in ratios[-5:]:
        print(f"    ratio={r:.3f}  COTO=${p}")
