"""Verifica que 'exclusivos' sea coherente entre un super y todos."""
import json
import sqlite3
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

print("=== cuantos productos estan en UN SOLO super (en la base) ===")
filas = db.execute("""
    SELECT sid, COUNT(*) FROM (
      SELECT MIN(store_id) AS sid
      FROM store_prices
      WHERE available = 1 AND price IS NOT NULL
      GROUP BY ean
      HAVING COUNT(DISTINCT store_id) = 1)
    GROUP BY sid ORDER BY 2 DESC""").fetchall()
total = 0
for sid, n in filas:
    print(f"  {sid:<10} {n:>6}")
    total += n
print(f"  {'TOTAL':<10} {total:>6}")


def pedir(supers):
    url = ("http://127.0.0.1:3000/api/products?"
           + urllib.parse.urlencode({"vista": "excl", "supers": supers,
                                     "limit": 1}))
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r).get("total")


print()
print("=== lo que devuelve la API ===")
tot = pedir("vea,coto,jumbo,carrefour,atomo")
print(f"  todos los supers: {tot}")
suma = 0
for sid in ["vea", "coto", "jumbo", "carrefour", "atomo"]:
    n = pedir(sid)
    suma += n
    print(f"  solo {sid:<10}: {n}")
print(f"  suma de los cinco: {suma}")
print(f"  (deberia dar ≈ {tot} si 'exclusivo' = 'en un solo super de todos')")
