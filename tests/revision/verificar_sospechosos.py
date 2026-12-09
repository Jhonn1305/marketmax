# -*- coding: utf-8 -*-
r"""Los 'precios imposibles' de mi tabla anterior: ¿llegan a la base o no?"""
import json
import sqlite3

RAIZ = "D:/Escritorio/MARKETMAX"
# Los que marque como sospechosos en la comparacion Jumbo/VEA
SOSPECHOSOS = {
    "2571201000000": "Kiwi Elegido X Kg",
    "2591848000003": "Melón Amarillo Por Kg",
    "2591209000000": "Berenjena Negra Por Kg",
    "2593447000002": "Tomate Raf Por Kg",
    "2544296000002": "Kiwi Patagonia 1 Kg",
}

# 1) lo que dice el JSONL de VEA
en_jsonl = {}
for linea in open(RAIZ + "/VEA/vea_catalogo_v4.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    ean = str(d.get("ean") or "")
    if ean in SOSPECHOSOS:
        en_jsonl[ean] = d

# 2) lo que hay en la base
con = sqlite3.connect(RAIZ + "/db/marketmax.db")
cur = con.cursor()

print(f"{'PRODUCTO':24} {'jsonl precio':>13} {'avail':>6} {'en base':>8} {'precio base':>12}")
print("-" * 72)
for ean, nombre in SOSPECHOSOS.items():
    d = en_jsonl.get(ean)
    pj = (d.get("price_final") or d.get("price")) if d else None
    av = d.get("available") if d else None
    fila = cur.execute("SELECT price, available, store_id FROM store_prices "
                       "WHERE ean=? AND price IS NOT NULL", (ean,)).fetchall()
    esta = cur.execute("SELECT 1 FROM products WHERE ean=?", (ean,)).fetchone()
    txt = ",".join(f"{s}=${p:,.0f}" for p, a, s in fila) if fila else "-"
    print(f"{nombre:24} {str(pj):>13} {str(av):>6} "
          f"{('SI' if esta else 'NO'):>8} {txt:>12}")
con.close()

print()
print("=== ¿Cuantos productos con precio > 100.000 tienen stock en VEA? ===")
con = sqlite3.connect(RAIZ + "/db/marketmax.db")
cur = con.cursor()
r = cur.execute(
    "SELECT COUNT(*) FROM store_prices WHERE store_id='vea' AND price > 100000 "
    "AND available=1").fetchone()
print(f"   {r[0]}")
r2 = cur.execute(
    "SELECT p.name, sp.price FROM store_prices sp JOIN products p ON p.ean=sp.ean "
    "WHERE sp.store_id='vea' AND sp.price > 100000 AND sp.available=1 "
    "ORDER BY sp.price DESC LIMIT 10").fetchall()
for n, p in r2:
    print(f"      ${p:>12,.0f}  {n[:50]}")
con.close()
