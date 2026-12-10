# -*- coding: utf-8 -*-
r"""Migra los favoritos guardados en 'General' a 'Favoritos'.

El bug: la estrella mandaba solo {ean} y server.js caia en 'General'. Los
productos quedaban en una lista que el inventario no muestra ('Favoritos').
Con --aplicar los mueve. Sin el flag solo muestra que haria.
"""
import sqlite3
import sys
from datetime import datetime, timezone

DB = "D:/Escritorio/MARKETMAX/db/marketmax.db"
VIEJA = "General"
NUEVA = "Favoritos"


def main():
    aplicar = "--aplicar" in sys.argv
    con = sqlite3.connect(DB)
    cur = con.cursor()

    filas = cur.execute(
        "SELECT user_id, ean, note, created_at FROM watchlist WHERE list_name=?",
        (VIEJA,)).fetchall()

    print(f"Productos en la lista {VIEJA!r}: {len(filas)}")
    if not filas:
        print("Nada que migrar.")
        return 0

    for user_id, ean, note, creado in filas[:20]:
        print(f"   user={user_id} ean={ean} nota={note!r}")

    if not aplicar:
        print()
        print("PREVISUALIZACION: no se escribio nada. Usar --aplicar.")
        return 0

    movidos = 0
    for user_id, ean, note, creado in filas:
        # Si ya esta en Favoritos, se conserva su nota y se descarta el duplicado.
        ya = cur.execute(
            "SELECT 1 FROM watchlist WHERE user_id=? AND list_name=? AND ean=?",
            (user_id, NUEVA, ean)).fetchone()
        if not ya:
            cur.execute(
                "INSERT INTO watchlist (user_id, ean, list_name, note, created_at) "
                "VALUES (?,?,?,?,?)",
                (user_id, ean, NUEVA, note, creado))
        cur.execute(
            "DELETE FROM watchlist WHERE user_id=? AND list_name=? AND ean=?",
            (user_id, VIEJA, ean))
        movidos += 1

    con.commit()
    print()
    print(f"Movidos: {movidos}")
    for r in cur.execute("SELECT user_id, list_name, COUNT(*) FROM watchlist "
                         "GROUP BY user_id, list_name"):
        print(f"   user={r[0]} {r[1]!r}: {r[2]}")
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
