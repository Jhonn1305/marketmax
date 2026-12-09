# -*- coding: utf-8 -*-
r"""¿Por que faltan 4 de los 11? ¿Estan en el JSONL? ¿Como llegan?"""
import json
import sqlite3

RAIZ = "D:/Escritorio/MARKETMAX"
# (nombre, SKU/refid, ean real)
FALTAN = [
    ("Tomate Redondo", "23210315008", "2549517000007"),
    ("Pimiento Verde", "23210349001", "2598132000008"),
    ("Pimiento Rojo", "23210346001", "2591219000007"),
    ("Pepino Mini X Kg", "23210466001", "2566736000007"),
]

print("=== ¿estan en el JSONL recien bajado? ===")
por_refid = {}
por_ean = {}
for linea in open(RAIZ + "/VEA/vea_catalogo_v4.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    if d.get("refid"):
        por_refid[str(d["refid"])] = d
    if d.get("ean"):
        por_ean[str(d["ean"])] = d

for nombre, refid, ean in FALTAN:
    en_jsonl = refid in por_refid
    print(f"\n{nombre}")
    print(f"   refid {refid} en JSONL: {'SI' if en_jsonl else 'NO'}")
    if en_jsonl:
        d = por_refid[refid]
        print(f"      ean={d.get('ean')} avail={d.get('available')} "
              f"price_final={d.get('price_final')} price={d.get('price')} "
              f"list_price={d.get('list_price')}")
    else:
        de = por_ean.get(ean)
        print(f"   ean {ean} en JSONL: {'SI (con otro refid: ' + str(de.get('refid')) + ')' if de else 'NO'}")

print()
print("=== ¿que dice la base? ===")
con = sqlite3.connect(RAIZ + "/db/marketmax.db")
cur = con.cursor()
for nombre, refid, ean in FALTAN:
    for clave in (refid, ean):
        r = cur.execute("SELECT ean, name FROM products WHERE ean=?", (clave,)).fetchone()
        p = cur.execute("SELECT price, available FROM store_prices "
                        "WHERE ean=? AND store_id='vea'", (clave,)).fetchone()
        print(f"   {nombre:20} clave {clave:16} products={'SI' if r else 'NO':3} "
              f"precio={p if p else '-'}")
con.close()
