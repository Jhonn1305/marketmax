"""Matriz local de scraping (Fase 2).

Corre un job por tienda en paralelo. Los scrapers solo escriben su JSONL; la
carga a la base va UNA sola vez al final, en serie. Respeta pausa/sombra del
registry. Alternativa local a la matriz de Actions.

    python -u utils/matriz_tiendas.py --dry-run
    python -u utils/matriz_tiendas.py --paralelo 2
    python -u utils/matriz_tiendas.py --tiendas coto,vea --sin-carga
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from tiendas import cargar_tiendas

BASE = Path(__file__).resolve().parent.parent
LOGS = BASE / "logs" / "tiendas"


def tiendas_publicadas() -> list[dict]:
    return [t for t in cargar_tiendas()
            if t.get("activo", True) and (t.get("modo") or "publicado") == "publicado"]


def _matar_arbol(pid: int) -> None:
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            os.kill(pid, 9)
    except Exception:
        pass


def correr_tienda(t: dict, timeout_s: int) -> dict:
    sid = str(t["id"])
    LOGS.mkdir(parents=True, exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d-%H%M%S")
    log = LOGS / f"matriz-{sid}-{marca}.out"
    t0 = time.time()
    rc = None
    timeout = False
    with log.open("wb") as fh:
        p = subprocess.Popen(
            [sys.executable, "-u", str(BASE / "utils" / "job_tienda.py"), "--tienda", sid],
            cwd=str(BASE), stdout=fh, stderr=subprocess.STDOUT,
        )
        try:
            rc = p.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timeout = True
            _matar_arbol(p.pid)
            try:
                p.wait(timeout=15)
            except Exception:
                pass
            rc = 124
    return {"tienda": sid, "rc": rc, "segundos": round(time.time() - t0, 1),
            "timeout": timeout, "log": str(log.relative_to(BASE))}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--tiendas", help="CSV de ids (por defecto todas las publicadas)")
    ap.add_argument("--paralelo", type=int, default=2)
    ap.add_argument("--timeout-min", type=int, default=35)
    ap.add_argument("--sin-carga", action="store_true",
                    help="solo scrapers; no corre db/load.py")
    ap.add_argument("--sin-informe", action="store_true")
    a = ap.parse_args()
    publicadas = tiendas_publicadas()
    por_id = {str(t["id"]): t for t in publicadas}
    if a.tiendas:
        pedidas = [x.strip() for x in a.tiendas.split(",") if x.strip()]
        faltan = [x for x in pedidas if x not in por_id]
        if faltan:
            print("tiendas no publicadas o inexistentes: " + ",".join(faltan), file=sys.stderr)
            return 2
        elegidas = [por_id[x] for x in pedidas]
    else:
        elegidas = publicadas
    if not elegidas:
        print("no hay tiendas publicadas", file=sys.stderr)
        return 2
    if a.dry_run:
        print("matriz:", ",".join(str(t["id"]) for t in elegidas),
              "paralelo", a.paralelo, "timeout_min", a.timeout_min)
        return 0

    inicio = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(f"[matriz] {len(elegidas)} tiendas, paralelo {a.paralelo}")
    resultados = []
    with ThreadPoolExecutor(max_workers=max(1, min(a.paralelo, len(elegidas)))) as ex:
        futs = {ex.submit(correr_tienda, t, max(1, a.timeout_min) * 60): t for t in elegidas}
        for fut in as_completed(futs):
            r = fut.result()
            resultados.append(r)
            print(f"[matriz] {r['tienda']}: rc={r['rc']} {r['segundos']}s"
                  + (" TIMEOUT" if r["timeout"] else ""), flush=True)
    resultados.sort(key=lambda x: x["tienda"])
    carga = None
    if not a.sin_carga:
        t0 = time.time()
        print("[matriz] carga unica de la base...", flush=True)
        r = subprocess.run([sys.executable, "-u", str(BASE / "db" / "load.py")], cwd=str(BASE))
        carga = {"script": "db/load.py", "rc": r.returncode, "segundos": round(time.time() - t0, 1)}
        if r.returncode == 0 and not a.sin_informe:
            t0 = time.time()
            r = subprocess.run([sys.executable, "-u", str(BASE / "utils" / "informe.py")], cwd=str(BASE))
            carga["informe"] = {"script": "utils/informe.py", "rc": r.returncode,
                                "segundos": round(time.time() - t0, 1)}
    fin = datetime.now(timezone.utc).isoformat(timespec="seconds")
    todos_ok = all(r["rc"] == 0 for r in resultados)
    if carga is not None:
        todos_ok = todos_ok and carga.get("rc") == 0
        if carga.get("informe"):
            todos_ok = todos_ok and carga["informe"]["rc"] == 0
    LOGS.mkdir(parents=True, exist_ok=True)
    nombre = f"matriz-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    reporte = {"inicio": inicio, "fin": fin, "ok": todos_ok, "paralelo": a.paralelo,
               "timeout_min": a.timeout_min, "tiendas": resultados, "carga": carga}
    (LOGS / nombre).write_text(json.dumps(reporte, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[matriz] {'OK' if todos_ok else 'CON FALLOS'} -> logs/tiendas/{nombre}")
    return 0 if todos_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
