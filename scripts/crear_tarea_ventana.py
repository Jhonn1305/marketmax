"""crear_tarea_ventana.py — crea la tarea que DESPIERTA la PC para el túnel.

QUE HACE LA TAREA
  07:50 todos los días (Mendoza):
    1. Despierta la PC (`WakeToRun`), aunque esté suspendida.
    2. Corre `ventana_atomo.bat`:
         - levanta el proxy y el túnel, y publica la URL nueva en GitHub
         - mantiene la PC despierta
         - consulta GitHub hasta ver la corrida del día TERMINADA
         - recién ahí libera la PC

POR QUÉ SE CREA POR XML Y NO CON `schtasks /create`
  `schtasks /create` **no tiene bandera** para `WakeToRun`, y al recrear la
  tarea con `/F` **borra los valores** que se hayan puesto antes por XML
  (pasó: se creó, se puso WakeToRun, se volvió a crear y se perdió).
  La única forma que funciona siempre es escribir el XML completo y hacer
  `schtasks /create /xml`.

USO
    python scripts\\crear_tarea_ventana.py            # crea (o actualiza)
    python scripts\\crear_tarea_ventana.py --ver
    python scripts\\crear_tarea_ventana.py --borrar
"""
import argparse
import getpass
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
BAT = BASE / "ventana_atomo.bat"
TAREA = "MarketMax - Ventana Atomo"
HORA = "07:50"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def _xml() -> str:
    usuario = os.environ.get("USERNAME") or getpass.getuser()
    dominio = os.environ.get("USERDOMAIN") or os.environ.get("COMPUTERNAME") or ""
    quien = f"{dominio}\\{usuario}" if dominio else usuario
    # Inicio: la próxima vez que sean las 07:50.
    ahora = datetime.now()
    ini = ahora.replace(hour=7, minute=50, second=0, microsecond=0)
    if ini <= ahora:
        ini = ini.replace(day=ini.day + 1)
    fecha = ini.strftime("%Y-%m-%dT%H:%M:%S")
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Despierta la PC para que el tunel de Atomo este vivo a las 08:17, y la libera cuando la corrida de GitHub Actions termino.</Description>
    <Author>MarketMax</Author>
  </RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>{fecha}</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay>
        <DaysInterval>1</DaysInterval>
      </ScheduleByDay>
    </CalendarTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{quien}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable>
    <IdleSettings>
      <StopOnIdleEnd>false</StopOnIdleEnd>
      <RestartOnIdle>false</RestartOnIdle>
    </IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>true</WakeToRun>
    <ExecutionTimeLimit>PT3H</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>"{BAT}"</Command>
    </Exec>
  </Actions>
</Task>
"""


def crear():
    if not BAT.exists():
        print(f"[ERROR] no existe {BAT}")
        return 1
    # El XML se guarda en UTF-16 con BOM: es lo que Windows espera de forma
    # más confiable para `schtasks /xml`.
    fd, ruta = tempfile.mkstemp(suffix=".xml")
    os.close(fd)
    tmp = Path(ruta)
    try:
        tmp.write_text(_xml(), encoding="utf-16")
        r = subprocess.run(["schtasks", "/create", "/tn", TAREA, "/xml",
                            str(tmp), "/f"],
                           capture_output=True, text=True, encoding="cp850",
                           errors="replace", timeout=120)
        if r.returncode != 0:
            print(f"[ERROR] {(r.stdout or '') + (r.stderr or '')}")
            return 1
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass
    print(f"tarea '{TAREA}' creada para las {HORA} todos los días")
    return 0


def ver():
    r = subprocess.run(["schtasks", "/query", "/tn", TAREA, "/xml"],
                       capture_output=True, timeout=60)
    if r.returncode != 0:
        print(f"la tarea '{TAREA}' no existe")
        return 1
    crudo = r.stdout or b""
    if crudo.startswith(b"\xff\xfe"):
        t = crudo[2:].decode("utf-16-le", errors="replace")
    else:
        t = crudo.decode("utf-8", errors="replace")
    print(f"=== {TAREA} ===")
    for clave in ("StartBoundary", "DaysInterval", "WakeToRun",
                  "StartWhenAvailable", "DisallowStartIfOnBatteries",
                  "ExecutionTimeLimit", "Enabled", "RunLevel"):
        for linea in t.splitlines():
            if f"<{clave}>" in linea:
                print(f"  {linea.strip()}")
                break
    for linea in t.splitlines():
        if "<Command>" in linea:
            print(f"  {linea.strip()}")
    # Verificación explícita de lo que importa.
    ok = "<WakeToRun>true</WakeToRun>" in t
    print()
    print("  DESPERTAR LA PC:", "SI" if ok else "NO  <-- revisar")
    return 0 if ok else 1


def borrar():
    r = subprocess.run(["schtasks", "/delete", "/tn", TAREA, "/f"],
                       capture_output=True, text=True, encoding="cp850",
                       errors="replace", timeout=60)
    print("borrada" if r.returncode == 0 else
          f"[AVISO] {(r.stdout or '') + (r.stderr or '')}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--borrar", action="store_true")
    ap.add_argument("--ver", action="store_true")
    a = ap.parse_args()

    if a.ver:
        return ver()
    if a.borrar:
        return borrar()

    if crear() != 0:
        return 1
    print()
    rc = ver()
    print("\nLa PC se despierta sola a las 07:50, levanta el túnel, y se libera")
    print("cuando la corrida de Actions termina de verdad.")
    return rc


if __name__ == "__main__":
    sys.exit(main())
