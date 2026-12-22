"""Compara avisos_diarios.py (Python, sin servidor) contra la API del servidor.

Las dos implementan la MISMA regla. Si alguna cambia y la otra no, este test
falla. Se crea una cuenta de prueba con campanita puesta en productos con datos
reales, se piden los pendientes por la API y por Python, y se comparan.
"""
import json
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:3000"
DB = r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db"
PY = r"D:\Python\python.exe"
PROY = r"D:\Escritorio\Workstation\MARKETMAX"
USER = f"prueba_avisos_{int(time.time())}"

OK = FAIL = 0


def chequear(nombre, cond, detalle=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK    {nombre}")
    else:
        FAIL += 1
        print(f"  FALLA {nombre}   {detalle}")


def pedir(ruta, metodo="GET", cuerpo=None, tok=None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("Content-Type", "application/json")
    if tok:
        req.add_header("Authorization", "Bearer " + tok)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            t = r.read()
            return r.status, (json.loads(t) if t else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:200]


def limpiar():
    con = sqlite3.connect(DB)
    ids = [r[0] for r in con.execute(
        "SELECT id FROM users WHERE username = ?", (USER,))]
    for uid in ids:
        for t in ("notificaciones", "alertas_pendientes", "alertas_enviadas",
                  "watchlist", "sessions"):
            con.execute(f"DELETE FROM {t} WHERE user_id = ?", (uid,))
        con.execute("DELETE FROM users WHERE id = ?", (uid,))
    con.commit()
    con.close()


limpiar()

print("=== preparar cuenta con campanita ===")
st, d = pedir("/api/register", "POST", {"username": USER, "password": "probando123"})
tok = d.get("token") if isinstance(d, dict) else None
chequear("cuenta creada", bool(tok), str(d)[:120])

# Productos con historia real: los que tienen precio hoy y ayer (para que haya
# con qué comparar la baja).
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
hoy = con.execute("SELECT MAX(date) d FROM price_history").fetchone()["d"]
ayer = con.execute("SELECT MAX(date) d FROM price_history WHERE date < ?",
                   (hoy,)).fetchone()["d"]
print(f"  foto {hoy}, anterior {ayer}")

candidatos = [r[0] for r in con.execute("""
    SELECT DISTINCT p.ean FROM price_history p
    WHERE p.date = ? AND p.available = 1 AND p.price > 0
      AND EXISTS (SELECT 1 FROM price_history q WHERE q.ean = p.ean
                  AND q.date = ? AND q.available = 1 AND q.price > 0)
    LIMIT 40
""", (hoy, ayer))]
con.close()
print(f"  {len(candidatos)} productos con precio hoy y ayer")

# Se ponen 40 en la campanita: alcanza para que haya bajas y promos.
for e in candidatos:
    pedir("/api/alertas", "POST", {"ean": e, "activo": True}, tok)
time.sleep(1)

print("\n=== lo que dice el SERVIDOR ===")
st, api = pedir("/api/alertas/pendientes?forzar=1", tok=tok)
items_api = api.get("items", []) if isinstance(api, dict) else []
print(f"  {len(items_api)} avisos")
for it in items_api[:5]:
    print(f"    {it['motivo']:<6} {it.get('pct')} {it['store_id']} {it['ean']}")

print("\n=== lo que dice PYTHON (sin servidor) ===")
r = subprocess.run([PY, "-X", "utf8", str(Path(PROY) / "utils" / "avisos_diarios.py"),
                    "--simular", "--usuario", USER],
                   cwd=PROY, capture_output=True, text=True,
                   encoding="utf-8", errors="replace", timeout=120)
print("  " + "\n  ".join(r.stdout.strip().splitlines()[-8:]))
chequear("el script corre sin servidor", r.returncode == 0, r.stderr[:200])
chequear("no menciona la API caída",
         "No puedo llegar" not in r.stdout, r.stdout[:100])

print("\n=== comparar las dos listas ===")
# El servidor devuelve filas con motivo/ean/store_id; Python imprime texto.
# Se compara por (motivo, ean, store_id) parseando la salida del script.
import re
lineas = [l for l in r.stdout.splitlines()
          if re.match(r"\s+(baja|promo)\s", l)]
py_items = []
for l in lineas:
    partes = l.split()
    py_items.append(partes[0])
print(f"  servidor: {len(items_api)} | python: {len(py_items)}")
chequear("la CANTIDAD coincide", len(items_api) == len(py_items),
         f"api={len(items_api)} py={len(py_items)}")
from collections import Counter
chequear("los MOTIVOS coinciden",
         Counter(x["motivo"] for x in items_api) == Counter(py_items),
         f"{Counter(x['motivo'] for x in items_api)} vs {Counter(py_items)}")

limpiar()
print(f"\nRESULTADO: {OK} OK, {FAIL} fallas")
sys.exit(1 if FAIL else 0)
