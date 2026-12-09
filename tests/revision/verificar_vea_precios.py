"""Verifica que los precios de VEA bajados con el config regenerado sean los correctos.

DOS ERRORES DE ESTA PRUEBA, corregidos:
  1. Comparaba `price` (el precio de LISTA del catalogo) contra la base, que
     guarda el precio FINAL. Daba 21,9% de "diferencias" que no eran tales.
  2. Ignoraba `price_final`, que es el campo que trae VEA_promotions.py con el
     descuento ya aplicado.

El campo correcto es `price_final` si existe; si no, `price`.

Ejemplo real (Ojota URB): price=19.999, discount="-85%", price_final=2.990.
La base tiene 2.990: es el mismo numero.
"""
import json
import sqlite3
from pathlib import Path

BASE = Path(r"D:\Escritorio\MARKETMAX")


def precio_final(d):
    """El precio que le llega al cliente. VEA_promotions deja price_final."""
    pf = d.get("price_final")
    if pf:
        return pf
    return d.get("price")


def main():
    cat = {}
    con_promo = 0
    with (BASE / "VEA" / "vea_catalogo_v4.jsonl").open(encoding="utf-8") as f:
        for linea in f:
            if not linea.strip():
                continue
            d = json.loads(linea)
            p = precio_final(d)
            if d.get("available") and p:
                cat[d["ean"]] = {"price": p, "name": d.get("name"),
                                 "discount": d.get("discount"),
                                 "price_lista": d.get("price")}
                if d.get("price_final"):
                    con_promo += 1
    print(f"catalogo: {len(cat):,} con precio final")
    print(f"          {con_promo:,} con precio_final (promocion aplicada)")

    con = sqlite3.connect(f"file:{BASE / 'db' / 'marketmax.db'}?mode=ro", uri=True)
    db = {}
    for ean, precio in con.execute(
            "SELECT ean, price FROM store_prices "
            "WHERE store_id = 'vea' AND available = 1 AND price > 0"):
        db[ean] = precio
    con.close()
    print(f"base:     {len(db):,}")

    comunes = set(cat) & set(db)
    if not comunes:
        print("\nno hay EANs en comun.")
        return 1

    iguales = 0
    grandes = []
    for ean in comunes:
        a, b = cat[ean]["price"], db[ean]
        if abs(a - b) < 1:
            iguales += 1
        else:
            ratio = max(a, b) / min(a, b) if min(a, b) > 0 else 999
            if ratio > 1.2:
                grandes.append((ean, a, b, ratio, cat[ean]["name"],
                                cat[ean]["discount"]))

    total = len(comunes)
    pct = iguales / total * 100
    print()
    print(f"EANs en comun: {total:,}")
    print(f"  precios IGUALES:  {iguales:,} ({pct:.1f}%)")
    print(f"  distintos:        {total - iguales:,} ({100 - pct:.1f}%)")
    print()
    if grandes:
        print(f"diferencias de mas del 20% ({len(grandes)}):")
        for ean, a, b, ratio, nombre, dto in sorted(grandes, key=lambda x: -x[3])[:10]:
            print(f"  {str(nombre)[:36]:36} cat ${a:>9,.0f}  base ${b:>9,.0f}  x{ratio:.2f}  dto={dto}")
    else:
        print("no hay diferencias de mas del 20%.")

    print()
    ok = pct >= 98
    print("RESULTADO:", f"OK - {pct:.1f}% de precios identicos a la base"
          if ok else f"REVISAR - solo {pct:.1f}% coinciden")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

