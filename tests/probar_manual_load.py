"""Prueba de fuego: correr load.py de verdad y ver que el manual sobreviva.

Se usa una COPIA de la base para no ensuciar la real. load.py lee el
db/marketmax.db de su carpeta, asi que se le apunta con MARKETMAX_DB.
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
DB_REAL = BASE / "db" / "marketmax.db"
DB_TMP = BASE / "db" / "_prueba_load.db"
PY = r"D:\Python\python.exe"
SERVIDOR = "http://127.0.0.1:3000"

OK = FAIL = 0


def chequear(nombre, cond, detalle=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK    {nombre}")
    else:
        FAIL += 1
        print(f"  FALLA {nombre}   {detalle}")


print("=== preparando copia de la base ===")
shutil.copy2(DB_REAL, DB_TMP)
print("  ", DB_TMP, f"{DB_TMP.stat().st_size/1e6:.1f} MB")

# 1) Meter un producto manual a mano en la copia (como lo haria el server).
con = sqlite3.connect(DB_TMP)
# La copia puede ser anterior a esta tabla: load.py la crea en su schema, pero
# aca se necesita ANTES (para cargar el manual de prueba).
con.executescript("""
CREATE TABLE IF NOT EXISTS manual_products (
    ean         TEXT NOT NULL,
    store_id    TEXT NOT NULL,
    owner_id    INTEGER NOT NULL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    PRIMARY KEY (ean, store_id, owner_id)
);
""")
# se usa un usuario real para que el owner_id sea valido
uid = con.execute("SELECT id FROM users ORDER BY id LIMIT 1").fetchone()[0]
ts = "2026-12-10T08:00:00+00:00"
EAN = "manual_7777"
con.execute("INSERT OR REPLACE INTO products (ean, name, brand, cats, updated_at, "
            "quarantine) VALUES (?, 'Producto Manual de Prueba', 'Marca X', '[]', ?, 0)",
            (EAN, ts))
con.execute("INSERT OR REPLACE INTO store_prices (ean, store_id, price, unit_price, "
            "link, available, updated_at) VALUES (?, 'coto', 1234.0, 1234.0, NULL, 1, ?)",
            (EAN, ts))
con.execute("INSERT OR REPLACE INTO manual_products (ean, store_id, owner_id, "
            "created_at, updated_at) VALUES (?, 'coto', ?, ?, ?)", (EAN, uid, ts, ts))
con.commit()
print(f"\n  producto manual {EAN} cargado en COTO a $1234")

antes = con.execute("SELECT available, price, quarantine FROM store_prices sp "
                    "JOIN products p ON p.ean = sp.ean "
                    "WHERE sp.ean = ? AND sp.store_id = 'coto'", (EAN,)).fetchone()
q_antes = con.execute("SELECT quarantine FROM products WHERE ean = ?", (EAN,)).fetchone()
con.close()
print(f"  antes de load.py: store_prices(available, price)={antes[:2]}  "
      f"quarantine={q_antes[0]}")

# 2) Correr load.py sobre la COPIA.
print("\n=== corriendo db/load.py sobre la copia ===")
entorno = dict(os.environ)
entorno["MARKETMAX_DB"] = str(DB_TMP)
t0 = time.time()
r = subprocess.run([PY, "-X", "utf8", "-u", str(BASE / "db" / "load.py")],
                   cwd=str(BASE), capture_output=True, text=True,
                   encoding="utf-8", errors="replace", env=entorno, timeout=900)
print(f"  codigo {r.returncode} en {time.time()-t0:.0f}s")
salida = (r.stdout or "") + (r.stderr or "")
for ln in salida.splitlines():
    if "MANUAL" in ln or "AVISO" in ln or "ERROR" in ln or "Traceback" in ln:
        print("   ", ln)
if r.returncode != 0:
    print("\n  ... ultimas lineas ...")
    for ln in salida.splitlines()[-25:]:
        print("   ", ln)

# 3) Ver si el manual sobrevivio.
con = sqlite3.connect(DB_TMP)
despues = con.execute("SELECT available, price FROM store_prices "
                      "WHERE ean = ? AND store_id = 'coto'", (EAN,)).fetchone()
q_despues = con.execute("SELECT quarantine FROM products WHERE ean = ?",
                        (EAN,)).fetchone()
sigue_marca = con.execute("SELECT COUNT(*) FROM manual_products WHERE ean = ?",
                          (EAN,)).fetchone()[0]
con.close()

print(f"\n  despues de load.py: store_prices(available, price)={despues}  "
      f"quarantine={q_despues[0] if q_despues else 'BORRADO'}  marca={sigue_marca}")

print("\n=== resultado ===")
chequear("el producto manual SIGUE con stock",
         despues is not None and despues[0] == 1, str(despues))
chequear("conserva su precio", despues is not None and despues[1] == 1234.0, str(despues))
chequear("NO quedo en cuarentena",
         q_despues is not None and q_despues[0] == 0,
         str(q_despues[0] if q_despues else "BORRADO"))
chequear("su marca en manual_products sigue", sigue_marca == 1, str(sigue_marca))

DB_TMP.unlink(missing_ok=True)
for suf in ("-wal", "-shm"):
    Path(str(DB_TMP) + suf).unlink(missing_ok=True)
print("\n(copia de prueba borrada)")

print(f"\nRESULTADO: {OK} OK, {FAIL} fallas")
sys.exit(1 if FAIL else 0)
