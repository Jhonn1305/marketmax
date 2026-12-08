"""Para el producto del ejemplo: que quedo guardado en store_prices."""
import json
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
EAN = "7798184583022"

print("=== lo que dice el JSONL de VEA ===")
with open(r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl", encoding="utf-8") as f:
    for l in f:
        d = json.loads(l)
        if d.get("ean") == EAN:
            print("  name       :", d.get("name"))
            print("  price      :", d.get("price"))
            print("  price_final:", d.get("price_final"))
            print("  list_price :", d.get("list_price"))
            print("  discount   :", d.get("discount"))
            break
    else:
        print("  no esta en el JSONL de VEA")

print()
print("=== lo que quedo en la base ===")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
for sid, p, up, dto in db.execute(
        "SELECT store_id, price, unit_price, discount FROM store_prices "
        "WHERE ean=?", (EAN,)):
    print(f"  {sid:<10} price={p}  unit_price={up}  discount={dto!r}")

print()
print("=== como lo calcula el servidor ===")
print("  precioEnSuper: price * (1 - fraccion(discount))")
