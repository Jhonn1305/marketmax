"""simular_ciclo.py — ensayo general del ciclo diario, sin esperar a mañana.

QUÉ HACE
  1. Abre la ventana (lo mismo que haría la tarea a las 07:50).
  2. Dispara ACTUALIZAR a mano, como lo hace cron-job.org.
  3. Mira la ventana mientras la corrida avanza: NO se puede cortar.
  4. Espera a que la corrida termine y confirma que la ventana se libera SOLA.
  5. Revisa que los datos hayan quedado bien (no solo "verde").

POR QUÉ ESTE SCRIPT Y NO PROBARLO A MANO
  El cron-job.org dispara a las 08:17 y nadie está mirando. Si algo se traba,
  la PC queda prendida hasta el tope de 150 min. Esto lo reproduce hoy.
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
PY = r"D:\Python\python.exe"
GIT = r"D:\Git\cmd\git.exe"
REPO = "Jhonn1305/marketmax"
WF_ID = 447551753
MENDOZA = timezone(timedelta(hours=-3))


def paso(msg):
    print(f"\n=== {msg} ===", flush=True)


def token():
    r = subprocess.run([GIT, "credential", "fill"],
                       input="protocol=https\nhost=github.com\n",
                       capture_output=True, text=True, timeout=30)
    for ln in (r.stdout or "").splitlines():
        if ln.startswith("password="):
            return ln.split("=", 1)[1]
    return None


def api(tok, ruta, metodo="GET", cuerpo=None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(f"https://api.github.com{ruta}", data=datos,
                                 method=metodo)
    req.add_header("Authorization", "Bearer " + tok)
    req.add_header("Accept", "application/vnd.github+json")
    if datos:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=40) as r:
        t = r.read()
        return json.loads(t) if t else None


def corridas_reales(tok, horas=24):
    """Las corridas de las últimas `horas`, igual que las lee la ventana."""
    d = api(tok, f"/repos/{REPO}/actions/workflows/{WF_ID}/runs?per_page=20")
    corte = datetime.now(timezone.utc) - timedelta(hours=horas)
    salida = []
    for r in d.get("workflow_runs", []):
        creada = datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))
        if creada >= corte:
            salida.append({"numero": r["run_number"], "creada": r["created_at"],
                           "estado": r["status"], "conclusion": r.get("conclusion")})
    return salida


def ventana_abierta():
    r = subprocess.run([PY, "-X", "utf8", str(BASE / "scripts" / "ventana_atomo.py"),
                        "--estado"], capture_output=True, text=True, timeout=60)
    return "ventana: ABIERTA" in (r.stdout or "")


def main():
    tok = token()
    if not tok:
        print("[ERROR] no tengo credencial de git: no puedo disparar ni ver corridas")
        return 1

    # --- 0. Punto de partida ---
    paso("0. Punto de partida")
    if ventana_abierta():
        print("[ERROR] ya hay una ventana abierta; cerrala primero (--cerrar)")
        return 1
    antes = api(tok, f"/repos/{REPO}/actions/workflows/{WF_ID}/runs?per_page=1")
    ultimo = antes["workflow_runs"][0]["run_number"] if antes["workflow_runs"] else 0
    print(f"última corrida: #{ultimo}")
    import sqlite3
    con = sqlite3.connect(f"file:{BASE / 'db' / 'marketmax.db'}?mode=ro", uri=True)
    n0 = con.execute("select count(*) from products").fetchone()[0]
    con.close()
    print(f"productos en la DB antes: {n0}")

    # --- 1. Abrir la ventana (como la tarea a las 07:50) ---
    paso("1. Abriendo la ventana (igual que la tarea a las 07:50)")
    subprocess.Popen([PY, "-X", "utf8", "-u",
                      str(BASE / "scripts" / "ventana_atomo.py")],
                     cwd=str(BASE), creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(20):
        time.sleep(1)
        if ventana_abierta():
            break
    else:
        print("[ERROR] la ventana no abrió")
        return 1
    print("ventana ABIERTA")

    # --- 2. Disparar (como cron-job.org) ---
    paso("2. Disparando ACTUALIZAR (como cron-job.org a las 08:17)")
    api(tok, f"/repos/{REPO}/actions/workflows/{WF_ID}/dispatches",
        "POST", {"ref": "master"})
    print("disparo aceptado (204)")

    numero = None
    for _ in range(30):
        time.sleep(3)
        d = api(tok, f"/repos/{REPO}/actions/workflows/{WF_ID}/runs?per_page=1")
        if d["workflow_runs"] and d["workflow_runs"][0]["run_number"] > ultimo:
            numero = d["workflow_runs"][0]["run_number"]
            break
    if numero is None:
        print("[ERROR] la corrida no apareció")
        return 1
    print(f"corrida #{numero} creada")

    # --- 3. Vigilar: la ventana NO puede cortar ---
    paso("3. Vigilando (la ventana tiene que seguir abierta)")
    t0 = time.time()
    ultimo_estado = None
    while time.time() - t0 < 45 * 60:
        d = api(tok, f"/repos/{REPO}/actions/workflows/{WF_ID}/runs?per_page=1")
        r = d["workflow_runs"][0]
        abierta = ventana_abierta()
        linea = f"[{int(time.time()-t0):4d}s] #{r['run_number']} {r['status']:12s} ventana {'ABIERTA' if abierta else 'CERRADA'}"
        if linea != ultimo_estado:
            print(linea, flush=True)
            ultimo_estado = linea
        if r["status"] == "completed":
            print(f"corrida #{r['run_number']} TERMINADA: {r['conclusion']}")
            break
        if not abierta:
            print("[FALLA] la ventana se cerró CON LA CORRIDA EN CURSO")
            return 1
        time.sleep(15)
    else:
        print("[FALLA] la corrida no terminó en 45 min")
        return 1

    # --- 4. La ventana tiene que liberarse sola ---
    paso("4. ¿Se liberó sola?")
    for _ in range(30):
        time.sleep(2)
        if not ventana_abierta():
            print("ventana CERRADA sola despues de la corrida")
            break
    else:
        print("[FALLA] la corrida terminó y la ventana sigue abierta")
        return 1
    est = json.loads((BASE / "logs" / "ventana_atomo.json").read_text(encoding="utf-8"))
    print(f"  motivo: {est.get('motivo')}")
    print(f"  minutos: {est.get('minutos')}")

    # --- 5. ¿Los datos quedaron BIEN? (verde no es lo mismo que completo) ---
    paso("5. Datos")
    d = api(tok, f"/repos/{REPO}/actions/runs/{r['id']}/jobs")
    for j in d.get("jobs", []):
        malos = [s["name"] for s in j.get("steps", [])
                 if s.get("conclusion") not in ("success", "skipped", None)]
        print(f"  pasos OK: {len(j.get('steps', []))}, con problema: {malos or 'ninguno'}")
    con = sqlite3.connect(f"file:{BASE / 'db' / 'marketmax.db'}?mode=ro", uri=True)
    n1 = con.execute("select count(*) from products").fetchone()[0]
    con.close()
    print(f"  productos en la DB despues: {n1} (antes {n0})")
    print(f"  URL de la corrida: {r['html_url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
