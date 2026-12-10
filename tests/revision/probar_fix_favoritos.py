# -*- coding: utf-8 -*-
r"""Probar el flujo CORREGIDO: POST con list_name y DELETE con query."""
import sqlite3
import json
import urllib.parse

# Simular lo que hace server.js con cada peticion.
def post_watchlist(cur, user_id, body):
    ean = str(body.get("ean") or "").strip()
    list_name = str(body.get("list_name") or "General").strip() or "General"
    nota = body.get("note")
    cur.execute(
        "INSERT INTO watchlist (user_id, ean, list_name, note, created_at) "
        "VALUES (?,?,?,?,datetime('now')) "
        "ON CONFLICT(user_id, list_name, ean) DO UPDATE SET note=excluded.note",
        (user_id, ean, list_name, nota))


def delete_watchlist(cur, user_id, ean, list_name=None):
    if list_name:
        cur.execute("DELETE FROM watchlist WHERE user_id=? AND ean=? AND list_name=?",
                    (user_id, ean, list_name))
    else:
        cur.execute("DELETE FROM watchlist WHERE user_id=? AND ean=?", (user_id, ean))


FALLOS = []


def comprobar(cond, msg):
    print(f"   [{'OK ' if cond else 'FALLA'}] {msg}")
    if not cond:
        FALLOS.append(msg)


print("=== A) ANTES del arreglo: la UI mandaba solo {ean} ===")
con = sqlite3.connect(":memory:")
cur = con.cursor()
cur.execute("""CREATE TABLE watchlist (user_id INT, ean TEXT, list_name TEXT,
               note TEXT, created_at TEXT, PRIMARY KEY (user_id, list_name, ean))""")
cur.execute("INSERT INTO watchlist VALUES (3,'111','Favoritos',NULL,'x')")
post_watchlist(cur, 3, {"ean": "222"})            # UI vieja
n_fav = cur.execute("SELECT COUNT(*) FROM watchlist WHERE list_name='Favoritos'").fetchone()[0]
n_gen = cur.execute("SELECT COUNT(*) FROM watchlist WHERE list_name='General'").fetchone()[0]
comprobar(n_fav == 1, f"Favoritos tiene {n_fav} (el nuevo NO entro)")
comprobar(n_gen == 1, f"General tiene {n_gen} (ahi fue a parar el nuevo)")
con.close()

print()
print("=== B) DESPUES del arreglo: la UI manda {ean, list_name} ===")
con = sqlite3.connect(":memory:")
cur = con.cursor()
cur.execute("""CREATE TABLE watchlist (user_id INT, ean TEXT, list_name TEXT,
               note TEXT, created_at TEXT, PRIMARY KEY (user_id, list_name, ean))""")
cur.execute("INSERT INTO watchlist VALUES (3,'111','Favoritos',NULL,'x')")
post_watchlist(cur, 3, {"ean": "222", "list_name": "Favoritos"})   # UI nueva
n_fav = cur.execute("SELECT COUNT(*) FROM watchlist WHERE list_name='Favoritos'").fetchone()[0]
n_gen = cur.execute("SELECT COUNT(*) FROM watchlist WHERE list_name='General'").fetchone()[0]
comprobar(n_fav == 2, f"Favoritos tiene {n_fav} (el nuevo SI entro)")
comprobar(n_gen == 0, f"General tiene {n_gen} (nada suelto)")

print()
print("=== C) sacar el favorito NO borra la misma EAN de otra lista ===")
post_watchlist(cur, 3, {"ean": "222", "list_name": "Mi lista"})
delete_watchlist(cur, 3, "222", "Favoritos")      # se saca de Favoritos
en_fav = cur.execute("SELECT 1 FROM watchlist WHERE ean='222' AND list_name='Favoritos'").fetchone()
en_mia = cur.execute("SELECT 1 FROM watchlist WHERE ean='222' AND list_name='Mi lista'").fetchone()
comprobar(en_fav is None, "ya no esta en Favoritos")
comprobar(en_mia is not None, "sigue en 'Mi lista' (no se borro de mas)")

print()
print("=== D) agregar dos veces el mismo no duplica ===")
post_watchlist(cur, 3, {"ean": "222", "list_name": "Favoritos"})
post_watchlist(cur, 3, {"ean": "222", "list_name": "Favoritos"})
n = cur.execute("SELECT COUNT(*) FROM watchlist WHERE ean='222' AND list_name='Favoritos'").fetchone()[0]
comprobar(n == 1, f"una sola fila en Favoritos (hay {n})")
con.close()

print()
if FALLOS:
    print(f"FALLARON {len(FALLOS)} comprobaciones")
    for f in FALLOS:
        print(f"   - {f}")
else:
    print("TODAS LAS COMPROBACIONES PASARON")
