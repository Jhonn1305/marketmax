"""Prueba en vivo: la ventana se queda abierta y bloquea la suspension.

Se simula "todavia no corrio nada hoy" apuntando a un dia sin corridas, y se
verifica que el proceso siga vivo y que Windows tenga el bloqueo puesto.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
PY = r"D:\Python\python.exe"
MARCADOR = BASE / "logs" / "ventana_atomo.lock"
PY = sys.executable

OK = FAIL = 0


def chequear(nombre, cond, detalle=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK    {nombre}")
    else:
        FAIL += 1
        print(f"  FALLA {nombre}   {detalle}")


# 1. Se abre con un tope largo y SIN mirar GitHub (para que no la cierre).
#    Se usa --max-min 3: alcanza para observar y no deja nada prendido.
print("=== abriendo ventana de prueba (3 min, sin consultar corridas) ===")
p = subprocess.Popen([PY, "-X", "utf8", str(BASE / "scripts" / "ventana_atomo.py"),
                      "--max-min", "1", "--sin-github"],
                     cwd=str(BASE), stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                     errors="replace")
time.sleep(6)

chequear("el proceso sigue vivo", p.poll() is None, "murio enseguida")
chequear("existe el marcador", MARCADOR.exists())

estado = subprocess.run([PY, "-X", "utf8", str(BASE / "scripts" / "ventana_atomo.py"),
                         "--estado"], cwd=str(BASE), capture_output=True,
                        text=True, encoding="utf-8", errors="replace")
print("  estado:", (estado.stdout or "").strip().replace("\n", " | "))
chequear("el estado dice ABIERTA", "ABIERTA" in (estado.stdout or ""))

# 2. ¿Windows tiene el pedido de no suspender?
#    Sin admin no se puede leer powercfg /requests, asi que se comprueba que el
#    proceso haya llamado a la API y siga renovando (indirecto pero util):
#    se mira el log, que escribe cada vuelta.
log = BASE / "logs" / "ventana_atomo.log"
chequear("dejo log de apertura", log.exists()
         and "VENTANA ABIERTA" in log.read_text(encoding="utf-8", errors="replace"))

# 3. Cerrar a mano.
print("\n=== cerrando a mano ===")
subprocess.run([PY, "-X", "utf8", str(BASE / "scripts" / "ventana_atomo.py"),
                "--cerrar"], cwd=str(BASE), capture_output=True, timeout=60)
time.sleep(3)
p.wait(timeout=30)
chequear("el proceso termino al cerrar", p.poll() is not None)
chequear("el marcador se borro", not MARCADOR.exists())

salida = (p.stdout.read() or "") if p.stdout else ""
if "VENTANA CERRADA" in salida:
    for l in salida.splitlines():
        if "VENTANA" in l:
            print("  ", l.strip())

print(f"\nRESULTADO: {OK} OK, {FAIL} fallas")
sys.exit(1 if FAIL else 0)
