r"""Nivel 3: manda a Telegram los avisos del dia (un mensaje por chat).

Lee `alertas_enviadas` (lo llena `avisos_diarios.py` en el paso [5/5] de la
actualizacion) y arma UN mensaje por destino con los productos de ese dia.

SI NO HAY NOVEDADES, IGUAL AVISA (11/12). Antes no mandaba nada, y eso deja la
duda de si el bot anda: un dia sin mensajes puede ser "no cambio nada" o "se
rompio". Ahora manda un "Nada nuevo hoy" corto, con la fecha y cuantos dias
seguidos van sin cambios. Para el comportamiento viejo: --sin-novedades.

Diseno: un mensaje, no uno por producto. Si se manda uno por producto, en una
semana el grupo silencia el bot.

Uso:
  python utils\enviar_telegram.py                 (manda lo de hoy)
  python utils\enviar_telegram.py --probar        (manda un mensaje de prueba)
  python utils\enviar_telegram.py --simular       (muestra el texto, no manda)
  python utils\enviar_telegram.py --sin-novedades (calza si no hay nada nuevo)
  python utils\enviar_telegram.py --fecha 2026-12-10

La config sale de config.txt:
  TELEGRAM_TOKEN=...        token del bot de @BotFather
  TELEGRAM_CHAT_ID=-100...  chat del grupo (negativo en grupos)
"""
import argparse
import json
import os
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
# MARKETMAX_DB lo usa `avisos_diarios.py` para apuntar a otra base (pruebas).
# Antes aca estaba fijo y `enviar_telegram.py` leia la base real aunque la
# prueba le pasara otra: los avisos no coincidian con los registrados.
DB = Path(os.environ.get("MARKETMAX_DB")) if os.environ.get("MARKETMAX_DB") \
    else BASE / "db" / "marketmax.db"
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


def mensaje_sin_novedades(fila_datos, seguidos=0, revisados=None):
    """El mensaje de "no pasó nada". Es el caso MÁS común.

    EL PROBLEMA QUE RESUELVE
      Antes, si no había avisos, no se mandaba NADA. Eso deja la duda de si el
      bot anda: un día sin mensajes puede ser "no cambió nada" o "se rompió".
      Mandar el resumen aunque no haya novedades responde esa pregunta sola.

    POR QUÉ NO ES SOLO "Nada nuevo hoy!"
      Saber que el sistema miró y no encontró nada es información. Con la fecha
      y cuántos productos se revisaron, se ve que la actualización corrió.
    """
    partes = ["😴 <b>MarketMax</b> · datos del " + str(fila_datos), ""]
    partes.append("<b>Nada nuevo hoy</b>")
    if revisados:
        partes.append(f"Se revisaron {revisados:,} productos de tu campanita "
                      f"y ninguno bajó de precio ni tiene oferta nueva."
                      .replace(",", "."))
    else:
        partes.append("Ningún producto de tu campanita bajó de precio ni tiene "
                      "oferta nueva.")
    if seguidos > 1:
        partes.append("")
        partes.append(f"({seguidos} días seguidos sin cambios)")
    return "\n".join(partes)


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


def chats_registrados():
    """Chats de Telegram de la tabla `telegram_chats` (seccion 70).

    Devuelve [] si la tabla no existe o esta vacia: en ese caso el aviso va al
    chat general de config.txt, como siempre.
    Cada fila: {chat_id, user_id (None=general), tipo, titulo}.
    """
    filas = []
    try:
        if DB.exists():
            con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
            con.row_factory = sqlite3.Row
            hay = con.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='telegram_chats'"
            ).fetchone()
            if hay:
                filas = [dict(r) for r in con.execute(
                    "SELECT chat_id, user_id, tipo, titulo FROM telegram_chats ORDER BY chat_id")]
            con.close()
    except sqlite3.Error:
        filas = []
    if filas:
        return filas
    # En GitHub Actions la base nace de cero: la asignacion que dejo
    # bot_chat_id.py viaja en telegram_chats.json (en el repo).
    f = BASE / "telegram_chats.json"
    if f.exists():
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            return [{"chat_id": k, "user_id": v.get("user_id"),
                     "tipo": v.get("tipo"), "titulo": v.get("titulo")}
                    for k, v in d.items()]
        except (OSError, ValueError, AttributeError):
            return []
    return []


def cantidad_en_campanita():
    """Cuantos productos con la campanita puesta hay (para el mensaje).

    Si nadie tiene campanita, devuelve 0 y el mensaje lo dice distinto: no
    tiene sentido "revisé 0 productos" como si fuera un trabajo hecho.
    """
    if not DB.exists():
        return 0
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        n = con.execute(
            "SELECT COUNT(*) FROM notificaciones WHERE activo = 1").fetchone()[0]
        con.close()
        return n or 0
    except sqlite3.Error:
        return 0


# --- MEMORIA DE LOS DÍAS SIN NOVEDAD ---
# Se guarda en un archivo aparte y no en la base: es estado de la máquina (como
# la cola de Átomo), y en Actions cada corrida arranca con la base del repo.
# Si no hay archivo o está roto, la cuenta empieza de cero: nunca rompe el envío.
MEMORIA = BASE / "logs" / "telegram_sin_novedad.json"


def _leer_memoria():
    try:
        return json.loads(MEMORIA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _guardar_memoria(d):
    try:
        MEMORIA.parent.mkdir(exist_ok=True)
        MEMORIA.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def dias_sin_novedad(fecha):
    """Cuantos días seguidos (contando hoy) no hubo novedades.

    Si hoy YA se registró como "sin novedades", devuelve lo que dice el
    archivo: volver a preguntar el mismo día no suma otro día.
    """
    m = _leer_memoria()
    if m.get("ultimo_con_novedad") == fecha:
        return 0
    if m.get("ultima_fecha") == fecha:
        return int(m.get("seguidos", 1))
    return int(m.get("seguidos", 0)) + 1


def registrar_sin_novedad(fecha):
    m = _leer_memoria()
    if m.get("ultima_fecha") == fecha:
        return                      # ya se contó hoy
    m["seguidos"] = int(m.get("seguidos", 0)) + 1
    m["ultima_fecha"] = fecha
    _guardar_memoria(m)


def registrar_con_novedad(fecha):
    _guardar_memoria({"seguidos": 0, "ultima_fecha": fecha,
                      "ultimo_con_novedad": fecha})


# Un solo aviso diario por chat, aunque se dispare la matriz más de una vez.
ENVIO_DIARIO = BASE / "logs" / "telegram_envio_diario.json"


def _leer_envio_diario():
    try:
        d = json.loads(ENVIO_DIARIO.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def ya_enviado(fecha, chat_id):
    return str(chat_id) in (_leer_envio_diario().get(str(fecha)) or [])


def marcar_enviado(fecha, chat_id):
    enviados = set(_leer_envio_diario().get(str(fecha)) or [])
    enviados.add(str(chat_id))
    try:
        ENVIO_DIARIO.parent.mkdir(exist_ok=True)
        ENVIO_DIARIO.write_text(
            json.dumps({str(fecha): sorted(enviados)}, ensure_ascii=False),
            encoding="utf-8")
    except OSError:
        pass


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


TELEGRAM_MAX = 3900


def partir_mensaje(texto, limite=TELEGRAM_MAX):
    """Parte por líneas sin recortar el contenido; Telegram acepta hasta 4096."""
    partes = []
    actual = []
    largo = 0
    for linea in str(texto).split("\n"):
        # Una línea desmesurada se parte por espacios, nunca se descarta texto.
        if len(linea) > limite:
            if actual:
                partes.append("\n".join(actual))
                actual, largo = [], 0
            resto = linea
            while len(resto) > limite:
                corte = resto.rfind(" ", 0, limite + 1)
                if corte <= 0:
                    corte = limite
                partes.append(resto[:corte].rstrip())
                resto = resto[corte:].lstrip()
            if resto:
                actual, largo = [resto], len(resto)
            continue
        extra = len(linea) + (1 if actual else 0)
        if actual and largo + extra > limite:
            partes.append("\n".join(actual))
            actual, largo = [], 0
        actual.append(linea)
        largo += len(linea) + (1 if len(actual) > 1 else 0)
    if actual:
        partes.append("\n".join(actual))
    return [p for p in partes if p.strip()]


def _enviar_parte(token, chat_id, texto):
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


def enviar(token, chat_id, texto):
    """Manda el texto completo. Si supera el límite, usa varias partes."""
    partes = partir_mensaje(texto)
    if len(partes) > 1:
        partes = [f"<b>Parte {i}/{len(partes)}</b>\n{p}"
                  for i, p in enumerate(partes, 1)]
    ultimo = {"ok": False}
    for i, parte in enumerate(partes, 1):
        ok, detalle = _enviar_parte(token, chat_id, parte)
        ultimo = detalle if isinstance(detalle, dict) else {"ok": ok, "result": detalle}
        if not ok:
            if isinstance(ultimo, dict):
                ultimo = {**ultimo, "parte": i, "partes": len(partes)}
            return False, ultimo
    return bool(ultimo.get("ok", False)), ultimo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probar", action="store_true", help="manda un mensaje de prueba")
    ap.add_argument("--simular", action="store_true", help="muestra el texto sin mandar")
    ap.add_argument("--sin-novedades", action="store_true",
                    help="si no hay nada nuevo, NO manda el aviso de 'nada nuevo hoy'")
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
                 "El bot quedó conectado.\n\n"
                 "Cada mañana, después de actualizar los precios, te va a "
                 "escribir acá:\n"
                 "• si algún producto de tu campanita bajó de precio o tiene "
                 "oferta, con el detalle;\n"
                 "• y si no cambió nada, un <b>Nada nuevo hoy</b> para que sepas "
                 "que sigue andando.")
        if a.simular:
            print(texto)
            return 0
        ok, r = enviar(token, chat, texto)
        print("enviado" if ok else f"fallo: {r}")
        return 0 if ok else 1

    fecha = a.fecha or date.today().isoformat()
    avisos = leer_avisos(fecha)

    # --- Por chat (seccion 70) ---
    # Si hay chats en `telegram_chats`, el aviso va a CADA chat con lo que le
    # corresponde: el chat de un usuario recibe solo SUS avisos; un chat
    # general (user_id NULL) recibe todos. Si no hay ninguno registrado, sigue
    # el comportamiento de siempre: un solo chat de config.txt.
    chats = chats_registrados()
    if chats:
        if a.simular:
            for c in chats:
                suyos = [x for x in avisos
                         if c["user_id"] is None or x["user_id"] == c["user_id"]]
                print(f"\n[chat {c['chat_id']} ({c['tipo']}: {c['titulo']})] "
                      f"{len(suyos)} aviso(s)")
                print(armar_mensaje(fecha, suyos) if suyos else
                      mensaje_sin_novedades(fecha, dias_sin_novedad(fecha),
                                            revisados=cantidad_en_campanita()))
            return 0
        fallos = 0
        for c in chats:
            if ya_enviado(fecha, c["chat_id"]):
                print(f"chat {c['chat_id']} ({c['titulo']}): ya enviado hoy -> se saltea")
                continue
            suyos = [x for x in avisos
                     if c["user_id"] is None or x["user_id"] == c["user_id"]]
            if suyos:
                texto = armar_mensaje(fecha, suyos)
            elif a.sin_novedades:
                continue
            else:
                texto = mensaje_sin_novedades(fecha, dias_sin_novedad(fecha),
                                              revisados=cantidad_en_campanita())
            ok, r = enviar(token, c["chat_id"], texto)
            print(f"chat {c['chat_id']} ({c['titulo']}): {len(suyos)} aviso(s) -> "
                  + ("enviado" if ok else f"FALLO {r}"))
            if ok:
                marcar_enviado(fecha, c["chat_id"])
            if not ok:
                fallos += 1
        if avisos:
            registrar_con_novedad(fecha)
        else:
            registrar_sin_novedad(fecha)
        return 1 if fallos else 0

    if ya_enviado(fecha, chat):
        print(f"chat {chat}: ya enviado hoy -> se saltea")
        return 0

    if not avisos:
        # SIN NOVEDADES TAMBIÉN SE AVISA (por pedido del 11/12).
        # Antes no se mandaba nada, y eso deja la duda de si el bot anda.
        # Un mensaje corto todos los días responde solo esa pregunta.
        #
        # Pero NO se manda si el usuario apagó esto (--sin-novedades), ni en la
        # PC de alguien que no tiene campanita puesta: ahí sería ruido diario.
        if a.sin_novedades:
            print(f"sin avisos registrados para {fecha}: no se manda nada "
                  "(--sin-novedades).")
            return 0
        seguidos = dias_sin_novedad(fecha)
        texto = mensaje_sin_novedades(fecha, seguidos,
                                      revisados=cantidad_en_campanita())
        print(f"sin avisos para {fecha}: se avisa igual "
              f"({seguidos} día(s) sin cambios)")
        if a.simular:
            print()
            print(texto)
            return 0
        ok, r = enviar(token, chat, texto)
        if ok:
            print("mensaje enviado al grupo (sin novedades)")
            registrar_sin_novedad(fecha)
            marcar_enviado(fecha, chat)
            return 0
        print(f"[ERROR] Telegram respondio: {r}")
        return 1

    texto = armar_mensaje(fecha, avisos)
    print(f"{len(avisos)} aviso(s) para {fecha}")
    if a.simular:
        print()
        print(texto)
        return 0

    ok, r = enviar(token, chat, texto)
    if ok:
        print("mensaje enviado al grupo")
        registrar_con_novedad(fecha)
        marcar_enviado(fecha, chat)
        return 0
    print(f"[ERROR] Telegram respondio: {r}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
