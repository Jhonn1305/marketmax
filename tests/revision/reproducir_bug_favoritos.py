# -*- coding: utf-8 -*-
r"""Reproducir el bug de favoritos: la UI manda solo {ean} y cae en 'General'."""
import shutil
import sqlite3
from pathlib import Path

BASE = Path("D:/Escritorio/MARKETMAX")
ORIGEN = BASE / "db" / "marketmax.db"
COPIA = BASE / "tests" / "revision" / "_prueba_favoritos.db"
shutil.copy(ORIGEN, COPIA)

con = sqlite3.connect(COPIA)
cur = con.cursor()

USER = 3
NOMBRE_UI = "Favoritos"     # lo que busca el inventario
DEFAULT_SERVER = "General"  # lo que pone server.js si no llega list_name

print("=== 1) ANTES ===")
for r in cur.execute("SELECT list_name, COUNT(*) FROM watchlist WHERE user_id=? "
                     "GROUP BY list_name", (USER,)):
    print(f"   {r[0]!r}: {r[1]}")

print()
print("=== 2) la UI agrega un favorito ===")
print("   index.html:1332  ->  JSON.stringify({ ean })   (SIN list_name)")
print("   server.js:687    ->  req.body.list_name || 'General'")
ean_nuevo = "7790045826200"   # ya existe en Favoritos; usar otro
ean_nuevo = "7790070507341"
# Simular: si llega sin list_name, el server usa 'General'
cur.execute(
    "INSERT INTO watchlist (user_id, ean, list_name, note, created_at) "
    "VALUES (?,?,?,?,datetime('now')) "
    "ON CONFLICT(user_id, list_name, ean) DO UPDATE SET note=excluded.note",
    (USER, ean_nuevo, DEFAULT_SERVER, None))
con.commit()

print()
print("=== 3) DESPUES ===")
for r in cur.execute("SELECT list_name, COUNT(*) FROM watchlist WHERE user_id=? "
                     "GROUP BY list_name", (USER,)):
    print(f"   {r[0]!r}: {r[1]}")

print()
print("=== 4) que ve el inventario ===")
print(f"   El botón dice: '{NOMBRE_UI}'")
print(f"   Los productos nuevos quedaron en: '{DEFAULT_SERVER}'")
n_fav = cur.execute("SELECT COUNT(*) FROM watchlist WHERE user_id=? AND list_name=?",
                    (USER, NOMBRE_UI)).fetchone()[0]
n_gen = cur.execute("SELECT COUNT(*) FROM watchlist WHERE user_id=? AND list_name=?",
                    (USER, DEFAULT_SERVER)).fetchone()[0]
print(f"   '{NOMBRE_UI}': {n_fav} productos")
print(f"   '{DEFAULT_SERVER}': {n_gen} productos  <- la lista 'General' que ves")
print()
print("   BUG CONFIRMADO: el favorito nuevo NO aparece en Favoritos,")
print("   aparece en una lista 'General' que el usuario no eligió.")

con.close()
COPIA.unlink()
print()
print("(base de prueba borrada)")
