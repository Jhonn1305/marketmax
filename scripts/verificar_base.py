"""verificar_base.py — mira como quedo un producto en la base despues del ETL.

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


def supers(con):
    """Supermercados activos, en orden: [(id, nombre)]."""
    return con.execute(
        "SELECT id, nombre FROM stores WHERE activo = 1 ORDER BY orden"
    ).fetchall()


def resumen(con):
    total = con.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    visibles = con.execute("SELECT COUNT(*) FROM products WHERE quarantine = 0").fetchone()[0]
    # "Comparables" es la metrica de load.py: tiene precio en 2 o mas supers.
    # No exige stock: un producto puede estar agotado hoy y seguir sirviendo.
    comparables = con.execute("""
        SELECT COUNT(*) FROM (
            SELECT ean FROM store_prices WHERE price IS NOT NULL
            GROUP BY ean HAVING COUNT(*) >= 2)
    """).fetchone()[0]
    puntos = con.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]
    fechas = con.execute("SELECT COUNT(DISTINCT date) FROM price_history").fetchone()[0]
    ultima = con.execute("SELECT MAX(date) FROM price_history").fetchone()[0]

    print(f"productos totales : {total}")
    print(f"  visibles        : {visibles}")
    print(f"  en cuarentena   : {total - visibles}")
    print(f"  comparables     : {comparables}   (precio en 2+ supers)")
    print(f"historial         : {puntos} puntos en {fechas} fechas (ultima: {ultima})")

    print("\npor supermercado:")
    for sid, nombre in supers(con):
        n = con.execute(
            "SELECT COUNT(*) FROM store_prices WHERE store_id = ? AND price IS NOT NULL", (sid,)
        ).fetchone()[0]
        avail = con.execute(
            "SELECT COUNT(*) FROM store_prices WHERE store_id = ? AND available = 1", (sid,)
        ).fetchone()[0]
        print(f"  {nombre:<12} {n:>6} con precio   {avail:>6} con stock")

    motivos = con.execute(
        "SELECT quarantine_reason, COUNT(*) FROM products "
        "WHERE quarantine = 1 AND quarantine_reason IS NOT NULL "
        "GROUP BY quarantine_reason ORDER BY COUNT(*) DESC LIMIT 6"
    ).fetchall()
    if motivos:
        print("\ncuarentena por motivo:")
        for motivo, n in motivos:
            print(f"  {n:>6}  {motivo[:60]}")


def mostrar(con, filas):
    lista_supers = supers(con)
    for r in filas:
        ean, nombre, cuarentena, motivo = r
        print()
        print(f"  {nombre[:70]}")
        print(f"    EAN        : {ean}")
        precios = con.execute(
            "SELECT store_id, price, available, discount FROM store_prices WHERE ean = ?",
            (ean,),
        ).fetchall()
        por_super = {p[0]: p for p in precios}
        for sid, nombre_super in lista_supers:
            if sid not in por_super:
                continue
            _, precio, disponible, desc = por_super[sid]
            extra = f"  (descuento {desc})" if desc else ""
            print(f"    {nombre_super:<10} : {fmt(precio)}  disponible={disponible}{extra}")
        if cuarentena:
            print(f"    CUARENTENA : {motivo}")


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

        cam = "SELECT ean, name, quarantine, quarantine_reason FROM products "
        if args[0] == "--buscar":
            if len(args) < 2:
                print("uso: verificar_base.py --buscar <texto>")
                return 1
            filas = con.execute(
                cam + "WHERE name LIKE ? OR ean LIKE ? ORDER BY name LIMIT 30",
                (f"%{args[1]}%", f"%{args[1]}%"),
            ).fetchall()
            if not filas:
                print(f"sin resultados para '{args[1]}'")
                return 0
            print(f"{len(filas)} resultado(s) para '{args[1]}':")
        else:
            filas = con.execute(cam + "WHERE ean = ?", (args[0],)).fetchall()
            if not filas:
                print(f"el EAN {args[0]} no esta en la base")
                return 1
        mostrar(con, filas)
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
