"""El Vaso Valencia: caida de 0% mostrada como -25%, y de donde sale el 25%."""
import json
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
EAN = "7891155669333"

print("=== JSONL de Jumbo ===")
try:
    with open(r"D:\Escritorio\MARKETMAX\JUMBO\jumbo_catalogo_v1.jsonl",
              encoding="utf-8") as f:
        for l in f:
            d = json.loads(l)
            if d.get("ean") == EAN:
                for k in ("ean", "name", "price", "price_final", "discount",
                          "list_price", "promo_name", "promotions", "available"):
                    if k in d:
                        print(f"  {k}: {d[k]}")
                break
except FileNotFoundError:
    print("  no existe el jsonl")

print()
print("=== base ===")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
for r in db.execute(
        "SELECT store_id, price, discount, available FROM store_prices WHERE ean=?",
        (EAN,)):
    print("  ", r)

print()
print("=== historial de precios ===")
for r in db.execute(
        "SELECT date, store_id, price, available FROM price_history "
        "WHERE ean=? ORDER BY date DESC LIMIT 12", (EAN,)):
    print("  ", r)
