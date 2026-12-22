"""Limpia usuarios y grupos de prueba que quedaron de las pruebas.

Borra solo usuarios cuyos nombres empiezan con un prefijo de prueba conocido:
grupo_, prueba_, diag_, g_, h_. Nunca toca usuarios reales.
"""
import sqlite3

DB = r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db"
PREFIJOS = ("grupo_", "prueba_", "diag_", "g_", "h_", "x_", "verif_", "medir_")

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row

todos = con.execute("SELECT id, username, grupo_id FROM users ORDER BY id").fetchall()
basura = [u for u in todos if u["username"].startswith(PREFIJOS)]
print("usuarios totales:", len(todos))
for u in todos:
    marca = "  BORRAR" if u in basura else ""
    print(f"  {u['id']:>3}  {u['username']:<26} grupo={u['grupo_id']}{marca}")

def borrar_manuales_de(uid):
    """Borra los productos manuales del usuario y, si quedan huerfanos, sus datos.

    Sin esto, borrar el usuario dejaba sus manuales apuntando a un owner_id que
    ya no existe (paso con user 55 el 10/12).
    """
    if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                       "AND name='manual_products'").fetchone():
        return 0
    eans = [r[0] for r in con.execute(
        "SELECT ean FROM manual_products WHERE owner_id = ?", (uid,))]
    con.execute("DELETE FROM manual_products WHERE owner_id = ?", (uid,))
    for e in eans:
        if con.execute("SELECT 1 FROM manual_products WHERE ean = ?", (e,)).fetchone():
            continue        # otro usuario real todavia lo tiene
        for t in ("store_prices", "price_history", "watchlist", "notificaciones"):
            con.execute(f"DELETE FROM {t} WHERE ean = ?", (e,))
        con.execute("DELETE FROM products WHERE ean = ?", (e,))
    return len(eans)


if not basura:
    print("\nNo hay usuarios de prueba que borrar.")
else:
    for u in basura:
        n = borrar_manuales_de(u["id"])
        if n:
            print(f"  + {n} producto(s) manual(es) de {u['username']}")
        for t in ("notificaciones", "alertas_pendientes", "alertas_enviadas", "sessions"):
            con.execute(f"DELETE FROM {t} WHERE user_id = ?", (u["id"],))
        con.execute("DELETE FROM watchlist WHERE user_id = ?", (u["id"],))
        con.execute("DELETE FROM users WHERE id = ?", (u["id"],))

con.execute("DELETE FROM grupo_invitaciones WHERE creado_por NOT IN (SELECT id FROM users)")
con.execute("DELETE FROM grupos WHERE id NOT IN "
            "(SELECT grupo_id FROM users WHERE grupo_id IS NOT NULL)")

# Barrido final: productos manuales cuyo dueño ya no existe (de pruebas
# anteriores que se cortaron antes de limpiar).
if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
               "AND name='manual_products'").fetchone():
    huerfanos = [r[0] for r in con.execute(
        "SELECT DISTINCT ean FROM manual_products "
        "WHERE owner_id NOT IN (SELECT id FROM users)")]
    con.execute("DELETE FROM manual_products WHERE owner_id NOT IN (SELECT id FROM users)")
    for e in huerfanos:
        if con.execute("SELECT 1 FROM manual_products WHERE ean = ?", (e,)).fetchone():
            continue
        for t in ("store_prices", "price_history", "watchlist", "notificaciones"):
            con.execute(f"DELETE FROM {t} WHERE ean = ?", (e,))
        con.execute("DELETE FROM products WHERE ean = ?", (e,))
    if huerfanos:
        print(f"\nmanuales huerfanos borrados: {len(huerfanos)}")
con.commit()

print("\ndespues:")
for u in con.execute("SELECT id, username, grupo_id FROM users ORDER BY id"):
    print(f"  {u['id']:>3}  {u['username']:<26} grupo={u['grupo_id']}")
for g in con.execute("SELECT id, nombre FROM grupos"):
    n = con.execute("SELECT COUNT(*) FROM users WHERE grupo_id = ?", (g["id"],)).fetchone()[0]
    print(f"  grupo {g['id']}: {g['nombre']} ({n} miembros)")
con.close()
