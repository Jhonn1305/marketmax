# -*- coding: utf-8 -*-
r"""¿Quedan productos con EAN de banda interna en la base? (esperado: ninguno)"""
import sqlite3
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/db")
from load import es_granel  # noqa: E402

con = sqlite3.connect("D:/Escritorio/MARKETMAX/db/marketmax.db")
cur = con.cursor()

filas = cur.execute("SELECT ean, name FROM products").fetchall()
gran = [(e, n) for e, n in filas if es_granel(e)]
print(f"Productos totales             : {len(filas)}")
print(f"Con EAN de banda interna (2xx): {len(gran)}")

print()
print("¿Cualquier EAN que empiece con 2?")
pref = {}
for e, n in filas:
    if e and e[0] == "2":
        pref[e[:3]] = pref.get(e[:3], 0) + 1
print(f"   {pref if pref else 'ninguno'}")

print()
print("=== ¿y la verduleria que SI entro? (son las 226) ===")
n = cur.execute(
    "SELECT COUNT(*) FROM products WHERE name LIKE '%Por Kg' "
    "OR name LIKE '%X Kg' OR name LIKE '%Xkg'").fetchone()[0]
print(f"   productos con 'Kg' en el nombre: {n}")
for (e, nom) in cur.execute(
        "SELECT ean, name FROM products WHERE name LIKE '%Por Kg' LIMIT 6"):
    print(f"      {e} | {nom}")

con.close()
