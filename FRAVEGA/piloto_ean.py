"""Piloto EAN Fravega: solapamiento y precios contra una DB publica.

No modifica la DB publica. Lee el candidato sombra y una copia read-only de
`marketmax.db` / `catalogo.db`, y escribe un reporte con cuantos EAN validos
coinciden y cuantos gana Fravega.
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sqlite3
import statistics
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
DEFAULT_DATOS = BASE / "sombra" / "fravega" / "datos.json.gz"
DEFAULT_PUBLIC = BASE / "db" / "marketmax.db"
EAN_RE = re.compile(r"^\d{8,14}$")


def _leer_datos(ruta: Path) -> dict:
    if ruta.suffix == ".gz":
        return json.loads(gzip.decompress(ruta.read_bytes()))
    return json.loads(ruta.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", default=str(DEFAULT_DATOS))
    ap.add_argument("--public-db", default=str(DEFAULT_PUBLIC))
    ap.add_argument("--salida", default=str(BASE / "logs" / "sombra" / "fravega-piloto-ean.json"))
    a = ap.parse_args()
    d = _leer_datos(Path(a.datos))
    con = sqlite3.connect(str(a.public_db))
    public = {str(r[0]) for r in con.execute("SELECT ean FROM products")}
    prices: dict[str, dict] = {}
    for ean, sid, price in con.execute(
        "SELECT ean,store_id,price FROM store_prices "
        "WHERE available=1 AND price IS NOT NULL AND price>0"
    ):
        prices.setdefault(str(ean), {})[str(sid)] = float(price)
    con.close()

    precios = d.get("precios") or {}
    validos = {k for k in precios if EAN_RE.fullmatch(str(k))}
    matched = sorted(validos & public)
    detalles = []
    for ean in matched:
        fv = (precios.get(ean) or {}).get("fravega") or {}
        fp = fv.get("price")
        pp = prices.get(ean) or {}
        if not isinstance(fp, (int, float)) or fp <= 0 or not pp:
            continue
        minimo = min(pp.values())
        diff = minimo - fp
        detalles.append({
            "ean": ean, "name": fv.get("name"), "fravega": fp,
            "public_min": minimo, "winner_public": min(pp, key=pp.get),
            "diff": round(diff, 2), "pct": round(diff / minimo * 100, 2) if minimo else 0,
        })
    wins = [x for x in detalles if x["diff"] > 0]
    iguales = [x for x in detalles if x["diff"] == 0]
    public_gana = [x for x in detalles if x["diff"] < 0]
    ahorro = [x["pct"] for x in wins]
    reporte = {
        "datos": str(a.datos), "public_db": str(a.public_db),
        "fravega_productos": len(precios), "fravega_ean_validos": len(validos),
        "public_eans": len(public), "match_ean": len(matched),
        "match_sobre_validos": round(len(matched) / len(validos), 4) if validos else 0,
        "match_sobre_public": round(len(matched) / len(public), 4) if public else 0,
        "con_precio_publico": len(detalles),
        "fravega_gana": len(wins), "empate": len(iguales), "publico_gana": len(public_gana),
        "ahorro_mediana_pct": round(statistics.median(ahorro), 2) if ahorro else None,
        "ahorro_max_pct": round(max(ahorro), 2) if ahorro else None,
        "outliers_mas_50pct": sum(1 for x in wins if x["pct"] > 50),
        "top_ahorros": sorted(wins, key=lambda x: -x["pct"])[:20],
    }
    salida = Path(a.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(reporte, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in reporte.items() if k != "top_ahorros"}, ensure_ascii=False))
    print("reporte:", salida)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
