# -*- coding: utf-8 -*-
r"""Probar el endpoint real: un POST sin list_name debe ir a 'Favoritos'.

Se crea un usuario de prueba para no tocar los reales.
"""
import json
import sqlite3
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:3000"
DB = "D:/Escritorio/MARKETMAX/db/marketmax.db"
USUARIO = f"pruebafav{int(time.time()) % 100000}"


def post(ruta, datos, token=None):
    h = {"Content-Type": "application/json"}
    if token:
        h["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + ruta, data=json.dumps(datos).encode(),
                                 headers=h, method="POST")
    try:
        r = urllib.request.urlopen(req, timeout=20)
        return r.getcode(), json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:300]


def get(ruta, token, metodo="GET"):
    req = urllib.request.Request(BASE + ruta, method=metodo, headers={
        "Authorization": "Bearer " + token})
    try:
        r = urllib.request.urlopen(req, timeout=20)
        return r.getcode(), json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:300]


print(f"usuario de prueba: {USUARIO}")
st, d = post("/api/register", {"username": USUARIO, "password": "prueba123"})
print(f"   registro: {st} {str(d)[:120]}")
if st not in (200, 201):
    st, d = post("/api/login", {"username": USUARIO, "password": "prueba123"})
    print(f"   login: {st} {str(d)[:120]}")

tok = d.get("token") if isinstance(d, dict) else None
if not tok:
    print("   no se obtuvo token, abortando")
    raise SystemExit(1)

EAN = "7790045826200"
print()
print("=== POST SIN list_name (el caso que fallaba) ===")
st, d = post("/api/watchlist", {"ean": EAN}, tok)
print(f"   respuesta: {st} {d}")

st, lista = get("/api/watchlist", tok)
print(f"   watchlist: {st}")
for r in (lista if isinstance(lista, list) else []):
    print(f"      ean={r.get('ean')} lista={r.get('list_name')!r}")

listas = {r.get("list_name") for r in (lista or [])}
print()
if "Favoritos" in listas and "General" not in listas:
    print("   OK: cayo en 'Favoritos' (el bug esta corregido)")
elif "General" in listas:
    print("   FALLA: cayo en 'General' (el bug sigue)")
else:
    print(f"   listas encontradas: {listas}")

print()
print("=== limpieza ===")
con = sqlite3.connect(DB)
cur = con.cursor()
uid = cur.execute("SELECT id FROM users WHERE username=?", (USUARIO,)).fetchone()
if uid:
    cur.execute("DELETE FROM watchlist WHERE user_id=?", (uid[0],))
    cur.execute("DELETE FROM sessions WHERE user_id=?", (uid[0],))
    cur.execute("DELETE FROM users WHERE id=?", (uid[0],))
    con.commit()
    print(f"   usuario {USUARIO} borrado")
con.close()
