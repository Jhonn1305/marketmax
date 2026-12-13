"""Borra el precio 999999 de la leche del 11/12 (error del scraper).

POR QUÉ: VEA tiene "Leche Uat 0 Lactosa 1 L" (7793913013009) a $2.000. La fila
del 2026-12-11 dice $999.999, que es el valor que el scraper usa cuando el
producto aparece sin precio real. Esa fila sola es la que corría la fecha de los
datos de todo el paquete a un día que no correspondía.

Se borra SOLO esa fila: de 262 filas con 999999 en la historia, ésta es la única
cuyo producto hoy vale poco. Las otras 226 son electrodomésticos que de verdad
valen más de $100.000.

Uso:
    python utils/limpiar_centinela.py           (muestra qué haría)
    python utils/limpiar_centinela.py --si      (lo borra)
"""
import argparse
import sqlite3
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "db" / "marketmax.db"

# Un precio de 999999 en un producto que hoy vale menos que esto es basura.
TOPE_PLAUSIBLE = 100_000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--si", action="store_true", help="borrar de verdad")
    a = ap.parse_args()

    if not DB.exists():
        sys.exit(f"no existe {DB}")

    con = sqlite3.connect(str(DB))
    con.row_factory = sqlite3.Row

    sospechosas = list(con.execute("""
        SELECT ph.rowid AS rid, ph.ean, ph.date, ph.store_id, ph.price,
               (SELECT MIN(s2.price) FROM store_prices s2
                WHERE s2.ean = ph.ean AND s2.available = 1
                  AND s2.price > 0) AS hoy,
               (SELECT p.name FROM products p WHERE p.ean = ph.ean) AS nombre
        FROM price_history ph
        WHERE ph.price = 999999.0
    """))
    sospechosas = [f for f in sospechosas
                   if f["hoy"] is not None and f["hoy"] < TOPE_PLAUSIBLE]

    print(f"filas con 999999 en un producto que hoy vale menos de "
          f"${TOPE_PLAUSIBLE:,}: {len(sospechosas)}")
    for f in sospechosas:
        print(f"   {f['date']}  {f['store_id']:9s}  ${f['price']:,.0f} "
              f"-> hoy ${f['hoy']:,.0f}   {(f['nombre'] or '')[:45]}")

    if not sospechosas:
        print("nada que limpiar")
        return 0
    if not a.si:
        print("\n(dry-run: pasá --si para borrar de verdad)")
        return 0

    for f in sospechosas:
        # Del historial Y del precio actual: si quedó como precio vivo también
        # hay que sacarlo, o la página lo muestra como el más barato.
        con.execute("DELETE FROM price_history WHERE rowid = ?", (f["rid"],))
        n = con.execute(
            "DELETE FROM store_prices WHERE ean = ? AND store_id = ? "
            "AND price = 999999.0", (f["ean"], f["store_id"])).rowcount
        print(f"   borrada la fila del historial"
              + (f" y {n} precio actual" if n else ""))
    con.commit()
    con.close()
    print("\nlisto")
    return 0


if __name__ == "__main__":
    sys.exit(main())
