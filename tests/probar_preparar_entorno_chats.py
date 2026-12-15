"""Seccion 71: preparar_entorno carga telegram_chats.json por NOMBRE de usuario.

En Actions la base nace de cero y los ids no son los de la PC: el JSON guarda
`usuario` ademas de `user_id`, y hay que resolver por nombre.
"""
import importlib
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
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
    (td / "db").mkdir()
    (td / "utils").mkdir()
    db = td / "db" / "marketmax.db"
    con = sqlite3.connect(str(db))
    con.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT)")
    con.execute("INSERT INTO users (username) VALUES ('raderlycampos')")
    con.execute("INSERT INTO users (username) VALUES ('juanserra')")
    con.commit()
    con.close()
    (td / "telegram_chats.json").write_text(json.dumps({
        "555": {"user_id": 3, "usuario": "raderlycampos", "tipo": "private",
                 "titulo": "Mama"},
        "777": {"user_id": 9, "usuario": "juanserra", "tipo": "private",
                 "titulo": "Juan"},
    }), encoding="utf-8")

    sys.path.insert(0, str(BASE / "utils"))
    import preparar_entorno as P
    P.RAIZ = td
    P.sembrar_archivos_del_repo()

    con = sqlite3.connect(str(db))
    filas = {r[0]: (r[1], r[2]) for r in con.execute(
        "SELECT chat_id, user_id, tipo FROM telegram_chats")}
    con.close()
    # El id guardado en la PC era 3; en la base nueva mama es 1.
    check("resuelve el id por nombre (no usa el id de la PC)",
          filas.get("555", (None,))[0] == 1, filas)
    check("el otro queda con su id nuevo (2)", filas.get("777", (None,))[0] == 2, filas)
    check("guarda el tipo", filas.get("555", (None, None))[1] == "private", filas)
    # Un chat que apunta a un usuario inexistente queda general (NULL)
    (td / "telegram_chats.json").write_text(json.dumps({
        "999": {"user_id": 5, "usuario": "fantasma", "tipo": "private",
                 "titulo": "?"}}), encoding="utf-8")
    P.sembrar_archivos_del_repo()
    con = sqlite3.connect(str(db))
    u = con.execute("SELECT user_id FROM telegram_chats WHERE chat_id='999'").fetchone()
    con.close()
    check("usuario inexistente -> chat general (NULL)", u and u[0] is None, u)

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(0 if not fallas else 1)
