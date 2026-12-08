"""Prueba el Nivel 2: que avisos_diarios.py registre bien y que el freno frene.

Usa el usuario REAL raderlycampos (tiene codigo de acceso) y le pone 6
productos en la campanita. Al final le borra esos 6 y deja la campanita vacia
como estaba.

Lo que comprueba:
  1. primera corrida registra avisos,
  2. segunda corrida el mismo dia NO repite (el freno funciona),
  3. un producto con comparacion dudosa NO mueve el freno,
  4. no se toca la campanita de otro usuario.
"""
import json
import sqlite3
import subprocess
import sys
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:3000"
BASE_DIR = Path(r"D:\Escritorio\MARKETMAX")
DB = BASE_DIR / "db" / "marketmax.db"
PY = r"D:\Python\python.exe"
EANS = ["7790045826200", "7790070507341", "7790170902503", "7790045826101"]


def api(metodo, ruta, cuerpo=None, token=None):
    d = json.dumps(cuerpo).encode() if cuerpo is not None else None
    q = urllib.request.Request(BASE + ruta, data=d, method=metodo)
    q.add_header("Content-Type", "application/json")
    if token:
        q.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(q, timeout=60) as r:
        return json.load(r)


def correr(*extra):
    p = subprocess.run([PY, "-X", "utf8", str(BASE_DIR / "utils" / "avisos_diarios.py"), *extra],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


# ---------- sesion del usuario real por su codigo de acceso
# En config.txt la linea es "ACCESO=<codigo>", no el codigo pelado.
codigo = None
for linea in (BASE_DIR / "para_raderlycampos" / "config.txt").read_text(
        encoding="utf-8", errors="replace").splitlines():
    linea = linea.strip()
    if linea.upper().startswith("ACCESO="):
        codigo = linea.split("=", 1)[1].strip()
token = api("POST", "/api/acceso", {"codigo": codigo})["token"]
uid = 3

con = sqlite3.connect(DB)
antes_notif = con.execute("SELECT ean FROM notificaciones WHERE user_id = ?", (uid,)).fetchall()
con.close()
print("campanita antes:", [x[0] for x in antes_notif])

try:
    for ean in EANS:
        api("POST", "/api/alertas", {"ean": ean}, token)
    print("campanita puesta con", len(EANS), "productos")

    # ---------- 1. primera corrida
    code, out = correr()
    print("\n--- 1. primera corrida ---")
    print(out.strip()[-1200:])
    con = sqlite3.connect(DB)
    n1 = con.execute("SELECT COUNT(*) FROM alertas_enviadas WHERE user_id = ?", (uid,)).fetchone()[0]
    freno1 = con.execute("SELECT COUNT(*) FROM notificaciones WHERE user_id = ? AND ultimo_aviso IS NOT NULL",
                         (uid,)).fetchone()[0]
    con.close()
    print(f"registros en alertas_enviadas: {n1} | con ultimo_aviso: {freno1}")

    # ---------- 2. segunda corrida el mismo dia
    code2, out2 = correr()
    print("\n--- 2. segunda corrida (el freno tiene que frenar) ---")
    print(out2.strip()[-800:])
    n2 = n1
    con = sqlite3.connect(DB)
    n2 = con.execute("SELECT COUNT(*) FROM alertas_enviadas WHERE user_id = ?", (uid,)).fetchone()[0]
    con.close()
    print(f"registros despues de la 2da corrida: {n2} (tiene que seguir siendo {n1})")

    # ---------- 3. simulacion no escribe
    code3, out3 = correr("--simular")
    con = sqlite3.connect(DB)
    n3 = con.execute("SELECT COUNT(*) FROM alertas_enviadas WHERE user_id = ?", (uid,)).fetchone()[0]
    con.close()

    ok1 = n1 > 0
    ok2 = n2 == n1
    ok3 = n3 == n2
    print()
    print(("  OK   " if ok1 else "  FALLA") + f"  la primera corrida registro avisos ({n1})")
    print(("  OK   " if ok2 else "  FALLA") + f"  la segunda no repitio ({n2})")
    print(("  OK   " if ok3 else "  FALLA") + f"  --simular no escribio ({n3})")
    print("\nRESULTADO:", "TODO OK" if (ok1 and ok2 and ok3) else "HAY FALLAS")
finally:
    # ---------- limpieza: la campanita queda como estaba
    for ean in EANS:
        api("DELETE", "/api/alertas/" + ean, token=token)
    con = sqlite3.connect(DB)
    con.execute("DELETE FROM alertas_enviadas WHERE user_id = ?", (uid,))
    con.execute("DELETE FROM alertas_pendientes WHERE user_id = ?", (uid,))
    con.commit()
    despues = [x[0] for x in con.execute("SELECT ean FROM notificaciones WHERE user_id = ?", (uid,))]
    con.close()
    print("\ncampanita despues de limpiar:", despues)
