r"""bot_bienvenida.py - contesta el /start del bot con un mensaje de bienvenida.

QUE HACE
  El bot no tiene servidor: nadie le responde cuando le escriben. Este script
  lee los mensajes pendientes con `getUpdates` y, si alguien mando `/start`,
  le contesta con:
    - el texto de bienvenida;
    - los 5 productos con MAS diferencia de precio entre supers (el mismo
      orden que la pestana "Diferencias": 1 - barato/caro, de mayor a menor).
  Y anota el chat en `telegram_chats.json` (sin dueno) para poder asignarlo
  despues con `bot_chat_id.py --asignar`.

  `getUpdates` sin `offset` DEVUELVE SIEMPRE LOS ULTIMOS MENSAJES: sin
  avanzar el offset la bienvenida se repetiria en cada corrida. El offset
  (ultimo update_id + 1) se guarda en `logs/bot_ultimo_update.json`.
  (El archivo va gitignored: es estado de la maquina/accion.)

POR QUE NO UN WEBHOOK
  Meter un webhook en el Worker obligaria a darle `TELEGRAM_TOKEN` al Worker y
  a reescribir `bot_chat_id.py` (que usa `getUpdates` y un webhook lo apaga).
  Esto corre en la corrida diaria: la persona pone /start y recibe la
  bienvenida en la proxima corrida (maximo un dia). A mano:
  python utils\bot_bienvenida.py

USO
    python utils\bot_bienvenida.py            # responde los /start pendientes
    python utils\bot_bienvenida.py --simular  # muestra, no manda
    python utils\bot_bienvenida.py --chat 123 # manda la bienvenida a ese chat
"""
import argparse
import json
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
CONFIG = BASE / "config.txt"
DB = Path(__file__).resolve().parent.parent / "db" / "marketmax.db"
CHATS_JSON = BASE / "telegram_chats.json"
OFFSET = BASE / "logs" / "bot_ultimo_update.json"


def leer_config():
    datos = {}
    if not CONFIG.exists():
        return datos
    for linea in CONFIG.read_text(encoding="utf-8", errors="replace").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        k, v = linea.split("=", 1)
        datos[k.strip()] = v.strip()
    return datos


def pesos(n):
    if n is None:
        return "-"
    return "$" + f"{round(n):,}".replace(",", ".")


def escapar(t):
    return str(t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def top_diferencias(con, n=5):
    """Los n productos con mas diferencia entre supers (misma regla que la
    vista 'Diferencias' de la pagina: 1 - barato/caro, 2+ supers, con stock)."""
    return con.execute("""
        SELECT p.ean, p.name, MIN(sp.price) AS menor, MAX(sp.price) AS mayor,
               COUNT(DISTINCT sp.store_id) AS n_supers
        FROM products p
        JOIN store_prices sp ON sp.ean = p.ean
        WHERE sp.available = 1 AND sp.price > 0 AND sp.price IS NOT NULL
          AND p.quarantine = 0 AND p.name != 'Sin nombre'
        GROUP BY p.ean
        HAVING COUNT(DISTINCT sp.store_id) >= 2
           AND MIN(sp.price) > 0 AND MAX(sp.price) > MIN(sp.price)
        ORDER BY (1.0 - MIN(sp.price) * 1.0 / MAX(sp.price)) DESC, p.name ASC
        LIMIT ?
    """, (n,)).fetchall()


def mensaje_bienvenida(con):
    """El texto de bienvenida, en HTML para Telegram."""
    filas = top_diferencias(con, 5)
    lineas = [
        "👋 <b>¡Bienvenido/a a MarketMax!</b>",
        "",
        "Soy el bot de los precios de los supermercados. Todos los días, "
        "después de actualizar, te aviso por acá si algún producto de tu "
        "campanita baja de precio o tiene oferta.",
        "",
    ]
    if filas:
        lineas.append("<b>Los 5 productos que más cambian de un súper a otro</b>")
        for f in filas:
            dif = (1 - f["menor"] / f["mayor"]) * 100
            nombre = escapar((f["name"] or f["ean"])[:48])
            lineas.append(f"• {nombre}  {pesos(f['menor'])} → {pesos(f['mayor'])} "
                          f"<b>−{dif:.0f}%</b>")
        lineas.append("")
    lineas.append("Para ver todo, abrí tu MarketMax y tocá la 🔔 en un producto "
                  "para vigilarlo.")
    return "\n".join(lineas)


def api(token, metodo, params=None, post=None):
    url = f"https://api.telegram.org/bot{token}/{metodo}"
    if post is not None:
        datos = urllib.parse.urlencode(post).encode()
        req = urllib.request.Request(url, data=datos, method="POST")
    else:
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def leer_offset():
    try:
        d = json.loads(OFFSET.read_text(encoding="utf-8"))
        return int(d.get("ultimo_update_id")) if d.get("ultimo_update_id") is not None else None
    except (OSError, ValueError):
        return None


def guardar_offset(n):
    try:
        OFFSET.parent.mkdir(exist_ok=True)
        OFFSET.write_text(json.dumps({"ultimo_update_id": n}), encoding="utf-8")
    except OSError:
        pass


def guardar_chat(chat_id, titulo, tipo="private"):
    """Anota el chat en telegram_chats.json (sin dueno) si no estaba."""
    d = {}
    if CHATS_JSON.exists():
        try:
            d = json.loads(CHATS_JSON.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
    if str(chat_id) in d:
        return False
    d[str(chat_id)] = {"user_id": None, "usuario": None, "tipo": tipo,
                       "titulo": titulo}
    CHATS_JSON.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8")
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--simular", action="store_true", help="muestra sin mandar")
    ap.add_argument("--chat", help="manda la bienvenida a este chat_id")
    a = ap.parse_args()

    cfg = leer_config()
    token = cfg.get("TELEGRAM_TOKEN", "")
    if not token:
        print("[SALTEADO] sin TELEGRAM_TOKEN: no se manda la bienvenida")
        return 0
    if not DB.exists():
        print(f"[SALTEADO] no existe la base: {DB}")
        return 0

    con = sqlite3.connect(str(DB))
    con.row_factory = sqlite3.Row
    texto = mensaje_bienvenida(con)

    if a.chat:
        if a.simular:
            print("[SIMULACION] a chat", a.chat)
            print(texto)
            return 0
        api(token, "sendMessage", post={"chat_id": a.chat, "text": texto,
                                        "parse_mode": "HTML",
                                        "disable_web_page_preview": "true"})
        print(f"[OK] bienvenida -> chat {a.chat}")
        return 0

    params = {"timeout": 0}
    off = leer_offset()
    if off is not None:
        params["offset"] = off
    updates = api(token, "getUpdates", params).get("result", [])
    if not updates:
        print("sin mensajes nuevos")
        return 0

    for u in updates:
        m = u.get("message") or {}
        c = m.get("chat") or {}
        txt = (m.get("text") or "").strip()
        if not c.get("id") or not txt.lower().startswith("/start"):
            continue
        if a.simular:
            print(f"[SIMULACION] responderia a chat {c['id']} ({c.get('first_name')})")
            print(texto)
            continue
        try:
            api(token, "sendMessage", post={"chat_id": c["id"], "text": texto,
                                            "parse_mode": "HTML",
                                            "disable_web_page_preview": "true"})
            print(f"[OK] bienvenida -> chat {c['id']} ({c.get('first_name')})")
        except urllib.error.HTTPError as e:
            print(f"[ERROR] chat {c['id']}: {e.code}")
        if guardar_chat(c["id"], c.get("first_name") or c.get("title") or "(sin nombre)"):
            print(f"    chat {c['id']} anotado en telegram_chats.json (sin dueño)")

    if not a.simular:
        guardar_offset(max(u["update_id"] for u in updates) + 1)
    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
