"""Seccion 71: circuito completo en base LIMPIA (como en GitHub Actions).

Simula: paquete sube alertas -> Worker -> `alertas_usuarios.json` ->
`importar_alertas` -> `avisos_diarios` registra -> `enviar_telegram.py` arma
el mensaje del chat de mama. No manda nada a Telegram.

Lo que se comprueba (lo que estaba roto y motivo esta etapa):
  - una base nueva SIN usuarios ni campanitas;
  - con el archivo del repo, mama aparece como usuario y con su campanita;
  - sus alertas darian aviso con los datos de hoy;
  - el texto only lleva SUS productos (no los de otro usuario);
  - un chat general (user_id NULL) lleva todos.
"""
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PY = sys.executable
fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    db = td / "marketmax.db"
    # --- base como la arma `load.py` en un runner limpio: solo esquema ---
    sys.path.insert(0, str(BASE / "db"))
    from esquema import crear
    con = sqlite3.connect(str(db))
    crear(con)
    con.close()

    # --- el repo trae el archivo que dejo el Worker ---
    archivo = td / "alertas_usuarios.json"
    archivo.write_text('''{"usuarios": {"mama": {"alertas": ["7790001"]},
                                       "otro": {"alertas": ["7790002"]}}}''',
                       encoding="utf-8")

    sys.path.insert(0, str(BASE / "utils"))
    import importar_alertas as I
    con = sqlite3.connect(str(db))
    con.row_factory = sqlite3.Row
    n_u, n_a = I.importar(con, archivo, log=lambda *a: None)
    con.close()
    check("base limpia: importa 2 usuarios", n_u == 2, n_u)
    check("base limpia: importa 2 alertas", n_a == 2, n_a)

    # --- precios de hoy y de ayer para esos EANs, para que avisen ---
    con = sqlite3.connect(str(db))
    con.execute("INSERT INTO products (ean, name, updated_at) VALUES ('7790001','Yerba 1kg','2026-12-15')")
    con.execute("INSERT INTO products (ean, name, updated_at) VALUES ('7790002','Fideos 500g','2026-12-15')")
    for ean, ayer, hoy in (("7790001", 1000, 800), ("7790002", 500, 450)):
        con.execute("INSERT INTO store_prices (ean, store_id, price, available, updated_at) VALUES (?,?,?,?,?)",
                    (ean, "coto", hoy, 1, "2026-12-15"))
        con.execute("INSERT INTO price_history (ean, date, store_id, price, available) VALUES (?,?,?,?,?)",
                    (ean, "2026-12-14", "coto", ayer, 1))
        con.execute("INSERT INTO price_history (ean, date, store_id, price, available) VALUES (?,?,?,?,?)",
                    (ean, "2026-12-15", "coto", hoy, 1))
    con.commit()
    con.close()

    env = {"MARKETMAX_DB": str(db)}
    import os
    entorno = dict(os.environ, **env, PYTHONIOENCODING="utf-8")

    # --- avisos_diarios: registra las bajas de mama y de otro ---
    r = subprocess.run([PY, "-X", "utf8", str(BASE / "utils" / "avisos_diarios.py")],
                       capture_output=True, text=True, encoding="utf-8", env=entorno)
    check("avisos_diarios corre en base limpia", r.returncode == 0, r.stdout[-300:] + r.stderr[-300:])
    check("mama sale con su producto", "mama" in r.stdout, r.stdout[-400:])
    check("otro sale con el suyo", "otro" in r.stdout, r.stdout[-400:])

    con = sqlite3.connect(str(db))
    con.row_factory = sqlite3.Row
    filas = con.execute("""SELECT u.username, ae.ean FROM alertas_enviadas ae
                           JOIN users u ON u.id = ae.user_id""").fetchall()
    check("se registraron las 2 alertas dejadas", len(filas) == 2, [dict(f) for f in filas])
    # --- Armar el mensaje: cada chat solo ve lo suyo ---
    # `enviar_telegram` resuelve DB al importar: hay que apuntarlo a la base
    # temporal (la prueba corre en la misma PC, no en un runner).
    os.environ["MARKETMAX_DB"] = str(db)
    import enviar_telegram as T
    T.DB = db
    T.BASE = td
    avisos = T.leer_avisos("2026-12-15")
    check("leer_avisos lee lo registrado", len(avisos) == 2, len(avisos))
    uid_mama = con.execute("SELECT id FROM users WHERE username='mama'").fetchone()["id"]
    uid_otro = con.execute("SELECT id FROM users WHERE username='otro'").fetchone()["id"]
    suyos = [x for x in avisos if x["user_id"] == uid_mama]
    texto = T.armar_mensaje("2026-12-15", suyos)
    check("el chat de mama lleva SU producto", "Yerba" in texto, texto[:200])
    check("el chat de mama NO lleva el del otro", "Fideos" not in texto, texto[:200])
    todos = T.armar_mensaje("2026-12-15", avisos)
    check("un chat general lleva todos", "Yerba" in todos and "Fideos" in todos)
    con.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(0 if not fallas else 1)
