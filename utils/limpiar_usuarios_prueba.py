"""Limpia usuarios y grupos de prueba que quedaron de las pruebas.

Borra solo usuarios cuyos nombres empiezan con un prefijo de prueba conocido:
grupo_, prueba_, diag_, g_, h_. Nunca toca usuarios reales.
"""
import sqlite3

DB = r"D:\Escritorio\MARKETMAX\db\marketmax.db"
PREFIJOS = ("grupo_", "prueba_", "diag_", "g_", "h_", "x_", "verif_", "medir_")

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row

todos = con.execute("SELECT id, username, grupo_id FROM users ORDER BY id").fetchall()
basura = [u for u in todos if u["username"].startswith(PREFIJOS)]
print("usuarios totales:", len(todos))
for u in todos:
    marca = "  BORRAR" if u in basura else ""
    print(f"  {u['id']:>3}  {u['username']:<26} grupo={u['grupo_id']}{marca}")

if not basura:
    print("\nNo hay nada que limpiar.")
    raise SystemExit(0)

for u in basura:
    for t in ("notificaciones", "alertas_pendientes", "alertas_enviadas", "sessions"):
        con.execute(f"DELETE FROM {t} WHERE user_id = ?", (u["id"],))
    con.execute("DELETE FROM watchlist WHERE user_id = ?", (u["id"],))
    con.execute("DELETE FROM users WHERE id = ?", (u["id"],))

con.execute("DELETE FROM grupo_invitaciones WHERE creado_por NOT IN (SELECT id FROM users)")
con.execute("DELETE FROM grupos WHERE id NOT IN "
            "(SELECT grupo_id FROM users WHERE grupo_id IS NOT NULL)")
con.commit()

print("\ndespues:")
for u in con.execute("SELECT id, username, grupo_id FROM users ORDER BY id"):
    print(f"  {u['id']:>3}  {u['username']:<26} grupo={u['grupo_id']}")
for g in con.execute("SELECT id, nombre FROM grupos"):
    n = con.execute("SELECT COUNT(*) FROM users WHERE grupo_id = ?", (g["id"],)).fetchone()[0]
    print(f"  grupo {g['id']}: {g['nombre']} ({n} miembros)")
con.close()
