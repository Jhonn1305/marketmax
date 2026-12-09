# -*- coding: utf-8 -*-
r"""Comparacion HONESTA: solo productos con stock en ambos supers."""
import sqlite3

con = sqlite3.connect("D:/Escritorio/MARKETMAX/db/marketmax.db")
cur = con.cursor()

FILTRO = ("(p.cats LIKE '%Frutas y Verduras/Verduras/%' "
          "OR p.cats LIKE '%Frutas y Verduras/Frutas/%')")

print("=== verduleria CON STOCK en VEA y en Jumbo a la vez ===")
filas = cur.execute(
    "SELECT p.name, p.ean FROM products p "
    "JOIN store_prices v ON v.ean=p.ean AND v.store_id='vea' "
    "JOIN store_prices j ON j.ean=p.ean AND j.store_id='jumbo' "
    "WHERE v.available=1 AND j.available=1 "
    "AND v.price IS NOT NULL AND j.price IS NOT NULL AND " + FILTRO +
    " ORDER BY p.name").fetchall()

print(f"Comunes con stock en ambos: {len(filas)}")
print()
print(f"{'PRODUCTO':40} {'VEA':>9} {'JUMBO':>9} {'conviene':>10}")
print("-" * 74)
for nombre, ean in filas:
    pv = cur.execute("SELECT price FROM store_prices WHERE ean=? AND store_id='vea'",
                     (ean,)).fetchone()[0]
    pj = cur.execute("SELECT price FROM store_prices WHERE ean=? AND store_id='jumbo'",
                     (ean,)).fetchone()[0]
    if abs(pv - pj) < 1:
        cual = "igual"
    elif pv < pj:
        cual = f"VEA −{100 * (pj - pv) / pj:.0f}%"
    else:
        cual = f"JUMBO −{100 * (pv - pj) / pv:.0f}%"
    print(f"{nombre[:38]:40} {pv:>9,.0f} {pj:>9,.0f} {cual:>10}")

print()
print("=== ¿cuantos tienen 0 precio o precio raro? ===")
raros = cur.execute(
    "SELECT p.name, v.price, j.price FROM products p "
    "JOIN store_prices v ON v.ean=p.ean AND v.store_id='vea' "
    "JOIN store_prices j ON j.ean=p.ean AND j.store_id='jumbo' "
    "WHERE v.available=1 AND j.available=1 AND " + FILTRO).fetchall()
sospechosos = [r for r in raros if r[1] and (r[1] > 20 * (r[2] or 1) or r[1] * 20 < (r[2] or 1))]
print(f"   productos donde un precio es >20x el otro: {len(sospechosos)}")
for n, a, b in sospechosos:
    print(f"      {n[:40]:42} vea={a:,.0f} jumbo={b:,.0f}")
con.close()
