"""importar_historial.py — reconstruye el historial de precios en la base.

PROBLEMA QUE RESUELVE (sección 58)
  En GitHub Actions la base se crea de cero en cada corrida (.gitignore). Ese día
  solo se insertan los precios de HOY, así que el historial queda con UNA fecha
  y los gráficos "Ver más" salen vacíos: es el bug que veía mamá.
  En la PC no pasa porque la base persiste.

QUÉ HACE
  Lee `db/history/price_history.jsonl.gz` (el que versiona `export_history.py`,
  que sí viaja en el repo) y lo mete en `price_history` ANTES de la carga del
  día. Después `load.py` agrega los precios de hoy encima, y el historial crece
  un día por corrida en vez de reiniciarse.

FORMATO DEL ARCHIVO
  Una línea por (producto, fecha):
      {"ean":"779...","d":"2026-11-19","p":{"vea":990.0,"coto":1234.5}}
  Es compacto a propósito: ~1 MB por año comprimido.

PURGA (lo que pidió Juan)
  El archivo crece para siempre si no se poda. La regla: se conservan TODOS los
  días de los últimos `DIAS_RECIENTES`, y de lo anterior solo el PRIMER día de
  cada mes (la "foto" mensual). Así:
    - el gráfico de los últimos 3 meses sigue día por día,
    - la trayectoria larga se mantiene con un punto por mes,
    - y el archivo no crece sin freno.
  Antes de podar, la PC archiva los días completos en `respaldos/` (ver
  `utils/respaldar_historial.py`), así ningún dato se pierde de verdad.

USO
    python utils/importar_historial.py           # importa y poda
    python utils/importar_historial.py --solo-importar
    python utils/importar_historial.py --resumen # solo informa, no toca nada
"""
import argparse
import gzip
import json
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "db" / "marketmax.db"
ARCHIVO = BASE / "db" / "history" / "price_history.jsonl.gz"

# Días que se guardan completos. Más atrás: un punto por mes.
DIAS_RECIENTES = 120


def leer_archivo(ruta=ARCHIVO):
    """[(ean, fecha, {super: precio})] del jsonl.gz."""
    if not ruta.exists():
        return []
    out = []
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        for n, linea in enumerate(f, 1):
            linea = linea.strip()
            if not linea:
                continue
            try:
                d = json.loads(linea)
            except ValueError:
                print(f"  [AVISO] linea {n} ilegible, se saltea")
                continue
            ean, fecha, precios = d.get("ean"), d.get("d"), d.get("p") or {}
            if ean and fecha:
                out.append((ean, fecha, precios))
    return out


def podar(puntos, hoy=None, dias_recientes=DIAS_RECIENTES):
    """Deja los últimos `dias_recientes` completos y 1 punto por mes antes.

    Devuelve (conservados, quitados).
    """
    hoy = hoy or datetime.now(timezone.utc).date()
    corte = (hoy - timedelta(days=dias_recientes)).isoformat()

    # Por mes, el PRIMER día que exista (no el 1, que puede no haber corrida).
    primero_del_mes = {}
    for _ean, fecha, _p in puntos:
        if fecha >= corte:
            continue
        mes = fecha[:7]
        if mes not in primero_del_mes or fecha < primero_del_mes[mes]:
            primero_del_mes[mes] = fecha
    quedan = set(primero_del_mes.values())

    conservados, quitados = [], []
    for p in puntos:
        fecha = p[1]
        if fecha >= corte or fecha in quedan:
            conservados.append(p)
        else:
            quitados.append(p)
    return conservados, quitados


def escribir_archivo(puntos, ruta=ARCHIVO):
    """Regenera el jsonl.gz ordenado, con mtime=0 para que el diff de git sea mínimo."""
    tmp = ruta.with_suffix(".gz.tmp")
    with gzip.GzipFile(tmp, "wb", compresslevel=9, mtime=0) as gz:
        for ean, fecha, precios in sorted(puntos, key=lambda x: (x[1], x[0])):
            gz.write((json.dumps(
                {"ean": ean, "d": fecha, "p": precios},
                ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
    tmp.replace(ruta)


def importar(con, puntos):
    """Mete los puntos en price_history. No pisa nada que ya esté."""
    filas = []
    for ean, fecha, precios in puntos:
        for sid, precio in precios.items():
            if isinstance(precio, (int, float)) and precio > 0:
                filas.append((ean, fecha, sid, float(precio), None, 1))
    if not filas:
        return 0
    antes = con.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]
    con.executemany("""
        INSERT INTO price_history (ean, date, store_id, price, unit_price, available)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(ean, date, store_id) DO UPDATE SET
            price = excluded.price
    """, filas)
    con.commit()
    despues = con.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]
    return despues - antes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo-importar", action="store_true",
                    help="no poda el archivo")
    ap.add_argument("--resumen", action="store_true",
                    help="solo muestra qué hay, sin tocar la base ni el archivo")
    a = ap.parse_args()

    if not DB.exists():
        sys.exit(f"no existe {DB}")

    puntos = leer_archivo()
    if not puntos:
        print(f"[AVISO] no hay historial en {ARCHIVO}: se sigue igual")
        return 0

    fechas = sorted({p[1] for p in puntos})
    print(f"historial en el archivo: {len(puntos):,} puntos, "
          f"{len(fechas)} fechas ({fechas[0]} .. {fechas[-1]})")

    if a.resumen:
        conservados, quitados = podar(puntos)
        print(f"  con la poda quedarían {len(conservados):,} "
              f"(se quitarían {len(quitados):,})")
        return 0

    con = sqlite3.connect(str(DB))
    try:
        nuevas = importar(con, puntos)
        total = con.execute("SELECT COUNT(*) FROM price_history").fetchone()[0]
        nfechas = con.execute(
            "SELECT COUNT(DISTINCT date) FROM price_history").fetchone()[0]
        print(f"[OK] importados: {nuevas:,} filas nuevas | "
              f"price_history ahora: {total:,} filas, {nfechas} fechas")
    finally:
        con.close()

    if not a.solo_importar:
        conservados, quitados = podar(puntos)
        if quitados:
            escribir_archivo(conservados)
            print(f"[OK] podado: se quitaron {len(quitados):,} puntos "
                  f"(más de {DIAS_RECIENTES} días: queda 1 por mes)")
            print(f"     el archivo ahora tiene {len(conservados):,} puntos")
        else:
            print(f"[OK] nada que podar: todo está dentro de {DIAS_RECIENTES} días")
    return 0


if __name__ == "__main__":
    sys.exit(main())
