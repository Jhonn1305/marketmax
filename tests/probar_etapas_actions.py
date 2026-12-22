"""Prueba cada etapa nueva del workflow, en el orden en que corre Actions.

Se saltea el scraping (tarda 20 min y ya se probo). Lo que importa es que las
4 etapas NUEVAS no exploten en un runner limpio.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
PY = r"D:\Python\python.exe"

ETAPAS = [
    # (nombre, comando, obligatorio)
    ("3. export_history", [PY, "-X", "utf8", "-u", "db/export_history.py"], False),
    ("5. avisos_diarios", [PY, "-X", "utf8", "-u", "utils/avisos_diarios.py",
                           "--simular"], True),
    ("6. enviar_telegram", [PY, "-X", "utf8", "-u", "utils/enviar_telegram.py",
                            "--simular"], False),
    ("7. avisar_roturas", [PY, "-X", "utf8", "-u", "utils/avisar_roturas.py"], False),
]

OK = FAIL = 0
for nombre, cmd, obligatorio in ETAPAS:
    print("\n" + "=" * 62)
    print(nombre)
    print("=" * 62)
    t0 = time.time()
    r = subprocess.run(cmd, cwd=str(BASE), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=600)
    dur = time.time() - t0
    salida = ((r.stdout or "") + (r.stderr or "")).strip()
    for ln in salida.splitlines()[-14:]:
        print("  " + ln)
    print(f"  -> codigo {r.returncode} en {dur:.1f}s")
    if r.returncode == 0:
        OK += 1
    else:
        # Las etapas opcionales en Actions llevan continue-on-error: un fallo
        # ahi no corta la actualizacion. Solo es grave si es obligatoria.
        marca = "FALLO" if obligatorio else "fallo (opcional en el workflow)"
        print(f"  [{marca}]")
        if obligatorio:
            FAIL += 1

print(f"\nRESULTADO: {OK} OK, {FAIL} fallas obligatorias")
sys.exit(1 if FAIL else 0)
