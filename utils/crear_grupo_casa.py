"""Deriva los usuarios sin grupo a un grupo unico de la casa.

Uso:
  python utils/crear_grupo_casa.py --nombre "Casa"

Por defecto solo MUESTRA lo que haria. Con --aplicar lo escribe.

Es idempotente: si ya estan todos en un grupo, no hace nada.
"""
import argparse
import sqlite3
import sys
from datetime import datetime, timezone

DB = r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nombre", default="Casa")
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args()

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row

    cols = [c[1] for c in con.execute("PRAGMA table_info(users)")]
    if "grupo_id" not in cols:
        print("ERROR: falta users.grupo_id. Reinicia el server una vez "
              "(lo crea la migracion) y volve a correr esto.")
        return 1

    users = con.execute("SELECT id, username, grupo_id FROM users ORDER BY id").fetchall()
    print("usuarios:")
    for u in users:
        print(f"  {u['id']:>3}  {u['username']:<20} grupo={u['grupo_id']}")

    sin = [u for u in users if u["grupo_id"] is None]
    con_grupo = [u for u in users if u["grupo_id"] is not None]

    if not sin:
        print("\nNada que hacer: todos los usuarios ya tienen grupo.")
        return 0

    if con_grupo:
        # Regla: si hay un solo grupo entre los que ya tienen, se usa ese.
        # Si hay varios, se corta: elegir por vos seria adivinar.
        grupos = sorted({u["grupo_id"] for u in con_grupo})
        if len(grupos) > 1:
            print(f"\nERROR: hay varios grupos ya asignados {grupos}. "
                  "Decidi a mano cual corresponde; no adivino.")
            return 1
        gid = grupos[0]
        print(f"\nSe usa el grupo existente {gid} para los {len(sin)} sin grupo.")
        if a.aplicar:
            con.executemany("UPDATE users SET grupo_id = ? WHERE id = ?",
                            [(gid, u["id"]) for u in sin])
            con.commit()
        else:
            print("(simulacion) se asignaria:", [u["username"] for u in sin])
    else:
        print(f"\nSe crearia el grupo '{a.nombre}' con {len(sin)} miembros.")
        if a.aplicar:
            cur = con.execute(
                "INSERT INTO grupos (nombre, creado_en) VALUES (?, ?)",
                (a.nombre, datetime.now(timezone.utc).isoformat()),
            )
            gid = cur.lastrowid
            con.executemany("UPDATE users SET grupo_id = ? WHERE id = ?",
                            [(gid, u["id"]) for u in sin])
            con.commit()
            print(f"grupo {gid} creado")
        else:
            print("(simulacion) miembros:", [u["username"] for u in sin])

    if a.aplicar:
        print("\nestado final:")
        for u in con.execute("SELECT id, username, grupo_id FROM users ORDER BY id"):
            print(f"  {u['id']:>3}  {u['username']:<20} grupo={u['grupo_id']}")
        for g in con.execute("SELECT id, nombre FROM grupos"):
            print(f"  grupo {g['id']}: {g['nombre']}")
    else:
        print("\nNo se escribio nada. Agregá --aplicar para hacerlo de verdad.")

    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
