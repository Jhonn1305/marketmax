"""Simula un runner de Actions: base NUEVA desde cero y corre las etapas.

Es la prueba que faltaba: en la PC siempre hay base, asi que el bug de
"no such table: users" no aparecia nunca en local.
"""
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
PY = r"D:\Python\python.exe"

OK = FAIL = 0


def chequear(nombre, cond, detalle=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK    {nombre}")
    else:
        FAIL += 1
        print(f"  FALLA {nombre}   {detalle}")


tmp = Path(tempfile.mkdtemp(prefix="mm_runner_"))
db = tmp / "marketmax.db"
print(f"base de prueba: {db}")
print("(no existe todavia: es lo que ve un runner recien arrancado)\n")

env = dict(os.environ)
env["MARKETMAX_DB"] = str(db)

print("=== correr load.py sobre una base que NO existe ===")
r = subprocess.run([PY, "-X", "utf8", "-u", "db/load.py"], cwd=str(BASE),
                   capture_output=True, text=True, encoding="utf-8",
                   errors="replace", env=env, timeout=1800)
print(f"  codigo {r.returncode}")
salida = (r.stdout or "") + (r.stderr or "")
for ln in salida.splitlines()[:6]:
    print("   ", ln)
if r.returncode != 0:
    print("  ... ultimas lineas ...")
    for ln in salida.splitlines()[-20:]:
        print("   ", ln)
chequear("load.py corre sobre base nueva", r.returncode == 0,
         f"codigo {r.returncode}")

print("\n=== que tablas quedaron ===")
con = sqlite3.connect(db)
tablas = {x[0] for x in con.execute(
    "SELECT name FROM sqlite_master WHERE type='table'")}
con.close()
print("  ", len(tablas), "tablas:", ", ".join(sorted(tablas)))
for t in ("users", "watchlist", "notificaciones", "alertas_enviadas",
          "alertas_pendientes", "grupos"):
    chequear(f"existe {t}", t in tablas)

print("\n=== avisos_diarios.py sobre la base nueva ===")
r = subprocess.run([PY, "-X", "utf8", "-u", "utils/avisos_diarios.py"],
                   cwd=str(BASE), capture_output=True, text=True,
                   encoding="utf-8", errors="replace", env=env, timeout=300)
print(f"  codigo {r.returncode}")
salida = (r.stdout or "") + (r.stderr or "")
for ln in salida.splitlines()[-6:]:
    print("   ", ln)
chequear("avisos_diarios NO se cae con no such table", r.returncode == 0
         and "no such table" not in salida, salida[-200:])

print("\n=== build_paquete.py sobre la base nueva ===")
r = subprocess.run([PY, "-X", "utf8", "-u", "utils/build_paquete.py"],
                   cwd=str(BASE), capture_output=True, text=True,
                   encoding="utf-8", errors="replace", env=env, timeout=600)
print(f"  codigo {r.returncode}")
salida = (r.stdout or "") + (r.stderr or "")
for ln in salida.splitlines()[-8:]:
    print("   ", ln)
chequear("build_paquete NO se cae con no such table", r.returncode == 0
         and "no such table" not in salida, salida[-200:])

print("\n=== la PC (base existente) no se rompe ===")
# Se corre load.py contra la base REAL pero sin permitir escritura: solo se
# comprueba que el esquema no explota sobre una base que ya tiene todo.
r = subprocess.run([PY, "-X", "utf8", "-c",
                    "import sys; sys.path.insert(0,'db');"
                    "import sqlite3, esquema;"
                    "c=sqlite3.connect('db/marketmax.db');"
                    "c.execute('BEGIN'); esquema.crear(c);"
                    "print('esquema aplicado sobre la base real sin error');"
                    "c.rollback()"],
                   cwd=str(BASE), capture_output=True, text=True,
                   encoding="utf-8", errors="replace", timeout=120)
print(f"  codigo {r.returncode}: {(r.stdout or '').strip()}")
chequear("el esquema idempotente sobre la base real", r.returncode == 0,
         r.stderr[:200])

shutil.rmtree(tmp, ignore_errors=True)
print(f"\nRESULTADO: {OK} OK, {FAIL} fallas")
sys.exit(1 if FAIL else 0)
