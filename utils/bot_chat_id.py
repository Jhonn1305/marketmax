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
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CONFIG = BASE / "config.txt"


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
    for c in chats.values():
        nombre = "grupo" if c["tipo"] in ("group", "supergroup") else c["tipo"]
        print(f"  {c['id']:>18}  {nombre:<10} {c['titulo']}")
        if c["tipo"] in ("group", "supergroup"):
            grupos.append(c)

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
    return 0


if __name__ == "__main__":
    import urllib.parse  # noqa: E402  (lo usa api())
    sys.exit(main())
