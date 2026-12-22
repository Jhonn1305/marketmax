"""Migra la lista de favoritos de 'General' a 'Favoritos'.

La pestaña Inventario muestra como lista "Favoritos" (que es lo que el usuario
ve en la app). Si la base tiene la lista vieja "General", los favoritos
existian pero la pestaña mostraba una lista vacia.

Uso:
  python utils/renombrar_lista_favoritos.py            (simula)
  python utils/renombrar_lista_favoritos.py --aplicar  (hace el cambio)
"""
import argparse
import sqlite3
import sys

DB = r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db"
VIEJA, NUEVA = "General", "Favoritos"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args()

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    print("listas actuales:")
    for r in con.execute(
            "SELECT user_id, list_name, COUNT(*) n FROM watchlist GROUP BY user_id, list_name"):
        print(f"  usuario {r['user_id']}: {r['list_name']!r} -> {r['n']} producto(s)")

    filas = con.execute(
        "SELECT user_id, ean FROM watchlist WHERE list_name = ?", (VIEJA,)).fetchall()
    if not filas:
        print(f"\nNo hay ninguna fila en la lista {VIEJA!r}. Nada que hacer.")
        con.close()
        return 0

    print(f"\n{len(filas)} fila(s) pasarian de {VIEJA!r} a {NUEVA!r}.")
    if not a.aplicar:
        print("(simulacion) no se escribio nada. Agregá --aplicar.")
        con.close()
        return 0

    # Si el usuario YA tenia una fila en 'Favoritos' con el mismo EAN, el
    # UPDATE chocaria con la clave primaria: se borra la vieja primero.
    choques = con.execute("""
        SELECT g.user_id, g.ean FROM watchlist g
        JOIN watchlist f ON f.user_id = g.user_id AND f.ean = g.ean AND f.list_name = ?
        WHERE g.list_name = ?
    """, (NUEVA, VIEJA)).fetchall()
    for c in choques:
        con.execute("DELETE FROM watchlist WHERE user_id = ? AND ean = ? AND list_name = ?",
                    (c["user_id"], c["ean"], VIEJA))
    n = con.execute("UPDATE watchlist SET list_name = ? WHERE list_name = ?",
                    (NUEVA, VIEJA)).rowcount
    con.commit()
    print(f"actualizadas {n} fila(s); {len(choques)} eran duplicados y se descartaron.")

    print("\ndespues:")
    for r in con.execute(
            "SELECT user_id, list_name, COUNT(*) n FROM watchlist GROUP BY user_id, list_name"):
        print(f"  usuario {r['user_id']}: {r['list_name']!r} -> {r['n']} producto(s)")
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
