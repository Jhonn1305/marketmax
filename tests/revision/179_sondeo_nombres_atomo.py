"""Cuantos productos de cada super no tienen nombre, y si el link lo trae."""
import sqlite3
import sys
import unicodedata

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")


def norm(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


print("=== por super: productos y cuantos 'Sin nombre' ===")
for sid, in db.execute("SELECT id FROM stores WHERE activo=1 ORDER BY orden"):
    tot = db.execute(
        "SELECT COUNT(*) FROM store_prices WHERE store_id=?", (sid,)).fetchone()[0]
    sin = db.execute(
        "SELECT COUNT(*) FROM store_prices sp JOIN products p ON p.ean=sp.ean "
        "WHERE sp.store_id=? AND p.name='Sin nombre'", (sid,)).fetchone()[0]
    print(f"  {sid:<10} {tot:>6} productos   {sin:>6} sin nombre "
          f"({sin*100/tot if tot else 0:.1f}%)")

print()
print("=== totales ===")
print("  products 'Sin nombre':", db.execute(
    "SELECT COUNT(*) FROM products WHERE name='Sin nombre'").fetchone()[0])
print("  products con nombre  :", db.execute(
    "SELECT COUNT(*) FROM products WHERE name!='Sin nombre'").fetchone()[0])

print()
print("=== los links de atomo, cuantos NO terminan en slug-ean.html ===")
base = "https://atomoconviene.com/atomo-ecommerce/"
ok = raro = 0
ejemplos = []
for (l,) in db.execute("SELECT link FROM store_prices WHERE store_id='atomo'"):
    if not l:
        continue
    cola = l.rsplit("/", 1)[-1]
    if cola.endswith(".html") and "-" in cola:
        ok += 1
    else:
        raro += 1
        if len(ejemplos) < 6:
            ejemplos.append(l)
print(f"  con slug-ean.html: {ok}   otros: {raro}")
for e in ejemplos:
    print("   ", e[:110])

print()
print("=== productos cuyo UNICO super es atomo (no tienen nombre de otro) ===")
solo = db.execute("""
  SELECT COUNT(*) FROM (
    SELECT ean FROM store_prices WHERE available=1 AND price IS NOT NULL
    GROUP BY ean HAVING COUNT(DISTINCT store_id)=1
       AND MAX(store_id)='atomo')
""").fetchone()[0]
print("  ", solo, "<- de estos no hay forma de sacar el nombre hoy")
