"""Test completo de la recuperación: quita 3 fideos del JSONL y corre load.py."""
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
JSONL = BASE / "VEA" / "vea_catalogo_v4.jsonl"
BACKUP = BASE / "VEA" / "vea_catalogo_v4.jsonl.recovery_test"
DB = BASE / "db" / "marketmax.db"

EANS = {"7798141970346": "Spaghetti", "7798141970353": "Tallarin", "7798141970360": "Mostachol"}

# 1. Backup
shutil.copyfile(JSONL, BACKUP)
print("backup del JSONL:", BACKUP.name)

# 2. Quitar los 3 del JSONL
lineas = []
quitados = 0
with open(JSONL, encoding="utf-8") as f:
    for line in f:
        d = json.loads(line)
        if d.get("ean") in EANS:
            quitados += 1
            continue
        lineas.append(d)
with open(JSONL, "w", encoding="utf-8") as f:
    for d in lineas:
        f.write(json.dumps(d, ensure_ascii=False) + "\n")
print(f"quitados del JSONL: {quitados}  (quedan {len(lineas)} lineas)")

# 3. Forzar precio incorrecto en la base
con = sqlite3.connect(DB)
for ean in EANS:
    con.execute(
        "UPDATE products SET vea_price = 1000.0, vea_unit_price = 1000.0, "
        "vea_available = 1, quarantine = 0, quarantine_reason = NULL WHERE ean = ?",
        (ean,),
    )
con.commit()
print("\nantes de load.py:")
for ean, nom in EANS.items():
    r = con.execute("SELECT vea_price, quarantine, quarantine_reason FROM products WHERE ean=?", (ean,)).fetchone()
    print(f"  {nom:<10} {r}")
con.close()

# 4. Correr load.py
print("\n=== load.py ===")
r = subprocess.run([sys.executable, str(BASE / "db" / "load.py")], capture_output=True, text=True,
                   env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
print(r.stdout.strip())
if r.returncode != 0:
    print("STDERR:", r.stderr)
    shutil.copyfile(BACKUP, JSONL)
    sys.exit(1)

# 5. Verificar
con = sqlite3.connect(DB)
print("\ndespues de load.py:")
ok = True
for ean, nom in EANS.items():
    r = con.execute("SELECT vea_price, vea_available, quarantine, quarantine_reason FROM products WHERE ean=?", (ean,)).fetchone()
    marca = "OK" if r and r[0] == 990.0 else "FALLA"
    if r is None or r[0] != 990.0:
        ok = False
    print(f"  {nom:<10} {str(r):<58} {marca}")
con.close()

# 6. Restaurar JSONL
shutil.copyfile(BACKUP, JSONL)
BACKUP.unlink()
print("\nJSONL restaurado.")

# 7. Recargar para dejar la base consistente
subprocess.run([sys.executable, str(BASE / "db" / "load.py")], capture_output=True, text=True,
               env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
print("base recargada con el JSONL completo.")
print("\nRESULTADO:", "PASA" if ok else "FALLA")
