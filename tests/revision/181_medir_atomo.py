"""Cuanto se recuperaria parseando el link de Atomo: nombre, SKU y EAN."""
import re
import sqlite3
import sys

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


filas = db.execute(
    "SELECT ean, link FROM store_prices WHERE store_id='atomo'").fetchall()
print(f"links de atomo: {len(filas)}")

con_nombre = 0
ean_igual = 0
ean_distinto = 0
sin_sku = 0
nombre_vacio = 0
ejemplos_distinto = []

for ean_fila, link in filas:
    r = parse(link)
    if not r:
        continue
    nombre, sku, ean_link = r
    if nombre:
        con_nombre += 1
    else:
        nombre_vacio += 1
    if not sku:
        sin_sku += 1
    if ean_link == ean_fila:
        ean_igual += 1
    elif ean_link:
        ean_distinto += 1
        if len(ejemplos_distinto) < 5:
            ejemplos_distinto.append((ean_fila, ean_link, nombre[:40]))

print(f"  con nombre utilizable : {con_nombre} ({con_nombre*100/len(filas):.1f}%)")
print(f"  nombre vacio          : {nombre_vacio}")
print(f"  sin SKU en el link    : {sin_sku}")
print(f"  EAN del link == fila  : {ean_igual} ({ean_igual*100/len(filas):.1f}%)")
print(f"  EAN del link distinto : {ean_distinto}")
for a, b, n in ejemplos_distinto:
    print(f"     fila={a}  link={b}  {n}")

print()
print("=== cuantos 'Sin nombre' de atomo se recuperarian ===")
sin = db.execute("""
  SELECT COUNT(*) FROM store_prices sp JOIN products p ON p.ean=sp.ean
  WHERE sp.store_id='atomo' AND p.name='Sin nombre'""").fetchone()[0]
print(f"  'Sin nombre' de atomo: {sin}")

print()
print("=== muestras sin nombre con el nombre parseado ===")
n = 0
for ean_fila, link in db.execute("""
    SELECT sp.ean, sp.link FROM store_prices sp JOIN products p ON p.ean=sp.ean
    WHERE sp.store_id='atomo' AND p.name='Sin nombre' LIMIT 400"""):
    r = parse(link)
    if r and r[0]:
        print(f"   {r[0][:62]:<64} sku={r[1]}")
        n += 1
        if n >= 10:
            break
