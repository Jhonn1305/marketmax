r"""Depura el historial de precios: deja el detalle fino cerca y lo comprime lejos.

POR QUE EXISTE:
`price_history` crece ~36.000 filas por dia (~600.000 en 17 dias). En un anio
son 13 millones de filas y unos 3 GB. Ningun hosting gratuito aguanta eso, y el
grafico "Ver mas" NO necesita un punto por dia de hace un anio: necesita la
FORMA de la curva.

REGLA DE RETENCION (por antiguedad de la fecha):
  ultimos 90 dias   -> se guarda TODOS los dias (detalle fino para el grafico)
  90 dias a 3 anios -> se guarda 1 de cada 7 (los lunes)
  mas de 3 anios    -> se guarda 1 por mes (el dia 1)

Con eso, 3 anios quedan en ~2 millones de filas en vez de 39.

DOS FASES, siempre en este orden:
  1. `--exportar`  : guarda TODO el dia en un archivo comprimido (para Drive)
                     ANTES de borrar nada. Es el respaldo permanente.
  2. `--depurar`   : borra del historial lo que la regla ya no retiene.

Uso:
  python utils\depurar_historial.py --exportar          (exporta todos los dias)
  python utils\depurar_historial.py --exportar --desde 2026-12-01
  python utils\depurar_historial.py --depurar            (simula)
  python utils\depurar_historial.py --depurar --aplicar  (borra de verdad)
"""
import argparse
import gzip
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "db" / "marketmax.db"
EXPORT = BASE / "db" / "historial-exportado"

DIAS_DETALLE = 90        # hasta aca se guarda todos los dias
DIAS_SEMANAL = 3 * 365  # hasta aca se guarda 1 de cada 7


def conectar(escritura=False):
    if not DB.exists():
        raise SystemExit(f"No existe la base: {DB}")
    if escritura:
        return sqlite3.connect(DB)
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


# ------------------------------------------------------------------ exportar
def exportar(desde=None):
    """Guarda cada dia completo en un .jsonl.gz. Es el respaldo permanente."""
    EXPORT.mkdir(parents=True, exist_ok=True)
    con = conectar()
    sql = ("SELECT date, COUNT(*) FROM price_history "
           "GROUP BY date ORDER BY date ASC")
    params = []
    if desde:
        sql = ("SELECT date, COUNT(*) FROM price_history WHERE date >= ? "
               "GROUP BY date ORDER BY date ASC")
        params = [desde]

    dias = con.execute(sql, params).fetchall()
    if not dias:
        print("no hay dias para exportar")
        con.close()
        return 0

    print(f"exportando {len(dias)} dia(s) a {EXPORT}")
    total = 0
    for fecha, n in dias:
        destino = EXPORT / f"{fecha}.jsonl.gz"
        if destino.exists():
            print(f"  {fecha}: ya existe, se saltea ({n:,} filas)")
            continue
        filas = con.execute(
            "SELECT ean, store_id, price, unit_price, available "
            "FROM price_history WHERE date = ? ORDER BY ean, store_id", (fecha,)
        ).fetchall()
        with gzip.open(destino, "wt", encoding="utf-8", compresslevel=9) as f:
            for ean, sid, precio, unitario, disp in filas:
                f.write(f'{{"ean":"{ean}","s":"{sid}","p":{precio},'
                        f'"u":{unitario},"a":{disp}}}\n')
        total += len(filas)
        kb = destino.stat().st_size / 1024
        print(f"  {fecha}: {len(filas):,} filas -> {destino.name} ({kb:.0f} KB)")
    con.close()
    print(f"[OK] exportadas {total:,} filas")
    return 0


# ------------------------------------------------------------------ depurar
def que_se_guarda(fecha_iso, hoy=None):
    """Devuelve True si esa fecha sobrevive a la regla de retencion."""
    hoy = hoy or date.today()
    try:
        d = datetime.strptime(fecha_iso, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return True   # fecha rara: no se borra, es mas seguro conservar
    antiguedad = (hoy - d).days
    if antiguedad <= DIAS_DETALLE:
        return True
    if antiguedad <= DIAS_SEMANAL:
        return d.weekday() == 0          # lunes
    return d.day == 1                    # primero de cada mes


def depurar(aplicar=False):
    con = conectar(escritura=aplicar)
    hoy = date.today()
    dias = con.execute(
        "SELECT date, COUNT(*) FROM price_history GROUP BY date ORDER BY date ASC"
    ).fetchall()

    borrar, conservar = 0, 0
    detalle = []
    for fecha, n in dias:
        if que_se_guarda(fecha, hoy):
            conservar += n
        else:
            borrar += n
            detalle.append((fecha, n))

    print(f"dias en la base: {len(dias)}")
    print(f"  se conservan: {conservar:,} filas")
    print(f"  se borrarian: {borrar:,} filas ({len(detalle)} dias)")
    if detalle:
        print("  dias a borrar:")
        for fecha, n in detalle[:12]:
            print(f"    {fecha}: {n:,}")
        if len(detalle) > 12:
            print(f"    ... y {len(detalle) - 12} mas")

    if not aplicar:
        con.close()
        print()
        print("SIMULACION: no se borro nada. Agregá --aplicar.")
        print("Antes de aplicar, corre --exportar para tener el respaldo.")
        return 0

    for fecha, _ in detalle:
        con.execute("DELETE FROM price_history WHERE date = ?", (fecha,))
    con.commit()
    # VACUUM devuelve el espacio del archivo, pero necesita la base libre.
    try:
        con.execute("VACUUM")
    except sqlite3.OperationalError as e:
        print(f"  (no se pudo VACUUM: {e})")
    restantes = con.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]
    con.close()
    print(f"[OK] borradas {borrar:,} filas. Quedan {restantes:,}.")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exportar", action="store_true", help="guarda cada dia en .gz")
    ap.add_argument("--desde", help="exportar desde esta fecha (AAAA-MM-DD)")
    ap.add_argument("--depurar", action="store_true", help="aplica la retencion")
    ap.add_argument("--aplicar", action="store_true", help="borra de verdad")
    a = ap.parse_args()

    if a.exportar:
        return exportar(a.desde)
    if a.depurar:
        return depurar(a.aplicar)
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
