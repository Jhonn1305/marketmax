"""La prueba que falló: con `--max-min 2` la ventana NO debe cerrarse si la
corrida sigue en curso. Antes se cerraba a los 2 minutos (bug real).

Ahora: abre la ventana, dispara una corrida, y verifica a los 3 minutos (más
allá del tope) que la ventana SIGA ABIERTA porque la corrida no terminó.
"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
PY = sys.executable
REPO = "Jhonn1305/marketmax"

OK = FAIL = 0


def chequear(nombre, cond, detalle=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK    {nombre}")
    else:
        FAIL += 1
        print(f"  FALLA {nombre}   {detalle}")


def tok():
    r = subprocess.run([r"D:\Git\cmd\git.exe", "credential", "fill"],
                       input="protocol=https\nhost=github.com\n",
                       capture_output=True, text=True, timeout=30)
    return [l.split("=", 1)[1] for l in r.stdout.splitlines()
            if l.startswith("password=")][0]


T = tok()


def run_actual():
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/actions/workflows/447551753/runs?per_page=1")
    req.add_header("Authorization", "Bearer " + T)
    d = json.load(urllib.request.urlopen(req, timeout=40))
    w = d["workflow_runs"][0]
    return w["run_number"], w["status"]


def estado():
    r = subprocess.run([PY, "-X", "utf8", str(BASE / "scripts" / "ventana_atomo.py"),
                        "--estado"], cwd=str(BASE), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.stdout or ""


# Limpiar.
subprocess.run([PY, "-X", "utf8", str(BASE / "scripts" / "ventana_atomo.py"),
                "--cerrar"], cwd=str(BASE), capture_output=True)
time.sleep(3)

num, est = run_actual()
print(f"corrida actual: #{num} {est}")
if est == "completed":
    print("disparando una nueva...")
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/actions/workflows/447551753/dispatches",
        data=json.dumps({"ref": "master"}).encode(), method="POST")
    req.add_header("Authorization", "Bearer " + T)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("Content-Type", "application/json")
    urllib.request.urlopen(req, timeout=40)
    time.sleep(20)
    num, est = run_actual()
    print(f"nueva: #{num} {est}")

# CLAVE: tope de 1 minuto, para vencerlo enseguida. Si la corrida tarda más,
# la ventana TIENE que seguir abierta.
print("\n=== abriendo ventana con --max-min 1 (tope muy corto a proposito) ===")
p = subprocess.Popen([PY, "-X", "utf8", str(BASE / "scripts" / "ventana_atomo.py"),
                      "--max-min", "1"],
                     cwd=str(BASE), stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                     errors="replace")

# Esperar a cruzar el tope de 1 minuto.
print("esperando 100 s (el tope son 60 s)...")
for i in range(10):
    time.sleep(10)
    num, est = run_actual()
    vivo = p.poll() is None
    print(f"  [{10*(i+1):3d}s] corrida {est:<12} ventana "
          f"{'ABIERTA' if vivo else 'CERRADA'}", flush=True)

num, est = run_actual()
vivo = p.poll() is None
e = estado()
chequear("pasado el tope, con la corrida EN CURSO, la ventana SIGUE ABIERTA",
         est != "completed" and vivo,
         f"corrida={est} ventana_viva={vivo}")

# Ahora esperar a que termine la corrida y ver que cierre.
print("\n=== esperando a que la corrida termine ===")
t0 = time.time()
while time.time() - t0 < 2400:
    num, est = run_actual()
    vivo = p.poll() is None
    print(f"  [{time.time()-t0:5.0f}s] corrida {est:<12} ventana "
          f"{'ABIERTA' if vivo else 'CERRADA'}", flush=True)
    if est == "completed" and not vivo:
        break
    if est == "completed" and vivo:
        time.sleep(25)
        continue
    time.sleep(30)

chequear("al terminar la corrida, la ventana se cerro", p.poll() is not None,
         "siguio abierta")
if p.poll() is not None:
    salida = p.stdout.read() if p.stdout else ""
    for l in salida.splitlines():
        if "AVISO" in l or "TERMINADA" in l or "CERRADA" in l:
            print("  ", l.strip())

print(f"\nRESULTADO: {OK} OK, {FAIL} fallas")
sys.exit(1 if FAIL else 0)
