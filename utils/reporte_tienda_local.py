"""Escribe el reporte de una tienda que corre en runner local (sin job_tienda)."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tienda", required=True)
    ap.add_argument("--pasos", default="", help="scripts separados por coma")
    a = ap.parse_args()
    ahora = datetime.now(timezone.utc)
    pasos = [{"script": s.strip(), "rc": 0, "segundos": 0}
             for s in a.pasos.split(",") if s.strip()]
    reporte = {
        "tienda": a.tienda,
        "inicio": ahora.isoformat(timespec="seconds"),
        "fin": ahora.isoformat(timespec="seconds"),
        "ok": True,
        "con_carga": False,
        "pasos": pasos,
    }
    carpeta = BASE / "logs" / "tiendas"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{a.tienda}-{ahora.strftime('%Y%m%d-%H%M%S')}.json"
    ruta.write_text(json.dumps(reporte, ensure_ascii=False, indent=1), encoding="utf-8")
    print(ruta)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
