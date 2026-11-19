"""export_history.py — exporta el historial de precios para los graficos "Ver mas".

Saca de la base solo lo que necesita el grafico y lo guarda comprimido en
db/history/price_history.jsonl.gz. Ese archivo SI va al repo: es liviano
(~1 MB por anio) y perderlo significaria perder la evolucion de precios, que no
se puede reconstruir.

Una linea por producto y fecha:
    {"ean":"779...","d":"2026-11-19","v":990.0,"c":1234.5}
    v = precio VEA, c = precio COTO (null si no habia).

Se ordena por fecha y EAN para que el diff de git sea minimo entre corridas.
"""
import gzip
import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = BASE_DIR / "db" / "marketmax.db"
OUT_DIR = BASE_DIR / "db" / "history"
OUT_FILE = OUT_DIR / "price_history.jsonl.gz"


def main():
    if not DB_FILE.exists():
        print(f"[ERROR] No existe la base: {DB_FILE}")
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(f"file:{DB_FILE}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT ean, date, vea_price, coto_price, vea_available, coto_available "
        "FROM price_history WHERE vea_available = 1 OR coto_available = 1 "
        "ORDER BY date ASC, ean ASC"
    ).fetchall()
    con.close()

    tmp = OUT_FILE.with_suffix(".gz.tmp")
    with gzip.GzipFile(tmp, "wb", compresslevel=9, mtime=0) as gz:
        for ean, date, v, c, _, _ in rows:
            gz.write((json.dumps(
                {"ean": ean, "d": date, "v": v, "c": c},
                ensure_ascii=False, separators=(",", ":"),
            ) + "\n").encode("utf-8"))

    # gzip guarda la fecha de modificacion en su cabecera. Con mtime=0 el
    # archivo sale identico byte a byte si los datos no cambiaron, y git no
    # registra un commit inutil todos los dias.
    nuevo = tmp.read_bytes()
    if OUT_FILE.exists() and OUT_FILE.read_bytes() == nuevo:
        tmp.unlink()
        print(f"[OK] Historial sin cambios ({len(rows)} puntos). No se reescribe.")
        return 0

    tmp.replace(OUT_FILE)

    fechas = sorted({r[1] for r in rows})
    kb = OUT_FILE.stat().st_size / 1024
    print(f"[OK] {len(rows)} puntos | {len(fechas)} fechas ({fechas[0]}..{fechas[-1]}) | "
          f"{kb:.0f} KB -> {OUT_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
