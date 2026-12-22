"""Simula un runner de GitHub Actions: sin config.txt, con secretos en el entorno.

Es la prueba que faltaba: en la PC funciona porque hay config.txt; en Actions
ese archivo NO existe (esta en .gitignore) y lo tiene que escribir
`preparar_entorno.py` desde los secretos. Si eso no anda, el paso de Telegram
sale "[SALTEADO]" todos los días y nadie se entera.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
PY = sys.executable
fallas = 0


def check(nombre, cond, detalle=""):
    global fallas
    if cond:
        print(f"  OK    {nombre}")
    else:
        fallas += 1
        print(f"  FALLA {nombre}   {detalle}")


# Credenciales reales de config.txt (no se imprimen).
cfg = {}
for linea in (BASE / "config.txt").read_text(encoding="utf-8").splitlines():
    if "=" in linea and not linea.startswith("#"):
        k, v = linea.split("=", 1)
        cfg[k.strip()] = v.strip()

# Un directorio temporal que imita el runner: el repo SIN config.txt.
tmp = Path(tempfile.mkdtemp(prefix="mm_runner_"))
print(f"=== runner simulado: {tmp} ===")
(tmp / "utils").mkdir()
(tmp / "logs").mkdir()
shutil.copy2(BASE / "utils" / "preparar_entorno.py", tmp / "utils")
shutil.copy2(BASE / "utils" / "enviar_telegram.py", tmp / "utils")
# La base no viaja: se copia una vacía con las tablas, como en el runner.
import sqlite3
con = sqlite3.connect(str(tmp / "db.sqlite"))
con.executescript("""
CREATE TABLE alertas_enviadas (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
  ean TEXT, store_id TEXT, precio REAL, agua_en TEXT NOT NULL);
CREATE TABLE products (ean TEXT PRIMARY KEY, name TEXT);
CREATE TABLE stores (id TEXT PRIMARY KEY, nombre TEXT);
CREATE TABLE alertas_pendientes (user_id INTEGER, ean TEXT, store_id TEXT,
  motivo TEXT, precio REAL, precio_antes REAL, pct REAL, etiqueta TEXT, updated_at TEXT);
CREATE TABLE notificaciones (user_id INTEGER, ean TEXT, activo INTEGER DEFAULT 1);
""")
con.commit()
con.close()
(tmp / "db").mkdir()
shutil.move(str(tmp / "db.sqlite"), str(tmp / "db" / "marketmax.db"))

check("el runner NO tiene config.txt al empezar",
      not (tmp / "config.txt").exists())

print("\n=== preparar_entorno con los secretos ===")
env = dict(os.environ)
env.update({
    "TELEGRAM_TOKEN": cfg["TELEGRAM_TOKEN"],
    "TELEGRAM_CHAT_ID": cfg["TELEGRAM_CHAT_ID"],
    "TELEGRAM_BOT": cfg.get("TELEGRAM_BOT", ""),
})
r = subprocess.run([PY, "-X", "utf8", str(tmp / "utils" / "preparar_entorno.py")],
                   cwd=str(tmp), env=env, capture_output=True, text=True)
print("   " + (r.stdout or "").strip().replace("\n", "\n   "))
check("preparar_entorno no falla", r.returncode == 0, r.stderr[-400:])
check("escribió config.txt", (tmp / "config.txt").exists())

print("\n=== enviar_telegram en el runner (simulado, sin mandar) ===")
r = subprocess.run([PY, "-X", "utf8", str(tmp / "utils" / "enviar_telegram.py"),
                    "--simular"], cwd=str(tmp), env=env,
                   capture_output=True, text=True)
print("   " + (r.stdout or "").strip().replace("\n", "\n   "))
check("no dice SALTEADO", "SALTEADO" not in (r.stdout or ""), r.stdout)
check("arma el mensaje de nada nuevo", "Nada nuevo hoy" in (r.stdout or ""), r.stdout)
check("sale con 0", r.returncode == 0, r.stderr[-300:])

print("\n=== sin secretos: sale 0 y avisa, no rompe la corrida ===")
env2 = {k: v for k, v in os.environ.items() if not k.startswith("TELEGRAM_")}
tmp2 = Path(tempfile.mkdtemp(prefix="mm_runner2_"))
(tmp2 / "utils").mkdir()
shutil.copy2(BASE / "utils" / "enviar_telegram.py", tmp2 / "utils")
shutil.copytree(tmp / "db", tmp2 / "db")
r = subprocess.run([PY, "-X", "utf8", str(tmp2 / "utils" / "enviar_telegram.py")],
                   cwd=str(tmp2), env=env2, capture_output=True, text=True)
print("   " + (r.stdout or "").strip())
check("dice SALTEADO sin credenciales", "SALTEADO" in (r.stdout or ""), r.stdout)
check("sale con 0 (no pinta la corrida de rojo)", r.returncode == 0, str(r.returncode))

print("\n=== con avisos: manda el detalle ===")
con = sqlite3.connect(str(tmp / "db" / "marketmax.db"))
con.execute("INSERT INTO products VALUES ('7790001','Yerba Playadito 1kg')")
con.execute("INSERT INTO stores VALUES ('coto','COTO')")
con.execute("INSERT INTO alertas_enviadas (user_id,ean,store_id,precio,agua_en) "
            "VALUES (1,'7790001','coto',800,'2026-12-10')")
con.execute("INSERT INTO alertas_pendientes VALUES "
            "(1,'7790001','coto','baja',800,1000,20.0,'', '2026-12-10')")
con.commit()
con.close()
r = subprocess.run([PY, "-X", "utf8", str(tmp / "utils" / "enviar_telegram.py"),
                    "--simular", "--fecha", "2026-12-10"], cwd=str(tmp), env=env,
                   capture_output=True, text=True)
print("   " + (r.stdout or "").strip().replace("\n", "\n   "))
check("muestra la baja", "Bajaron de precio" in (r.stdout or ""), r.stdout)
check("NO dice nada nuevo", "Nada nuevo" not in (r.stdout or ""))

shutil.rmtree(tmp, ignore_errors=True)
shutil.rmtree(tmp2, ignore_errors=True)
print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
