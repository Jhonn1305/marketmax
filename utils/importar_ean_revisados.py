"""importar_ean_revisados.py — mete en la base los veredictos del visor.

El visor "Revisar productos inválidos" descarga `ean-revisados.csv` con lo que
miraste (sección 60). Esto lo carga en `ean_revisados`:

    mismo    -> veredicto 'igual'      -> load.py NO lo vuelve a marcar
    distinto -> veredicto 'distinto'   -> queda como "EAN cruzado confirmado"

Uso:
    python utils/importar_ean_revisados.py ruta\\al\\ean-revisados.csv
    python utils/importar_ean_revisados.py --listar
"""
import argparse
import csv
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "db" / "marketmax.db"
VALIDOS = {"igual", "distinto"}


def listar(con):
    filas = con.execute(
        "SELECT ean, veredicto, revisado FROM ean_revisados ORDER BY revisado DESC"
    ).fetchall()
    if not filas:
        print("no hay EAN revisados todavía")
        return
    for ean, ver, rev in filas:
        print(f"  {ean}  {ver:9s}  {rev}")


def importar(con, ruta):
    if not ruta.exists():
        sys.exit(f"no existe {ruta}")
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    n = 0
    with ruta.open(encoding="utf-8-sig") as f:
        for fila in csv.DictReader(f):
            ean = (fila.get("ean") or "").strip()
            ver = (fila.get("veredicto") or "").strip().lower()
            if not ean or ver not in VALIDOS:
                print(f"  [AVISO] fila salteada: {fila}")
                continue
            con.execute(
                "INSERT INTO ean_revisados (ean, veredicto, nota, revisado) "
                "VALUES (?, ?, NULL, ?) "
                "ON CONFLICT(ean) DO UPDATE SET "
                "veredicto=excluded.veredicto, revisado=excluded.revisado",
                (ean, ver, ahora))
            # Se guarda con qué precio se revisó, para no volver a mostrarlo
            # hasta que cambie (sección 60).
            pr = (fila.get("precio") or "").strip()
            try:
                precio = float(pr) if pr else None
            except ValueError:
                precio = None
            con.execute(
                "INSERT INTO revisado_precio (ean, precio, revisado) "
                "VALUES (?, ?, ?) "
                "ON CONFLICT(ean) DO UPDATE SET "
                "precio=excluded.precio, revisado=excluded.revisado",
                (ean, precio, ahora))
            n += 1
    con.commit()
    print(f"[OK] {n} EAN revisados importados")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archivo", nargs="?", type=Path)
    ap.add_argument("--listar", action="store_true")
    a = ap.parse_args()

    if not DB.exists():
        sys.exit(f"no existe {DB}")
    con = sqlite3.connect(str(DB))
    try:
        if a.listar:
            listar(con)
            return 0
        if not a.archivo:
            ap.print_help()
            return 1
        importar(con, a.archivo)
        listar(con)
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(main())
