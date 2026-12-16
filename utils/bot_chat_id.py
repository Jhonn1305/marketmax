r"""Descubre el chat_id del grupo (o privado) donde avisa el bot.

Telegram no deja que un bot escriba a un chat que no lo inicio. Por eso hay que
hacer una vez, a mano:

  1. agregar el bot al grupo "Marketmax Flia Serra"
  2. mandar CUALQUIER mensaje en el grupo (un "hola" alcanza)
  3. correr este script

Tambien sirve para un privado: cada persona le manda /start al bot y corre
esto; aparece su chat_id.

Uso:
  python utils\bot_chat_id.py            (muestra los chats encontrados)
  python utils\bot_chat_id.py --guardar  (escribe el chat_id del grupo)
"""
import argparse
import json
import os
import sqlite3
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CONFIG = BASE / "config.txt"
DB = Path(os.environ.get("MARKETMAX_DB")) if os.environ.get("MARKETMAX_DB") \
    else BASE / "db" / "marketmax.db"


def leer_config():
    """Lee pares CLAVE=valor de config.txt."""
    if not CONFIG.exists():
        return {}
    datos = {}
    for linea in CONFIG.read_text(encoding="utf-8", errors="replace").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        k, v = linea.split("=", 1)
        datos[k.strip()] = v.strip()
    return datos


def guardar_chat_id(chat_id):
    """Reescribe la linea TELEGRAM_CHAT_ID= sin tocar el resto del archivo."""
    lineas = CONFIG.read_text(encoding="utf-8").splitlines()
    salida = []
    cambiado = False
    for linea in lineas:
        if linea.strip().startswith("TELEGRAM_CHAT_ID="):
            salida.append(f"TELEGRAM_CHAT_ID={chat_id}")
            cambiado = True
        else:
            salida.append(linea)
    if not cambiado:
        salida.append(f"TELEGRAM_CHAT_ID={chat_id}")
    CONFIG.write_text("\n".join(salida) + "\n", encoding="utf-8")


def api(token, metodo, params=None):
    url = f"https://api.telegram.org/bot{token}/{metodo}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=40) as r:
        return json.load(r)


def ocultar(texto, token):
    """Saca el token del mensaje: la URL lo lleva y los logs pueden ser publicos."""
    texto = str(texto)
    return texto.replace(token, "<TOKEN>") if token else texto


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--guardar", action="store_true",
                    help="escribe el chat_id del grupo en config.txt")
    ap.add_argument("--asignar", nargs=2, metavar=("NUMERO", "USUARIO"),
                    help="guarda el chat NUMERO (de la lista) para USUARIO, "
                         "o 'general' para el chat general")
    ap.add_argument("--simular", action="store_true",
                    help="con --asignar: muestra sin escribir")
    a = ap.parse_args()

    cfg = leer_config()
    token = cfg.get("TELEGRAM_TOKEN", "")
    if not token:
        print("Falta TELEGRAM_TOKEN en config.txt")
        return 1

    try:
        yo = api(token, "getMe")["result"]
    except (urllib.error.URLError, KeyError) as e:
        print(f"No pude hablar con Telegram: {ocultar(e, token)}")
        return 1
    print(f"bot: @{yo['username']} ({yo['first_name']})")

    # `timeout` corto: si nadie escribio, no tiene sentido esperar 25 s.
    updates = api(token, "getUpdates", {"timeout": 0})["result"]

    chats = {}
    for u in updates:
        m = u.get("message") or u.get("edited_message") or u.get("my_chat_member")
        if not m or "chat" not in m:
            continue
        c = m["chat"]
        chats[c["id"]] = {
            "id": c["id"],
            "tipo": c["type"],
            "titulo": c.get("title") or c.get("username") or c.get("first_name") or "(sin nombre)",
        }

    # Ya registrados (seccion 72): `bot_bienvenida.py` consume los /start
    # (avanza el offset de getUpdates), asi que despues el chat NO aparece en
    # `updates`. Se suman los que ya estan en telegram_chats.json / la tabla
    # para poder reasignarlos sin volver a escribirle al bot.
    try:
        f = BASE / "telegram_chats.json"
        if f.exists():
            for cid, v in json.loads(f.read_text(encoding="utf-8")).items():
                chats.setdefault(int(cid), {
                    "id": int(cid), "tipo": v.get("tipo") or "private",
                    "titulo": v.get("titulo") or "(sin nombre)",
                })
    except (OSError, ValueError, TypeError):
        pass
    try:
        if DB.exists():
            con = sqlite3.connect(str(DB))
            for cid, tipo, titulo in con.execute(
                    "SELECT chat_id, tipo, titulo FROM telegram_chats"):
                chats.setdefault(int(cid), {
                    "id": int(cid), "tipo": tipo or "private",
                    "titulo": titulo or "(sin nombre)",
                })
            con.close()
    except (sqlite3.Error, ValueError, TypeError):
        pass

    if not chats:
        print()
        print("No hay ninguna conversacion todavia.")
        print()
        print("Falta hacer esto en Telegram, UNA vez:")
        print("  1. abrir el grupo 'Marketmax Flia Serra'")
        print(f"  2. agregar el bot @{yo['username']} al grupo")
        print("  3. mandar un mensaje cualquiera en el grupo (un 'hola')")
        print("  4. volver a correr este script")
        return 2

    print()
    print("chats encontrados:")
    grupos = []
    orden = []
    for c in chats.values():
        nombre = "grupo" if c["tipo"] in ("group", "supergroup") else c["tipo"]
        orden.append(c)
        print(f"  [{len(orden)}] {c['id']:>18}  {nombre:<10} {c['titulo']}")
        if c["tipo"] in ("group", "supergroup"):
            grupos.append(c)

    # --- asignar un chat a un usuario (seccion 70) ---
    # `--asignar 1 raderlycampos` -> ese chat recibe los avisos de ese usuario.
    # `--asignar 1 general` -> chat general (recibe los avisos de todos).
    if a.asignar:
        try:
            n = int(a.asignar[0])
        except ValueError:
            print("El numero del chat tiene que ser un numero de la lista.")
            return 1
        if n < 1 or n > len(orden):
            print(f"No hay chat numero {n} (hay {len(orden)}).")
            return 1
        chat = orden[n - 1]
        quien = a.asignar[1].strip()
        con = sqlite3.connect(str(DB))
        if quien.lower() == "general":
            uid = None
        else:
            u = con.execute("SELECT id FROM users WHERE username = ?", (quien,)).fetchone()
            if not u:
                con.close()
                print(f"No existe el usuario {quien!r} en la base.")
                return 1
            uid = u[0]
        if a.simular:
            con.close()
            print(f"[SIMULACION] chat [{n}] {chat['id']} ({chat['tipo']}: {chat['titulo']}) "
                  f"-> {quien}")
            return 0
        con.execute("""INSERT INTO telegram_chats (chat_id, user_id, tipo, titulo, creado_en)
                       VALUES (?, ?, ?, ?, ?)
                       ON CONFLICT(chat_id) DO UPDATE SET
                         user_id=excluded.user_id, tipo=excluded.tipo,
                         titulo=excluded.titulo""",
                    (str(chat["id"]), uid, chat["tipo"], chat["titulo"],
                     datetime.now(timezone.utc).isoformat()))
        con.commit()
        # ESPEJO EN EL REPO: en GitHub Actions la base se arma de cero y la
        # tabla se pierde; el archivo viaja con el repo y lo lee
        # enviar_telegram.py si la tabla esta vacia (seccion 70).
        try:
            import json as _json
            f = BASE / "telegram_chats.json"
            d = {}
            if f.exists():
                d = _json.loads(f.read_text(encoding="utf-8"))
            d[str(chat["id"])] = {
                "user_id": uid, "usuario": (None if uid is None else quien),
                "tipo": chat["tipo"], "titulo": chat["titulo"],
            }
            f.write_text(_json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception as e:  # noqa: BLE001
            print(f"[AVISO] no pude escribir telegram_chats.json: {e}")
        con.close()
        print(f"[OK] chat {chat['id']} ({chat['tipo']}: {chat['titulo']}) "
              f"asociado a {quien}")
        return 0

    if a.guardar:
        if not grupos:
            print()
            print("No encontre ningun GRUPO (solo chats privados). No guardo nada.")
            return 1
        if len(grupos) > 1:
            print()
            print("Hay mas de un grupo. Decidi a mano cual va en config.txt.")
            return 1
        guardar_chat_id(grupos[0]["id"])
        print()
        print(f"[OK] guardado TELEGRAM_CHAT_ID={grupos[0]['id']} en config.txt")
    else:
        print()
        print("Para guardar el del grupo:  python utils\\bot_chat_id.py --guardar")
        print("Para asignar un chat a un usuario:  python utils\\bot_chat_id.py --asignar 1 juanserra")
        print("Chat general (todos):               python utils\\bot_chat_id.py --asignar 1 general")
    return 0


if __name__ == "__main__":
    import urllib.parse  # noqa: E402  (lo usa api())
    sys.exit(main())
