# -*- coding: utf-8 -*-
r"""Migracion: pasar los productos a granel de VEA al RefId como clave.

Por defecto solo PREVISUALIZA. Con --aplicar escribe.

Que hace, por cada producto "granel" (EAN de la banda 200-299) que hoy tenga
precio guardado:
  1. busca su RefId en la API de VEA (por EAN)
  2. si nadie mas usa ese RefId como clave, reescribe ean -> RefId en products,
     store_prices y price_history
  3. si el RefId ya existe en products, NO toca nada y lo informa

Guardar el EAN viejo en la fila no se puede (la columna es la clave), pero no
hace falta: el RefId es estable y el EAN actual esta en el JSONL.
"""
import json
import sqlite3
import sys
import time
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
DB = RAIZ + "/db/marketmax.db"
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

sys.path.insert(0, RAIZ + "/db")
from load import es_granel  # noqa: E402


def cargar_config():
    cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
    return (cfg.get("vea_segment_cookie") or cfg.get("vtex_segment"),
            str(cfg.get("vea_salesChannel", 34)))


SEG, CANAL = cargar_config()


def buscar_refid(ean):
    url = (CS + "?fq=" + urllib.parse.quote("alternateIds_Ean:" + ean, safe="") +
           "&sc=" + CANAL + "&_from=0&_to=0")
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    for intento in range(3):
        try:
            d = json.loads(urllib.request.urlopen(req, timeout=25).read())
            if not d:
                return None, None
            p = d[0]
            for it in p.get("items", []):
                for r in it.get("referenceId") or []:
                    if r.get("Key") == "RefId" and r.get("Value"):
                        return r["Value"], p.get("productName")
            return None, p.get("productName")
        except Exception:
            if intento == 2:
                return None, None
            time.sleep(2)
    return None, None


def main():
    aplicar = "--aplicar" in sys.argv
    con = sqlite3.connect(DB)
    cur = con.cursor()

    # Productos de VEA con EAN de banda interna
    filas = cur.execute(
        "SELECT ean, name FROM products WHERE length(ean)=13 "
        "AND substr(ean,1,1)='2'"
    ).fetchall()
    candidatos = [(e, n) for e, n in filas if es_granel(e)]
    print(f"Productos con EAN de banda interna: {len(candidatos)}")

    plan = []
    sin_refid = []
    colision = []
    for i, (ean, nombre) in enumerate(candidatos, 1):
        refid, _ = buscar_refid(ean)
        if i % 50 == 0:
            print(f"   consultados {i}/{len(candidatos)}...")
        if not refid:
            sin_refid.append((ean, nombre))
            continue
        ya = cur.execute("SELECT name FROM products WHERE ean=?", (refid,)).fetchone()
        if ya:
            colision.append((ean, refid, nombre, ya[0]))
        else:
            plan.append((ean, refid, nombre))

    print()
    print("=" * 70)
    print(f"A recodificar (RefId libre) : {len(plan)}")
    print(f"Sin RefId en la API         : {len(sin_refid)}")
    print(f"RefId ya ocupado (NO tocar) : {len(colision)}")
    print("=" * 70)
    for ean, refid, nombre in plan[:10]:
        print(f"   {ean} -> {refid}   {nombre[:44]}")
    if len(plan) > 10:
        print(f"   ... y {len(plan) - 10} mas")
    if colision:
        print()
        print("Colisiones (se dejan como estan):")
        for ean, refid, n1, n2 in colision[:5]:
            print(f"   {ean} -> {refid}  | {n1[:30]} vs {n2[:30]}")

    if not aplicar:
        print()
        print("PREVISUALIZACION: no se escribio nada. Usar --aplicar.")
        return

    print()
    print("APLICANDO...")
    movs = 0
    for ean, refid, nombre in plan:
        # Si el destino ya tiene algo (carrera), se saltea.
        if cur.execute("SELECT 1 FROM products WHERE ean=?", (refid,)).fetchone():
            continue
        cur.execute("INSERT INTO products (ean, name, brand, cats, updated_at, "
                    "quarantine, quarantine_reason) "
                    "SELECT ?, name, brand, cats, updated_at, quarantine, "
                    "quarantine_reason FROM products WHERE ean=?", (refid, ean))
        cur.execute("UPDATE store_prices SET ean=? WHERE ean=?", (refid, ean))
        cur.execute("UPDATE price_history SET ean=? WHERE ean=?", (refid, ean))
        cur.execute("DELETE FROM products WHERE ean=?", (ean,))
        movs += 1
    con.commit()
    print(f"Listo: {movs} productos recodificados a su RefId.")

    # Comprobacion: la verduleria con clave estable
    n = cur.execute(
        "SELECT COUNT(*) FROM store_prices sp JOIN products p ON p.ean=sp.ean "
        "WHERE sp.store_id='vea' AND sp.price IS NOT NULL "
        "AND substr(p.ean,1,3) NOT BETWEEN '200' AND '299'").fetchone()[0]
    print(f"Precios de VEA con clave estable: {n}")
    con.close()


if __name__ == "__main__":
    main()
