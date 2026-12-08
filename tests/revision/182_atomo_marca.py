"""De donde sale la marca de los productos sin nombre de Atomo."""
import re
import sqlite3
import sys
import unicodedata

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")


def parse(link):
    if not link:
        return None
    cola = re.sub(r"\.html?$", "", link.rsplit("/", 1)[-1], flags=re.I)
    m = re.match(r"^(\d+)-(.+)$", cola)
    sku, resto = (m.group(1), m.group(2)) if m else (None, cola)
    ean = None
    m2 = re.search(r"[-]+(\d{12,14})$", resto)
    if m2:
        ean, resto = m2.group(1), resto[:m2.start()]
    nombre = re.sub(r"\s+", " ", re.sub(r"-+", " ", resto)).strip()
    return nombre, sku, ean


print("=== los 'Sin nombre' de atomo, que marca tienen en la tabla products ===")
n_con = n_sin = 0
for ean, marca in db.execute("""
    SELECT p.ean, p.brand FROM products p
    JOIN store_prices sp ON sp.ean = p.ean
    WHERE sp.store_id='atomo' AND p.name='Sin nombre'"""):
    if marca and marca.strip():
        n_con += 1
    else:
        n_sin += 1
print(f"  con marca: {n_con}   sin marca: {n_sin}")

print()
print("=== ejemplo completo de una fila sin nombre ===")
r = db.execute("""
  SELECT p.ean, p.name, p.brand, p.cats, sp.link, sp.price
  FROM products p JOIN store_prices sp ON sp.ean=p.ean
  WHERE sp.store_id='atomo' AND p.name='Sin nombre' LIMIT 1""").fetchone()
print("  ean  :", r[0])
print("  name :", r[1])
print("  brand:", r[2])
print("  cats :", r[3])
print("  link :", r[4])
print("  precio:", r[5])
print("  nombre parseado del link:", parse(r[4])[0])

print()
print("=== cuantos 'Sin nombre' de atomo tienen el MISMO ean en otro super ===")
otro = db.execute("""
  SELECT COUNT(DISTINCT sp.ean) FROM store_prices sp
  WHERE sp.store_id='atomo'
    AND EXISTS (SELECT 1 FROM store_prices s2
                WHERE s2.ean=sp.ean AND s2.store_id!='atomo')
    AND EXISTS (SELECT 1 FROM products p WHERE p.ean=sp.ean AND p.name='Sin nombre')
""").fetchone()[0]
print("  compartidos con otro super:", otro)
