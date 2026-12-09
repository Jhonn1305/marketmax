# -*- coding: utf-8 -*-
r"""¿El Kiwi a $158.333 de VEA es real o basura del scraping?"""
import json
import sqlite3

RAIZ = "D:/Escritorio/MARKETMAX"

print("=== 1) Kiwi en el JSONL de VEA ===")
for linea in open(RAIZ + "/VEA/vea_catalogo_v4.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    if "kiwi" in (d.get("name") or "").lower():
        print(f"   {d.get('name')!r}")
        print(f"      ean={d.get('ean')} id={d.get('id')} item_id={d.get('item_id')} "
              f"refid={d.get('refid')}")
        print(f"      price={d.get('price')} price_final={d.get('price_final')} "
              f"list_price={d.get('list_price')}")
        print(f"      available={d.get('available')} discount={d.get('discount')}")

print()
print("=== 2) Kiwi en la base ===")
con = sqlite3.connect(RAIZ + "/db/marketmax.db")
cur = con.cursor()
for ean, nombre, cats in cur.execute(
        "SELECT ean, name, cats FROM products WHERE lower(name) LIKE '%kiwi%'"):
    print(f"   ean={ean} {nombre!r}")
    p = cur.execute("SELECT store_id, price, available FROM store_prices WHERE ean=?",
                    (ean,)).fetchall()
    print(f"      precios: {p}")
    h = cur.execute("SELECT date, store_id, price FROM price_history WHERE ean=? "
                    "ORDER BY date DESC LIMIT 4", (ean,)).fetchall()
    print(f"      historial: {h}")
con.close()
