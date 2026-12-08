"""El 2x1 de COTO: el precio guardado es el de gondola o ya el promedio?"""
import json
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

print("=== productos COTO con 2x1 / 3x2 ===")
filas = db.execute("""
    SELECT ean, price, discount FROM store_prices
    WHERE store_id='coto' AND discount IN ('2x1','3x2') LIMIT 8
""").fetchall()
for ean, price, dto in filas:
    nombre = db.execute("SELECT name FROM products WHERE ean=?", (ean,)).fetchone()
    print(f"  {str(nombre[0] if nombre else '?')[:44]:<46} precio={price:>9} dto={dto}")

print()
print("=== comparar con el precio en OTRO super (aproxima la gondola) ===")
for ean, price, dto in filas[:5]:
    nombre = db.execute("SELECT name FROM products WHERE ean=?", (ean,)).fetchone()[0]
    otros = db.execute(
        "SELECT store_id, price FROM store_prices WHERE ean=? AND store_id!='coto' "
        "AND price IS NOT NULL AND available=1", (ean,)).fetchall()
    print(f"\n  {nombre[:50]}")
    print(f"    COTO: ${price}  ({dto})")
    for sid, p in otros:
        pct = (price / p - 1) * 100
        print(f"    {sid:<10} ${p:>9}   COTO es {pct:+.1f}% vs {sid}")
    if dto == '2x1':
        print(f"    si el precio de COTO fuera el de gondola, el 2x1 deberia")
        print(f"    estar a ${price} (paga 1 de 2), que es el precio mostrado.")
        print(f"    -> hay que mirar la ficha para confirmar.")
