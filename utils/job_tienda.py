"""Job scoped por tienda (Fase 2).

No cambia la corrida diaria: es el comando que podra llamar una matriz de
Actions o un disparo manual. Para una tienda corre solo sus etapas de scraping
con los reintentos/checks de `cadena.py`.

    python -u utils/job_tienda.py --listar
    python -u utils/job_tienda.py --tienda coto
    python -u utils/job_tienda.py --tienda coto --con-carga

`--con-carga` agrega db/load.py al final (la carga sigue siendo global porque
las comparaciones/quarantine cruzan tiendas).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from tiendas import cargar_tiendas, etapas_de_tienda, tienda_por_id

BASE = Path(__file__).resolve().parent.parent
PY = sys.executable
LOGS = BASE / "logs" / "tiendas"


def _correr(script: str, *args: str) -> tuple[int, float]:
    t0 = time.time()
    r = subprocess.run([PY, "-u", str(BASE / script), *args], cwd=str(BASE))
    return r.returncode, round(time.time() - t0, 1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tienda", help="id de tienda, o 'todas'")
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--con-carga", action="store_true")
    ap.add_argument("--sin-informe", action="store_true",
                    help="con --con-carga, no correr utils/informe.py")
    a = ap.parse_args()

    if a.listar:
        for t in cargar_tiendas():
            print(f"{t['id']:10s} {t.get('nombre',''):10s} activo={t.get('activo', True)} etapas={','.join(t.get('etapas') or [])}")
        return 0
    if not a.tienda:
        ap.error("falta --tienda (o --listar)")

    inicio = datetime.now(timezone.utc).isoformat(timespec="seconds")
    pasos: list[dict] = []
    if a.tienda == "todas":
        rc, seg = _correr("utils/cadena.py")
        pasos.append({"script": "utils/cadena.py", "rc": rc, "segundos": seg})
        ok = rc == 0
    else:
        try:
            t = tienda_por_id(a.tienda)
            if not t.get("activo", True):
                print(f"tienda {a.tienda} pausada en config/tiendas.json", file=sys.stderr)
                return 3
            if t.get("modo") == "sombra" and a.con_carga:
                print(f"tienda {a.tienda} está en sombra: no puede cargar a la base pública", file=sys.stderr)
                return 4
            etapas = etapas_de_tienda(a.tienda)
        except KeyError as e:
            print(e, file=sys.stderr)
            return 2
        if not etapas:
            print(f"tienda {a.tienda} sin etapas configuradas", file=sys.stderr)
            return 2
        ok = True
        for etapa in etapas:
            rc, seg = _correr("utils/cadena.py", "--solo", etapa)
            pasos.append({"script": f"cadena:{etapa}", "rc": rc, "segundos": seg})
            if rc != 0:
                ok = False
                break
        if ok and a.con_carga:
            rc, seg = _correr("db/load.py")
            pasos.append({"script": "db/load.py", "rc": rc, "segundos": seg})
            ok = rc == 0
            if ok and not a.sin_informe:
                rc, seg = _correr("utils/informe.py")
                pasos.append({"script": "utils/informe.py", "rc": rc, "segundos": seg})
                ok = rc == 0

    fin = datetime.now(timezone.utc).isoformat(timespec="seconds")
    nombre = f"{a.tienda}-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    LOGS.mkdir(parents=True, exist_ok=True)
    reporte = {"tienda": a.tienda, "inicio": inicio, "fin": fin, "ok": ok,
               "con_carga": bool(a.con_carga and a.tienda != "todas"), "pasos": pasos}
    (LOGS / nombre).write_text(json.dumps(reporte, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[job_tienda] {a.tienda}: {'OK' if ok else 'FALLO'} -> logs/tiendas/{nombre}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
