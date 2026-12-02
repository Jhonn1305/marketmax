"""Corre la cadena completa de scraping + carga y mide cada etapa.

Equivale a los pasos 1-5 de actualizar.bat, sin SEPA ni el push a GitHub.
"""
import subprocess
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
PY = r"D:\Python\python.exe"

ETAPAS = [
    ("VEA catalogo", "VEA/VEA.py"),
    ("VEA promociones", "VEA/VEA_promotions.py"),
    ("COTO catalogo", "COTO/COTO.py"),
    ("Jumbo catalogo", "JUMBO/Jumbo.py"),
    ("Jumbo promociones", "JUMBO/Jumbo_promotions.py"),
    ("carga a la base", "db/load.py"),
]

if __name__ == "__main__":
    total = 0.0
    for nombre, rel in ETAPAS:
        t0 = time.time()
        p = subprocess.run([PY, "-u", str(BASE / rel)], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        dt = time.time() - t0
        total += dt
        lineas = [l for l in (p.stdout or "").splitlines()
                  if any(k in l for k in ("FINAL", "Tiempo total", "descuentos", "Carga finalizada", "AVISO", "FALLO"))]
        resumen = lineas[-1] if lineas else "(sin salida)"
        resumen = resumen.encode("ascii", "replace").decode("ascii")
        estado = "OK " if p.returncode == 0 else f"ERR{p.returncode}"
        print(f"[{estado}] {nombre:20} {dt:7.1f}s  {resumen[:110]}")
        if p.returncode != 0:
            err = (p.stderr or "")[-400:].encode("ascii", "replace").decode("ascii")
            print("  stderr:", err)
    print(f"\nTOTAL: {total:.1f}s ({total / 60:.1f} min)")
