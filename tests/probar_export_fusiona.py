"""Prueba del escenario REAL de Actions: base vacía + archivo del repo.

Sin este arreglo: el archivo salía con 1 fecha.
Con el arreglo: tiene que salir con 20 (las 19 del repo + hoy).
"""
import gzip
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


def leer(ruta):
    puntos = fechas = 0
    fs = set()
    with gzip.open(ruta, "rt", encoding="utf-8") as g:
        for l in g:
            d = json.loads(l)
            puntos += 1
            fs.add(d["d"])
    return puntos, sorted(fs)


# Un directorio de trabajo aislado, como el runner
tmp = Path(tempfile.mkdtemp())
(tmp / "db" / "history").mkdir(parents=True)
(tmp / "db" / "marketmax.db")
shutil.copy2(BASE / "db" / "history" / "price_history.jsonl.gz",
             tmp / "db" / "history" / "price_history.jsonl.gz")

p0, f0 = leer(tmp / "db" / "history" / "price_history.jsonl.gz")
print(f"archivo del repo: {p0:,} puntos, {len(f0)} fechas ({f0[0]}..{f0[-1]})")

# Base vacía con SOLO el día de hoy (como la deja load.py en el runner)
import sqlite3  # noqa: E402

con = sqlite3.connect(str(tmp / "db" / "marketmax.db"))
con.executescript("""
CREATE TABLE price_history (
  ean TEXT NOT NULL, date TEXT NOT NULL, store_id TEXT NOT NULL,
  price REAL, unit_price REAL, available INTEGER, base REAL, list REAL,
  PRIMARY KEY (ean, date, store_id));
""")
con.execute("""INSERT INTO price_history VALUES
  ('7793913013009','2026-12-13','coto',2790.0,NULL,1,NULL,NULL)""")
con.commit()
con.close()

# Correr el export sobre ese directorio
script = (BASE / "db" / "export_history.py").read_text(encoding="utf-8")
script = script.replace('BASE_DIR = Path(__file__).resolve().parent.parent',
                        f'BASE_DIR = Path(r"{tmp}")')
(tmp / "export.py").write_text(script, encoding="utf-8")
r = subprocess.run([sys.executable, "-X", "utf8", str(tmp / "export.py")],
                   capture_output=True, text=True)
print(r.stdout.strip())
if r.returncode != 0:
    print(r.stderr[-800:])

p1, f1 = leer(tmp / "db" / "history" / "price_history.jsonl.gz")
print(f"después del export: {p1:,} puntos, {len(f1)} fechas ({f1[0]}..{f1[-1]})")

check("NO borró el historial anterior", p1 >= p0, f"{p0} -> {p1}")
check("agregó la fecha de hoy", "2026-12-13" in f1, str(f1[-3:]))
check("conserva las 19 fechas viejas", len(f1) >= len(f0), f"{len(f0)} -> {len(f1)}")
check("el script no falla", r.returncode == 0, r.returncode)

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
