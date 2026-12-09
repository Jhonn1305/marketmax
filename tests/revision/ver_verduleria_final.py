# -*- coding: utf-8 -*-
r"""Verduleria VEA en la base, con precio y stock."""
import sqlite3

con = sqlite3.connect("D:/Escritorio/MARKETMAX/db/marketmax.db")
cur = con.cursor()

FILTRO = ("(p.cats LIKE '%Frutas y Verduras/Verduras/%' "
          "OR p.cats LIKE '%Frutas y Verduras/Frutas/%')")

n = cur.execute(
    "SELECT COUNT(*) FROM store_prices sp JOIN products p ON p.ean=sp.ean "
    "WHERE sp.store_id='vea' AND sp.price IS NOT NULL AND " + FILTRO).fetchone()[0]
print(f"Verduleria VEA con precio: {n}")

n2 = cur.execute(
    "SELECT COUNT(*) FROM store_prices sp JOIN products p ON p.ean=sp.ean "
    "WHERE sp.store_id='vea' AND sp.price IS NOT NULL AND sp.available=1 AND "
    + FILTRO).fetchone()[0]
print(f"Verduleria VEA con precio y stock: {n2}")

print()
print("=== ejemplo (con stock, ordenado por precio) ===")
filas = cur.execute(
    "SELECT p.name, sp.price FROM store_prices sp JOIN products p ON p.ean=sp.ean "
    "WHERE sp.store_id='vea' AND sp.available=1 AND sp.price IS NOT NULL AND "
    + FILTRO + " ORDER BY sp.price LIMIT 20").fetchall()
for nombre, precio in filas:
    print(f"   ${precio:>10,.0f}  {nombre[:46]}")

print()
print("=== ¿Los 11 del usuario? ===")
SKUS = ["23210314001", "23210317001", "23210320001", "23210315008",
        "23210349001", "23210306001", "23210304001", "23210346001",
        "23210416001", "23210317006", "23210466001"]
for ean in SKUS:
    r = cur.execute(
        "SELECT p.name, sp.price, sp.available FROM store_prices sp "
        "JOIN products p ON p.ean=sp.ean WHERE p.ean=? AND sp.store_id='vea'",
        (ean,)).fetchone()
    if r:
        print(f"   {'OK ' if r[2] else 'sin'} ${r[1]:>9,.0f}  {r[0][:40]}")
    else:
        print(f"   FALTA {ean}")
con.close()
