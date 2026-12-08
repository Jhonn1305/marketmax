"""Por que la API da una caida distinta a la calculada a mano."""
import json
import sqlite3
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

url = ("http://127.0.0.1:3000/api/products?"
       + urllib.parse.urlencode({"vista": "caida", "dias": 1, "limit": 1}))
with urllib.request.urlopen(url, timeout=120) as r:
    f = json.load(r)["rows"][0]

ean = f["ean"]
print(f"{f['name']}  (EAN {ean})")
print(f"API dice caida = {round(f['caida']*100, 1)}%")
print()
print("=== historial completo de ese EAN ===")
for r in db.execute(
        "SELECT date, store_id, price, available FROM price_history "
        "WHERE ean=? ORDER BY date DESC, store_id", (ean,)):
    print("  ", r)

print()
print("=== precios actuales de ese EAN ===")
for r in db.execute(
        "SELECT store_id, price, available FROM store_prices WHERE ean=?", (ean,)):
    print("  ", r)

print()
print("=== calculo MANUAL: max de cada super SOLO el 06/12 vs precio de hoy ===")
for sid, maxp in db.execute("""
    SELECT store_id, MAX(price) FROM price_history
    WHERE ean=? AND date='2026-12-06' AND available=1 GROUP BY store_id""", (ean,)):
    hoy = db.execute(
        "SELECT price FROM store_prices WHERE ean=? AND store_id=? AND available=1",
        (ean, sid)).fetchone()
    if hoy and hoy[0] and maxp > hoy[0]:
        print(f"  {sid:<10} ayer={maxp:>9} hoy={hoy[0]:>9} -> {round((1-hoy[0]/maxp)*100,1)}%")
    else:
        print(f"  {sid:<10} ayer={maxp:>9} hoy={hoy[0] if hoy else None} -> sin caida")
