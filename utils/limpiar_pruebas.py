"""Borra SOLO los usuarios de prueba que dejaron las suites de esta sesion.

Los nombres son `sw#####`, `diag#####`, `n######`, `d#####`, `c#####`,
`pruebagestionar######`, `prueba_tabs_*`.

NO toca `raderlycampos`, `juanserra` ni nadie del grupo 1 (la casa).
Imprime que va a borrar y no borra nada si no se le pasa --si.
"""
import re
import sqlite3
import sys
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "db" / "marketmax.db"

PATRONES = [
    re.compile(r"^sw\d{6}$"),
    re.compile(r"^diag\d+$"),
    re.compile(r"^n\d{6}$"),
    re.compile(r"^d\d{6}$"),
    re.compile(r"^c\d{6}$"),
    re.compile(r"^cap_\d+$"),
    re.compile(r"^dbg_\d+$"),
    re.compile(r"^x\d{9,}$"),
    re.compile(r"^pruebagestionar\d+$"),
    re.compile(r"^prueba_tabs_\d+$"),
]
PROTEGIDOS = {"raderlycampos", "juanserra"}

hacer = "--si" in sys.argv
con = sqlite3.connect(str(DB))
con.execute("PRAGMA foreign_keys = OFF")

todos = con.execute("SELECT id, username, grupo_id FROM users").fetchall()
objetivo = [(i, u) for (i, u, g) in todos
            if (u not in PROTEGIDOS and (g is None) and
                any(p.match(u) for p in PATRONES))]

print(f"usuarios en la base: {len(todos)}")
print(f"a borrar ({len(objetivo)}):")
for i, u in objetivo:
    print(f"   {i:4d}  {u}")

# OJO: no se corta si no hay usuarios de prueba. Los locales huérfanos en
# `stores` (id `loc_...` que ya no está en `locations`) existen aparte: quedan
# de una prueba que borró el local sin borrar la tienda. Ese caso NO es raro —
# pasó el 13/12 y el paquete los arrastraba— y antes este script decía "nada
# que borrar" y salía sin tocarlos. Se sigue: los locales se limpian igual.
if not objetivo:
    print("ningún usuario de prueba")
    if not hacer:
        print("(dry-run: pasá --si para borrar de verdad)")
        sys.exit(0)
else:
    if not hacer:
        print("\n(dry-run: pasá --si para borrar de verdad)")
        sys.exit(0)
    ids = [i for i, _ in objetivo]
    marcas = ",".join("?" * len(ids))
    con.execute(f"DELETE FROM manual_products WHERE owner_id IN ({marcas})", ids)
    con.execute(f"DELETE FROM locations WHERE owner_id IN ({marcas})", ids)
    con.execute(f"DELETE FROM manual_config WHERE owner_id IN ({marcas})", ids)
    con.execute(f"DELETE FROM watchlist WHERE user_id IN ({marcas})", ids)
    con.execute(f"DELETE FROM notificaciones WHERE user_id IN ({marcas})", ids)
    con.execute(f"DELETE FROM alertas_pendientes WHERE user_id IN ({marcas})", ids)
    con.execute(f"DELETE FROM alertas_enviadas WHERE user_id IN ({marcas})", ids)
    # cart_items cuelga de cart_purchases (purchase_id), no del usuario.
    compras = [r[0] for r in con.execute(
        f"SELECT id FROM cart_purchases WHERE user_id IN ({marcas})", ids)]
    for cid in compras:
        con.execute("DELETE FROM cart_items WHERE purchase_id = ?", (cid,))
    con.execute(f"DELETE FROM cart_purchases WHERE user_id IN ({marcas})", ids)
    con.execute(f"DELETE FROM sessions WHERE user_id IN ({marcas})", ids)
    con.execute(f"DELETE FROM users WHERE id IN ({marcas})", ids)

# Las tiendas de locales que ya no existen y sus precios.
#
# Se cuentan ANTES de borrar: si no hay usuarios de prueba, `ids` esta vacio y
# el resumen de abajo reventaria con UnboundLocalError (lo vio la prueba del
# 13/12 cuando paso a seguir sin usuarios).
n_usuarios = len(objetivo) if objetivo else 0
huerfanas = [r[0] for r in con.execute(
    "SELECT id FROM stores WHERE id LIKE 'loc\\_%' ESCAPE '\\'")]
matadas = 0
for sid in huerfanas:
    if con.execute("SELECT 1 FROM locations WHERE id = ?", (sid,)).fetchone():
        continue
    con.execute("DELETE FROM store_prices WHERE store_id = ?", (sid,))
    con.execute("DELETE FROM price_history WHERE store_id = ?", (sid,))
    con.execute("DELETE FROM stores WHERE id = ?", (sid,))
    matadas += 1

# Productos manuales que ya no pertenecen a nadie.
sueltos = con.execute("""
    SELECT DISTINCT p.ean FROM products p
    WHERE p.ean LIKE 'manual\\_%' ESCAPE '\\'
      AND NOT EXISTS (SELECT 1 FROM manual_products m WHERE m.ean = p.ean)
""").fetchall()
for (ean,) in sueltos:
    con.execute("DELETE FROM store_prices WHERE ean = ?", (ean,))
    con.execute("DELETE FROM price_history WHERE ean = ?", (ean,))
    con.execute("DELETE FROM products WHERE ean = ?", (ean,))

con.commit()

print(f"\nborrados {n_usuarios} usuarios, {matadas} locales huérfanos, "
      f"{len(sueltos)} productos sueltos")
print("quedan:")
for r in con.execute("SELECT id, username FROM users ORDER BY id"):
    print(f"   {r[0]:4d}  {r[1]}")
con.close()
