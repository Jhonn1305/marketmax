"""export_history.py — exporta el historial de precios para los graficos "Ver mas".

Saca de la base solo lo que necesita el grafico y lo guarda comprimido en
db/history/price_history.jsonl.gz. Ese archivo SI va al repo: es liviano
(~1 MB por anio) y perderlo significaria perder la evolucion de precios, que no
se puede reconstruir.

Una linea por producto y fecha, con los precios indexados por super:

    {"ean":"779...","d":"2026-11-19","p":{"vea":990.0,"coto":1234.5}}

El mapa `p` crece solo: sumar Jumbo o Carrefour no cambia el formato.
Se ordena por fecha y EAN para que el diff de git sea minimo entre corridas.

FUSIONA EN VEZ DE REESCRIBIR (seccion 58)
  ANTES este script escribia el archivo SOLO con lo que habia en la base. En
  GitHub Actions la base se crea de cero en cada corrida, asi que el archivo
  salia con UNA SOLA FECHA y borraba todo lo anterior. Se ve en git: cada
  commit de corrida desde el 10/12 dejo 1 fecha, mientras el de la PC
  (5bd2074) tenia 19. Era el "los graficos estan vacios" de la PC de mama.

  AHORA primero LEE el archivo que ya esta en el repo y despues le suma lo de
  la base. Los datos de la base mandan si hay el mismo (ean, fecha), porque son
  los mas nuevos. Asi el historial crece un dia por corrida.
"""
import gzip
import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = BASE_DIR / "db" / "marketmax.db"
OUT_DIR = BASE_DIR / "db" / "history"
OUT_FILE = OUT_DIR / "price_history.jsonl.gz"


def leer_previo(ruta):
    """{(fecha, ean): {super: precio}} del archivo que ya esta en el repo."""
    puntos = {}
    if not ruta.exists():
        return puntos
    try:
        with gzip.open(ruta, "rt", encoding="utf-8") as f:
            for l in f:
                l = l.strip()
                if not l:
                    continue
                try:
                    d = json.loads(l)
                except ValueError:
                    continue
                ean, fecha, precios = d.get("ean"), d.get("d"), d.get("p") or {}
                if ean and fecha and precios:
                    puntos[(fecha, ean)] = dict(precios)
    except (OSError, EOFError) as e:
        print(f"[AVISO] no pude leer el historial anterior ({e}): se regenera "
              f"solo con la base")
    return puntos


def main():
    if not DB_FILE.exists():
        print(f"[ERROR] No existe la base: {DB_FILE}")
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Lo que ya estaba (el historial acumulado de los dias anteriores).
    puntos = leer_previo(OUT_FILE)
    previos = len({f for (f, _e) in puntos})
    print(f"historial anterior: {len(puntos):,} puntos, {previos} fechas")

    # 2. Lo de la base (manda si hay la misma clave: es lo mas nuevo).
    con = sqlite3.connect(f"file:{DB_FILE}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT ean, date, store_id, price FROM price_history "
        "WHERE available = 1 AND price > 0 ORDER BY date ASC, ean ASC, store_id ASC"
    ).fetchall()
    con.close()

    de_base = 0
    for ean, date, store_id, price in rows:
        if price is None:
            continue
        puntos.setdefault((date, ean), {})[store_id] = price
        de_base += 1
    print(f"de la base: {de_base:,} precios")

    tmp = OUT_FILE.with_suffix(".gz.tmp")
    with gzip.GzipFile(tmp, "wb", compresslevel=9, mtime=0) as gz:
        for (date, ean) in sorted(puntos):
            gz.write((json.dumps(
                {"ean": ean, "d": date, "p": puntos[(date, ean)]},
                ensure_ascii=False, separators=(",", ":"),
            ) + "\n").encode("utf-8"))

    # gzip guarda la fecha de modificacion en su cabecera. Con mtime=0 el
    # archivo sale identico byte a byte si los datos no cambiaron, y git no
    # registra un commit inutil todos los dias.
    nuevo = tmp.read_bytes()
    if OUT_FILE.exists() and OUT_FILE.read_bytes() == nuevo:
        tmp.unlink()
        print(f"[OK] Historial sin cambios ({len(puntos):,} puntos). No se reescribe.")
        return 0

    tmp.replace(OUT_FILE)

    fechas = sorted({d for (d, _ean) in puntos})
    kb = OUT_FILE.stat().st_size / 1024
    print(f"[OK] {len(puntos):,} puntos | {len(fechas)} fechas "
          f"({fechas[0]}..{fechas[-1]}) | {kb:.0f} KB -> {OUT_FILE}")
    # Aviso si el acumulado NO crecio: es la senal de que la base se creo de
    # cero y este archivo no se pudo leer. Sin esto el bug vuelve en silencio.
    if len(fechas) < previos:
        print(f"[AVISO] las fechas BAJARON de {previos} a {len(fechas)}: "
              f"se perdio historial")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
