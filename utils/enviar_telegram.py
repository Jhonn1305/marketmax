r"""Nivel 3: manda a Telegram los avisos del dia (un mensaje por chat).

Lee `alertas_enviadas` (lo llena `avisos_diarios.py` en el paso [5/5] de la
actualizacion) y arma UN mensaje por destino con los productos de ese dia.

Diseno: un mensaje, no uno por producto. Si se manda uno por producto, en una
semana el grupo silencia el bot.

Uso:
  python utils\enviar_telegram.py             (manda lo de hoy)
  python utils\enviar_telegram.py --probar    (manda un mensaje de prueba)
  python utils\enviar_telegram.py --simular   (muestra el texto, no manda)

La config sale de config.txt:
  TELEGRAM_TOKEN=...        token del bot de @BotFather
  TELEGRAM_CHAT_ID=-100...  chat del grupo (negativo en grupos)
"""
import argparse
import json
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "db" / "marketmax.db"
CONFIG = BASE / "config.txt"

# Cuantos productos se listan por mensaje antes de resumir. Telegram corta los
# mensajes a 4096 caracteres; con 15 lineas ya esta bien y se lee de un vistazo.
MAX_LINEAS = 15


def leer_config():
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


def pesos(n):
    """$1.234 (formato argentino, sin centavos)."""
    if n is None:
        return "-"
    return "$" + f"{round(n):,}".replace(",", ".")


def escapar(t):
    """Telegram HTML: solo hay que escapar estos tres."""
    return (str(t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def armar_mensaje(fila_datos, avisos):
    """Arma el texto del dia. Devuelve '' si no hay nada para avisar."""
    if not avisos:
        return ""

    bajas = [a for a in avisos if a["motivo"] == "baja"]
    promos = [a for a in avisos if a["motivo"] == "promo"]

    lineas = [f"🔔 <b>MarketMax</b> · datos del {fila_datos}", ""]

    if bajas:
        bajas.sort(key=lambda a: -(a["pct"] or 0))
        lineas.append(f"<b>Bajaron de precio</b> ({len(bajas)})")
        for a in bajas[:MAX_LINEAS]:
            nombre = escapar(a["nombre"][:44])
            pct = f"−{a['pct']:.0f}%" if a["pct"] is not None else ""
            antes = pesos(a["precio_antes"])
            ahora = pesos(a["precio"])
            lineas.append(f"• {nombre}  <s>{antes}</s> <b>{ahora}</b> {pct} · {a['super']}")
        if len(bajas) > MAX_LINEAS:
            lineas.append(f"… y {len(bajas) - MAX_LINEAS} más")
        lineas.append("")

    if promos:
        lineas.append(f"<b>Con oferta</b> ({len(promos)})")
        for a in promos[:MAX_LINEAS]:
            nombre = escapar(a["nombre"][:44])
            etq = escapar(a["etiqueta"] or "oferta")
            lineas.append(f"• {nombre}  <b>{pesos(a['precio'])}</b> {etq} · {a['super']}")
        if len(promos) > MAX_LINEAS:
            lineas.append(f"… y {len(promos) - MAX_LINEAS} más")

    return "\n".join(lineas).strip()


def leer_avisos(fecha):
    """Lee lo que se registro hoy, con nombre del producto y del super."""
    if not DB.exists():
        return []
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    filas = con.execute("""
        SELECT ae.user_id, ae.ean, ae.store_id, ae.precio,
               p.name AS nombre, s.nombre AS super,
               ap.motivo, ap.pct, ap.precio_antes, ap.etiqueta
        FROM alertas_enviadas ae
        LEFT JOIN products p ON p.ean = ae.ean
        LEFT JOIN stores s   ON s.id = ae.store_id
        LEFT JOIN alertas_pendientes ap
               ON ap.user_id = ae.user_id AND ap.ean = ae.ean AND ap.store_id = ae.store_id
        WHERE ae.agua_en = ?
    """, (fecha,)).fetchall()
    con.close()
    return [dict(f) for f in filas]


def ocultar(texto, token):
    """Saca el token de cualquier mensaje antes de imprimirlo.

    `str(e)` de urllib INCLUYE LA URL, y la URL de Telegram lleva el token
    adentro (https://api.telegram.org/bot<TOKEN>/sendMessage). Si ese error va a
    un log, el token queda escrito. Y en GitHub Actions los logs son publicos.
    """
    texto = str(texto)
    if token:
        texto = texto.replace(token, "<TOKEN>")
    return texto


def enviar(token, chat_id, texto):
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    datos = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": texto,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true",
    }).encode()
    req = urllib.request.Request(url, data=datos, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.load(r)
            return d.get("ok", False), d
    except urllib.error.HTTPError as e:
        return False, {"error": ocultar(
            e.read().decode("utf-8", "replace")[:300], token)}
    except (urllib.error.URLError, TimeoutError) as e:
        return False, {"error": ocultar(e, token)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probar", action="store_true", help="manda un mensaje de prueba")
    ap.add_argument("--simular", action="store_true", help="muestra el texto sin mandar")
    ap.add_argument("--fecha", help="fecha de los datos (por defecto, hoy UTC)")
    a = ap.parse_args()

    cfg = leer_config()
    token = cfg.get("TELEGRAM_TOKEN", "")
    chat = cfg.get("TELEGRAM_CHAT_ID", "")
    # FALTAN LAS CREDENCIALES -> NO ES UN ERROR.
    # En GitHub Actions los secretos son opcionales: si no estan configurados,
    # esta etapa no tiene nada que hacer y salir con 1 marcaba en rojo una
    # corrida que estaba bien (paso el 10/12). Se sale con 0 y se explica.
    if not token:
        print("[SALTEADO] sin TELEGRAM_TOKEN: no se mandan avisos por Telegram.")
        print("           Si los querés, cargá el secreto TELEGRAM_TOKEN en")
        print("           Settings -> Secrets and variables -> Actions.")
        return 0
    if not chat:
        print("[SALTEADO] sin TELEGRAM_CHAT_ID: no se manda nada.")
        return 0

    if a.probar:
        texto = ("✅ <b>MarketMax</b>\n\n"
                 "El bot quedó conectado. Cada mañana, después de actualizar "
                 "los precios, te va a avisar acá cuando un producto de tu "
                 "campanita baje de precio o tenga oferta.")
        if a.simular:
            print(texto)
            return 0
        ok, r = enviar(token, chat, texto)
        print("enviado" if ok else f"fallo: {r}")
        return 0 if ok else 1

    fecha = a.fecha or date.today().isoformat()
    avisos = leer_avisos(fecha)
    if not avisos:
        print(f"sin avisos registrados para {fecha}: no se manda nada.")
        return 0

    texto = armar_mensaje(fecha, avisos)
    print(f"{len(avisos)} aviso(s) para {fecha}")
    if a.simular:
        print()
        print(texto)
        return 0

    ok, r = enviar(token, chat, texto)
    if ok:
        print("mensaje enviado al grupo")
        return 0
    print(f"[ERROR] Telegram respondio: {r}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
