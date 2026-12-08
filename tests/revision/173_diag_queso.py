"""Por que 'queso crema' da 47 en la API y 54 en la base."""
import json
import sqlite3
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

url = ("http://127.0.0.1:3000/api/products?"
       + urllib.parse.urlencode({"q": "queso crema", "limit": 200,
                                 "vista": "todas"}))
with urllib.request.urlopen(url, timeout=30) as r:
    d = json.load(r)
api = {f["ean"] for f in d["rows"]}
print("API:", len(api), " total:", d.get("total"))

filas = db.execute("SELECT ean, name FROM products WHERE name != 'Sin nombre'").fetchall()
norm = lambda s: " ".join(
    "".join(ch for ch in __import__("unicodedata").normalize("NFD", s.lower())
            if __import__("unicodedata").category(ch) != "Mn").split())
esperados = {e for e, n in filas if "queso" in norm(n) and "crema" in norm(n)}
print("en la base:", len(esperados))

faltan = esperados - api
print(f"\nfaltan {len(faltan)}:")
for e in list(faltan)[:20]:
    n = next(n for x, n in filas if x == e)
    st = db.execute(
        "SELECT store_id, available, price FROM store_prices WHERE ean = ?", (e,)).fetchall()
    con_stock = [s for s in st if s[1] == 1 and s[2] is not None]
    print(f"  {n[:60]:<62} precios={len(st)} con_stock={len(con_stock)}")
