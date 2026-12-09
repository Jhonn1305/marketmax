# -*- coding: utf-8 -*-
r"""¿Hay verduleria con precio absurdo Y stock en la base? (eso si seria un bug)"""
import sqlite3

con = sqlite3.connect("D:/Escritorio/MARKETMAX/db/marketmax.db")
cur = con.cursor()

FILTRO = ("(p.cats LIKE '%Frutas y Verduras/Verduras/%' "
          "OR p.cats LIKE '%Frutas y Verduras/Frutas/%')")

print("=== verduleria con stock, ordenada por precio (mayores) ===")
filas = cur.execute(
    "SELECT p.name, sp.store_id, sp.price FROM store_prices sp "
    "JOIN products p ON p.ean=sp.ean "
    "WHERE sp.available=1 AND sp.price IS NOT NULL AND " + FILTRO +
    " ORDER BY sp.price DESC LIMIT 15").fetchall()
for n, s, p in filas:
    print(f"   ${p:>10,.0f}  {s:9} {n[:46]}")

print()
print("=== ¿cuantos superan $50.000 con stock? ===")
n = cur.execute(
    "SELECT COUNT(*) FROM store_prices sp JOIN products p ON p.ean=sp.ean "
    "WHERE sp.available=1 AND sp.price > 50000 AND " + FILTRO).fetchone()[0]
print(f"   {n}")

print()
print("=== distribucion de precios de verduleria CON stock ===")
for lo, hi in [(0, 1000), (1000, 3000), (3000, 6000), (6000, 10000),
               (10000, 20000), (20000, 50000), (50000, 1000000)]:
    n = cur.execute(
        "SELECT COUNT(*) FROM store_prices sp JOIN products p ON p.ean=sp.ean "
        "WHERE sp.available=1 AND sp.price >= ? AND sp.price < ? AND " + FILTRO,
        (lo, hi)).fetchone()[0]
    print(f"   ${lo:>7,} - ${hi:<9,} : {n}")

print()
print("=== y los que estan en cuarentena ===")
n = cur.execute(
    "SELECT COUNT(*) FROM products p JOIN store_prices sp ON sp.ean=p.ean "
    "WHERE p.quarantine=1 AND " + FILTRO).fetchone()[0]
print(f"   verduleria en cuarentena: {n}")
con.close()
