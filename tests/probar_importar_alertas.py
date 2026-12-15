"""Seccion 71: importar_alertas.py -> usuarios y campanitas desde el repo."""
import sqlite3
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "utils"))
sys.path.insert(0, str(BASE / "db"))
import importar_alertas as I  # noqa: E402
from esquema import crear  # noqa: E402

fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


with tempfile.TemporaryDirectory() as td:
    db = Path(td) / "t.db"
    con = sqlite3.connect(str(db))
    con.row_factory = sqlite3.Row
    crear(con)

    archivo = Path(td) / "alertas_usuarios.json"
    archivo.write_text('''{
  "usuarios": {
    "mama": {"alertas": ["7790001", "7790002", "x", "7790001"]},
    "otro": {"alertas": []}
  }
}''', encoding="utf-8")

    n_u, n_a = I.importar(con, archivo, log=lambda *a: None)
    check("crea 2 usuarios nuevos", n_u == 2, n_u)
    check("importa 2 alertas validas", n_a == 2, n_a)

    u = con.execute("SELECT id, password_hash FROM users WHERE username='mama'").fetchone()
    check("el usuario nuevo existe y no tiene clave usable",
          u is not None and str(u["password_hash"]).startswith("!alertas-"), u and u["password_hash"])
    filas = [r["ean"] for r in con.execute(
        "SELECT ean FROM notificaciones WHERE user_id=? ORDER BY ean", (u["id"],))]
    check("quedaron sus alertas", filas == ["7790001", "7790002"], filas)

    # Reimportar REEMPLAZA: mama saca una alerta en el paquete
    archivo.write_text('{"usuarios": {"mama": {"alertas": ["7790002"]}}}', encoding="utf-8")
    I.importar(con, archivo, log=lambda *a: None)
    filas = [r["ean"] for r in con.execute(
        "SELECT ean FROM notificaciones WHERE user_id=? ORDER BY ean", (u["id"],))]
    check("vuelve a importar y reemplaza (saco 7790001)", filas == ["7790002"], filas)
    check("no duplica el usuario", con.execute("SELECT COUNT(*) FROM users WHERE username='mama'").fetchone()[0] == 1)

    # usuario que ya existe en la base (con su clave real): no lo pisa
    con.execute("INSERT INTO users (username, password_hash, created_at) VALUES ('juanserra','$2a$real', '2026-01-01')")
    con.commit()
    archivo.write_text('{"usuarios": {"juanserra": {"alertas": ["7790005"]}}}', encoding="utf-8")
    I.importar(con, archivo, log=lambda *a: None)
    h = con.execute("SELECT password_hash FROM users WHERE username='juanserra'").fetchone()[0]
    check("en un usuario existente NO toca la clave", h == "$2a$real", h)

    # --ver no escribe
    antes = con.execute("SELECT COUNT(*) FROM notificaciones").fetchone()[0]
    archivo.write_text('{"usuarios": {"mama": {"alertas": ["7791111"]}}}', encoding="utf-8")
    I.importar(con, archivo, ver=True, log=lambda *a: None)
    check("--ver no escribe", con.execute("SELECT COUNT(*) FROM notificaciones").fetchone()[0] == antes)

    con.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(0 if not fallas else 1)
