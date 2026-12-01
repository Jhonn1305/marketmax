"""export_history.py — exporta el historial de precios para los graficos "Ver mas".

Saca de la base solo lo que necesita el grafico y lo guarda comprimido en
db/history/price_history.jsonl.gz. Ese archivo SI va al repo: es liviano
(~1 MB por anio) y perderlo significaria perder la evolucion de precios, que no
se puede reconstruir.

Una linea por producto y fecha, con los precios indexados por super:

    {"ean":"779...","d":"2026-11-19","p":{"vea":990.0,"coto":1234.5}}

El mapa `p` crece solo: sumar Jumbo o Carrefour no cambia el formato.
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
        "SELECT ean, date, store_id, price FROM price_history "
        "WHERE available = 1 ORDER BY date ASC, ean ASC, store_id ASC"
    ).fetchall()
    con.close()

    # Agrupamos (ean, fecha) -> {super: precio} para que cada dia sea una linea.
    puntos = {}
    for ean, date, store_id, price in rows:
        clave = (date, ean)
        if clave not in puntos:
            puntos[clave] = {}
        if price is not None:
            puntos[clave][store_id] = price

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
        print(f"[OK] Historial sin cambios ({len(puntos)} puntos). No se reescribe.")
        return 0

    tmp.replace(OUT_FILE)

    fechas = sorted({d for (d, _ean) in puntos})
    kb = OUT_FILE.stat().st_size / 1024
    print(f"[OK] {len(puntos)} puntos | {len(fechas)} fechas ({fechas[0]}..{fechas[-1]}) | "
          f"{kb:.0f} KB -> {OUT_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
