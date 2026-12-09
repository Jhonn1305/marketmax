# -*- coding: utf-8 -*-
r"""¿El Kiwi a $158.333 aparece en la app? ¿Y por que hay precios absurdos?"""
import json
import sqlite3
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"

print("=== 1) Buscar 'kiwi' en la app ===")
url = "http://127.0.0.1:3000/api/products?q=kiwi&limit=15"
with urllib.request.urlopen(url, timeout=30) as r:
    d = json.load(r)
print(f"   total={d.get('total')} rows={len(d.get('rows', []))}")
for fila in d.get("rows", [])[:10]:
    precios = fila.get("prices", {})
    partes = []
    for sid, p in precios.items():
        if p.get("price") is not None:
            partes.append(f"{sid}=${p['price']:,.0f}({'stock' if p.get('available') else 'sin'})")
    print(f"   {fila['name'][:42]:44} {' '.join(partes)}")

print()
print("=== 2) Kiwi de verduleria en la base (granel) ===")
con = sqlite3.connect(RAIZ + "/db/marketmax.db")
cur = con.cursor()
for ean in ["2571201000000", "2544296000002", "2595480000001", "2995734000007"]:
    r = cur.execute("SELECT ean, name, quarantine, quarantine_reason FROM products "
                    "WHERE ean=?", (ean,)).fetchone()
    if not r:
        print(f"   {ean}: NO ESTA en products")
        continue
    p = cur.execute("SELECT store_id, price, available FROM store_prices WHERE ean=?",
                    (ean,)).fetchall()
    print(f"   {ean} {r[1][:34]!r}")
    print(f"      cuarentena={r[2]} motivo={r[3]}")
    print(f"      precios={p}")
con.close()
