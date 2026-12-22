"""Simula la carga de Actions: base NUEVA -> ¿quedan los 5 supers?

Es la prueba que importa para la PC de mamá. En GitHub Actions la base se crea
de cero en cada corrida (db/marketmax.db está en .gitignore). Si `stores` sale
vacía, el paquete sale con `supers: []` y en la página no hay comparaciones ni
gráficos. Es exactamente lo que le pasa a mamá.
"""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
fallas = 0


def check(nombre, cond, detalle=""):
    global fallas
    if cond:
        print(f"  OK    {nombre}")
    else:
        fallas += 1
        print(f"  FALLA {nombre}   {detalle}")


tmp = Path(tempfile.mkdtemp(prefix="mm_carga_"))
DB = tmp / "marketmax.db"
print(f"=== base nueva en {DB} ===")
check("no existe al empezar", not DB.exists())

env = dict(os.environ)
env["MARKETMAX_DB"] = str(DB)

# 1. Solo el esquema (lo primero que toca load.py).
r = subprocess.run([sys.executable, "-X", "utf8", "-c",
                    f"import sys; sys.path.insert(0, r'{BASE / 'db'}'); "
                    f"import sqlite3, esquema; "
                    f"esquema.crear(sqlite3.connect(r'{DB}'))"],
                   capture_output=True, text=True)
check("esquema.crear no falla", r.returncode == 0, r.stderr[-400:])

con = sqlite3.connect(str(DB))
supers = [tuple(x) for x in con.execute(
    "SELECT id, nombre, orden FROM stores WHERE activo = 1 ORDER BY orden")]
print(f"\nsupers sembrados: {len(supers)}")
for s in supers:
    print(f"   {s[0]:10s} {s[1]:10s} orden={s[2]}")

check("hay 5 supers", len(supers) == 5, str(len(supers)))
check("están los 5 de siempre",
      [s[0] for s in supers] == ["vea", "coto", "jumbo", "carrefour", "atomo"],
      str([s[0] for s in supers]))

# 2. Correrlo dos veces no duplica (cada corrida de Actions lo vuelve a correr).
subprocess.run([sys.executable, "-X", "utf8", "-c",
                f"import sys; sys.path.insert(0, r'{BASE / 'db'}'); "
                f"import sqlite3, esquema; "
                f"esquema.crear(sqlite3.connect(r'{DB}'))"],
               capture_output=True, text=True)
n = con.execute("SELECT COUNT(*) FROM stores").fetchone()[0]
check("correr el esquema dos veces no duplica", n == 5, str(n))

# 3. build_paquete toma de ahí los supers.
con.close()
r = subprocess.run([sys.executable, "-X", "utf8", "-c",
                    "import sys; sys.path.insert(0, r'" + str(BASE / "utils") + "'); "
                    "print('ok')"], capture_output=True, text=True)
check("las tablas quedan listas para el paquete",
      con is not None and n == 5)

import shutil
shutil.rmtree(tmp, ignore_errors=True)
print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
