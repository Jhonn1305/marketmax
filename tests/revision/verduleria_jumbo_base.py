# -*- coding: utf-8 -*-
r"""Los productos de verduleria que tenemos: ¿estan bien los precios?"""
import json
import sqlite3

con = sqlite3.connect("D:/Escritorio/MARKETMAX/db/marketmax.db")
cur = con.cursor()

FILTRO = "p.cats LIKE '%Frutas y Verduras%'"
print("=== verduleria de JUMBO en la base ===")
n = cur.execute(
    "SELECT COUNT(*) FROM store_prices sp JOIN products p ON p.ean=sp.ean "
    "WHERE sp.store_id='jumbo' AND sp.price IS NOT NULL AND " + FILTRO).fetchone()[0]
print(f"   con precio: {n}")
ns = cur.execute(
    "SELECT COUNT(*) FROM store_prices sp JOIN products p ON p.ean=sp.ean "
    "WHERE sp.store_id='jumbo' AND sp.price IS NOT NULL AND sp.available=1 AND "
    + FILTRO).fetchone()[0]
print(f"   con stock : {ns}")

print()
print("=== desglose por subcategoria (lo que deberia sumar ~252) ===")
filas = cur.execute(
    "SELECT p.name, p.cats, sp.price FROM store_prices sp "
    "JOIN products p ON p.ean=sp.ean WHERE sp.store_id='jumbo' "
    "AND sp.price IS NOT NULL AND " + FILTRO).fetchall()
from collections import Counter  # noqa: E402
c = Counter()
for nombre, cats, precio in filas:
    try:
        arr = json.loads(cats) if isinstance(cats, str) else cats
    except ValueError:
        arr = []
    subs = set()
    pila = [arr]
    while pila:
        v = pila.pop()
        if isinstance(v, str):
            partes = [x for x in v.split("/") if x]
            if len(partes) >= 2 and partes[0] == "Frutas y Verduras":
                subs.add(partes[1])
        elif isinstance(v, (list, tuple)):
            pila.extend(v)
    for s in subs:
        c[s] += 1
for s, k in c.most_common():
    print(f"   {k:5}  {s}")
print(f"   total filas: {len(filas)}")
con.close()
