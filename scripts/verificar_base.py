"""verificar_base.py — mira como quedo un producto en la base despues del ETL.

Fusiona los viejos tests/mantenimiento/verify_db.py y check_prices.py.

Uso:
    python scripts/verificar_base.py                     # resumen general
    python scripts/verificar_base.py 7798141970346       # un EAN puntual
    python scripts/verificar_base.py --buscar papel      # por nombre

Responde la pregunta del dia a dia: "este producto, quedo bien cargado?".
Solo LEE la base. No modifica nada.
"""
import sqlite3
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB = BASE_DIR / "db" / "marketmax.db"


def fmt(precio):
    """$1.234 (es-AR), o un guion si no hay precio."""
    if precio is None:
        return "-"
    return "$" + f"{int(round(precio)):,}".replace(",", ".")


def resumen(con):
    total = con.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    visibles = con.execute("SELECT COUNT(*) FROM products WHERE quarantine = 0").fetchone()[0]
    # "Comparables" es la metrica de load.py: tiene precio en AMBOS supers y no
    # esta en cuarentena. No exige stock: un producto puede estar agotado hoy y
    # seguir sirviendo para comparar precios.
    comparables = con.execute(
        "SELECT COUNT(*) FROM products WHERE vea_price IS NOT NULL "
        "AND coto_price IS NOT NULL AND quarantine = 0"
    ).fetchone()[0]
    ambos_stock = con.execute(
        "SELECT COUNT(*) FROM products "
        "WHERE quarantine = 0 AND vea_available = 1 AND coto_available = 1"
    ).fetchone()[0]
    cuarentena = total - visibles
    con_desc = con.execute(
        "SELECT COUNT(*) FROM products WHERE vea_discount IS NOT NULL"
    ).fetchone()[0]
    puntos = con.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]
    fechas = con.execute("SELECT COUNT(DISTINCT date) FROM price_history").fetchone()[0]
    ultima = con.execute("SELECT MAX(date) FROM price_history").fetchone()[0]

    print(f"productos totales : {total}")
    print(f"  visibles        : {visibles}")
    print(f"  en cuarentena   : {cuarentena}")
    print(f"  comparables     : {comparables}   (precio en VEA y COTO)")
    print(f"  con stock ambos : {ambos_stock}")
    print(f"  con descuento   : {con_desc}")
    print(f"historial         : {puntos} puntos en {fechas} fechas (ultima: {ultima})")

    motivos = con.execute(
        "SELECT quarantine_reason, COUNT(*) FROM products "
        "WHERE quarantine = 1 AND quarantine_reason IS NOT NULL "
        "GROUP BY quarantine_reason ORDER BY COUNT(*) DESC LIMIT 6"
    ).fetchall()
    if motivos:
        print("\ncuarentena por motivo:")
        for motivo, n in motivos:
            print(f"  {n:>6}  {motivo[:60]}")


CAMPOS = ("ean", "name", "vea_price", "vea_discount", "coto_price",
          "vea_available", "coto_available", "quarantine", "quarantine_reason")


def mostrar(filas):
    for r in filas:
        print()
        print(f"  {r[1][:70]}")
        print(f"    EAN        : {r[0]}")
        print(f"    VEA        : {fmt(r[2])}"
              + (f"  (descuento {r[3]})" if r[3] else "")
              + f"  disponible={r[5]}")
        print(f"    COTO       : {fmt(r[4])}  disponible={r[6]}")
        if r[7]:
            print(f"    CUARENTENA : {r[8]}")


def main():
    args = sys.argv[1:]
    if not DB.exists():
        print(f"[ERROR] No encuentro la base: {DB}")
        return 1

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        if not args:
            resumen(con)
            return 0

        if args[0] == "--buscar":
            if len(args) < 2:
                print("uso: verificar_base.py --buscar <texto>")
                return 1
            filas = con.execute(
                f"SELECT {', '.join(CAMPOS)} FROM products "
                "WHERE name LIKE ? OR ean LIKE ? ORDER BY name LIMIT 30",
                (f"%{args[1]}%", f"%{args[1]}%"),
            ).fetchall()
            if not filas:
                print(f"sin resultados para '{args[1]}'")
                return 0
            print(f"{len(filas)} resultado(s) para '{args[1]}':")
            mostrar(filas)
            return 0

        filas = con.execute(
            f"SELECT {', '.join(CAMPOS)} FROM products WHERE ean = ?", (args[0],)
        ).fetchall()
        if not filas:
            print(f"el EAN {args[0]} no esta en la base")
            return 1
        mostrar(filas)
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
