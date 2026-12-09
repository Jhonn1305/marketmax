# -*- coding: utf-8 -*-
r"""Revisa SKUs puntuales de verdulería de VEA: ¿están en la base? ¿los ve la API?"""
import json
import sqlite3
import sys
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
EANS = [
    ("23210317001", "Tomate Cherry Por Kg", "tomate-cherry-por-kg-4"),
    ("23210320001", "Zapallito Redondo Por Kg", "zapallito-redondo-por-kg-2"),
    ("23210315008", "Tomate Redondo", "tomate-redondo-mediano-por-kg"),
]


def en_la_base():
    c = sqlite3.connect(RAIZ + "/db/marketmax.db")
    cur = c.cursor()
    print("=" * 60)
    print("1) BUSQUEDA EN NUESTRA BASE")
    print("=" * 60)
    for ean, nombre, slug in EANS:
        filas = cur.execute(
            "SELECT p.ean, p.name, p.brand, sp.store_id, sp.price, sp.available "
            "FROM products p "
            "LEFT JOIN store_prices sp ON sp.ean = p.ean "
            "WHERE p.ean = ?", (ean,)).fetchall()
        print(f"\n{nombre}  (EAN {ean})")
        if filas:
            for f in filas:
                print(f"   ESTA ean={f[0]!r} name={f[1]!r} marca={f[2]!r} "
                      f"sucursal={f[3]} precio={f[4]} disponible={f[5]}")
        else:
            print("   NO ESTA por EAN")
        parecidos = cur.execute(
            "SELECT ean, name, brand FROM products WHERE lower(name) LIKE ? LIMIT 8",
            ("%" + nombre.split()[0].lower() + "%",)).fetchall()
        print(f"   por nombre '{nombre.split()[0]}':")
        for f in parecidos:
            print(f"      {f[0]} | {f[1]!r} | {f[2]!r}")
    c.close()


def api_vea():
    cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
    seg = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
    if not seg:
        print("!! no hay cookie de segmento en config.json")
        return
    print()
    print("=" * 60)
    print("2) LO QUE DEVUELVE LA API DE VEA")
    print("=" * 60)
    canal = cfg.get("vea_salesChannel", 34)
    base = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
            f"?fq=alternateIds_Ean:{{ean}}&sc={canal}")
    for ean, nombre, slug in EANS:
        req = urllib.request.Request(
            base.format(ean=ean),
            headers={"Cookie": "vtex_segment=" + seg, "User-Agent": "Mozilla/5.0"})
        try:
            crudo = urllib.request.urlopen(req, timeout=25).read()
            datos = json.loads(crudo)
        except Exception as e:
            print(f"\n{nombre}: ERROR {e}")
            continue
        print(f"\n{nombre} (EAN {ean}) -> {len(datos)} producto(s)")
        for p in datos:
            print(f"   productName={p.get('productName')!r}")
            print(f"   linkText={p.get('linkText')!r}")
            for it in p.get("items", []):
                for s in it.get("sellers", []):
                    o = s.get("commertialOffer", {})
                    print(f"      itemId={it.get('itemId')} mult={it.get('unitMultiplier')} "
                          f"IsAvailable={o.get('IsAvailable')} qty={o.get('AvailableQuantity')} "
                          f"Price={o.get('Price')} SellingPrice={o.get('SellingPrice')}")


if __name__ == "__main__":
    en_la_base()
    api_vea()
    sys.exit(0)
