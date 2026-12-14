"""respaldar_historial.py — guarda una copia mensual COMPLETA del historial.

POR QUÉ (sección 58, lo pidió Juan)
  El archivo del repo (`db/history/price_history.jsonl.gz`) se poda: pasados
  120 días se queda con un punto por mes, para que no crezca sin freno. Eso
  alcanza para el gráfico, pero pierde el detalle diario viejo.

  Este script se corre en la PC, que es la que tiene la base completa, y deja
  una foto por mes en `respaldos/historial/`. Si algún día hace falta un día
  viejo con detalle, está ahí y no en el repo.

QUÉ GUARDA
    respaldos/historial/AAAA-MM.jsonl.gz    todo el historial hasta ese mes
  Se escribe UNA vez por mes: si ya existe el del mes actual, no lo toca (así
  la foto queda del día que se empezó el mes y no cambia todo el tiempo).

USO
    python utils/respaldar_historial.py          # guarda si falta el del mes
    python utils/respaldar_historial.py --forzar # lo reescribe igual
    python utils/respaldar_historial.py --listar # qué respaldos hay
"""
import argparse
import gzip
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "db" / "marketmax.db"
DESTINO = BASE / "respaldos" / "historial"


def nombre_del_mes(ahora=None):
    return (ahora or datetime.now(timezone.utc)).strftime("%Y-%m")


def respaldar(con, destino, forzar=False):
    destino.mkdir(parents=True, exist_ok=True)
    salida = destino / f"{nombre_del_mes()}.jsonl.gz"
    if salida.exists() and not forzar:
        return salida, False, 0

    filas = con.execute("""
        SELECT ean, date, store_id, price FROM price_history
        WHERE available = 1 AND price > 0
        ORDER BY date ASC, ean ASC, store_id ASC
    """).fetchall()

    # Mismo formato compacto que el archivo del repo: una línea por
    # (producto, fecha) con los precios por super.
    puntos = {}
    for ean, fecha, sid, precio in filas:
        puntos.setdefault((fecha, ean), {})[sid] = precio

    tmp = salida.with_suffix(".gz.tmp")
    with gzip.GzipFile(tmp, "wb", compresslevel=9, mtime=0) as gz:
        for (fecha, ean) in sorted(puntos):
            gz.write((json.dumps(
                {"ean": ean, "d": fecha, "p": puntos[(fecha, ean)]},
                ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
    tmp.replace(salida)
    return salida, True, len(puntos)


def listar(destino):
    if not destino.exists():
        print("no hay respaldos todavía")
        return
    for f in sorted(destino.glob("*.jsonl.gz")):
        mb = f.stat().st_size / 1024 / 1024
        n = 0
        with gzip.open(f, "rt", encoding="utf-8") as g:
            for _ in g:
                n += 1
        print(f"  {f.name:16s} {mb:6.2f} MB   {n:,} puntos")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--forzar", action="store_true",
                    help="reescribe el respaldo del mes aunque ya exista")
    ap.add_argument("--listar", action="store_true")
    a = ap.parse_args()

    if a.listar:
        listar(DESTINO)
        return 0

    if not DB.exists():
        sys.exit(f"no existe {DB}")

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        salida, nuevo, n = respaldar(con, DESTINO, a.forzar)
    finally:
        con.close()

    if not nuevo:
        print(f"[OK] ya existe el respaldo del mes: {salida.name} (no se toca)")
        return 0
    mb = salida.stat().st_size / 1024 / 1024
    print(f"[OK] respaldo del mes: {salida}  ({mb:.2f} MB, {n:,} puntos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
