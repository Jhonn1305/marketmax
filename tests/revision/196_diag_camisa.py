"""Trazar el precio de la Camisa URB: JSONL -> base -> API."""
import json
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")

EAN = "38597756"
NOMBRE = "Camisa Hombre A Manga Larga Mao Blue"

print("=== 1. JSONL de VEA ===")
ruta = r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl"
encontrados = []
with open(ruta, encoding="utf-8") as f:
    for l in f:
        d = json.loads(l)
        if d.get("ean") == EAN or NOMBRE.lower() in str(d.get("name", "")).lower():
            encontrados.append(d)

for d in encontrados[:3]:
    print(f"  ean       : {d.get('ean')}")
    print(f"  name      : {d.get('name')}")
    print(f"  price     : {d.get('price')}")
    print(f"  price_final: {d.get('price_final')}")
    print(f"  list_price: {d.get('list_price')}")
    print(f"  discount  : {d.get('discount')}")
    print(f"  available : {d.get('available')}")
    print(f"  link      : {str(d.get('link'))[:100]}")
    print()
if not encontrados:
    print("  NO esta en el JSONL de VEA")

print("=== 2. base de datos ===")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
for sid, p, up, dto, link in db.execute(
        "SELECT store_id, price, unit_price, discount, link FROM store_prices "
        "WHERE ean=?", (EAN,)):
    print(f"  {sid:<10} price={p}  unit_price={up}  discount={dto!r}")

print()
print("=== 3. productos ===")
r = db.execute("SELECT ean, name, brand FROM products WHERE ean=?", (EAN,)).fetchone()
print("  ", r)
