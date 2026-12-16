# -*- coding: utf-8 -*-
r"""Prepara el entorno para correr los scrapers en un runner limpio.

POR QUE EXISTE:
En la PC de casa hay `config.json` y `jumbo_session.json`, y ninguno esta en git
(llevan datos de sesion). En GitHub Actions no hay nada de eso: el runner arranca
limpio y los scrapers se quedarian sin sucursal. Sin configuracion, VEA devuelve
precios de otra region y Jumbo avisa que su stock no es de Mendoza.

QUE GENERA:
  - config.json    con la sucursal de Mendoza (valores fijos, no secretos)
  - jumbo_session  solo si el secreto JUMBO_SESSION existe; si no, se sigue
                   (Jumbo avisa y da precios sin discriminar sucursal)
  - config.txt     solo si estan los secretos de Telegram

Los valores de Mendoza NO son secretos: son una direccion (el punto de retiro).
Verificado el 9/12: con este config, el Tomate Cherry da $6.790 y con stock,
igual que la web. Lo que si hay que tratar como secreto es el token de Telegram
y, cuando exista, la cookie de sesion de Jumbo.
"""
import base64
import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# Punto de retiro de Mendoza usado por los scrapers de VEA y Jumbo.
# Viene codificado tal cual lo devuelve VTEX en `regionId`; se deja asi porque
# es como lo espera el segmento.
REGION_MENDOZA = "U1cjanVtYm9hcmdlbnRpbmF2MTcxc2FybWllbnRveWFsZW4="
CANAL = "34"

# Sucursal de COTO de la que se lee el stock. En el catalogo viene como el sufijo
# de `record_id` ("00000446-00000446-200" -> 200). COTO lo usa para armar el
# atributo `product.sDisp_<id>`; con un id equivocado TODOS los productos quedan
# sin stock y la etapa falla con "39.187 filas pero 0 con stock" — que es
# exactamente lo que paso en el primer intento con "1".
COTO_STORE_ID = "200"


def segmento(region_id=REGION_MENDOZA, canal=CANAL):
    """La cookie `vtex_segment`: base64 del JSON con la sucursal elegida."""
    datos = {
        "channel": canal,
        "regionId": region_id,
        "currencyCode": "ARS",
        "countryCode": "ARG",
        "cultureInfo": "es-AR",
        "channelPrivacy": "public",
    }
    return base64.b64encode(json.dumps(datos).encode()).decode()


def escribir_config():
    cfg = {
        "vea_regionId": REGION_MENDOZA,
        "vea_salesChannel": CANAL,
        "vea_segment_cookie": segmento(),
        "coto_storeId": COTO_STORE_ID,
    }
    ruta = RAIZ / "config.json"
    ruta.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    print(f"[env] config.json escrito ({len(cfg['vea_segment_cookie'])} chars de cookie)")


def escribir_sesion_jumbo():
    """La cookie de sesion de Jumbo, si esta como secreto.

    Sin ella Jumbo igual scrapea, pero avisa que el stock puede no ser el de
    Mendoza. No se aborta: es mejor traer precios sin sucursal que no traer nada.
    """
    crudo = os.environ.get("JUMBO_SESSION", "").strip()
    if not crudo:
        print("[env] sin secreto JUMBO_SESSION: Jumbo correra sin sesion")
        return
    destino = RAIZ / "JUMBO" / "jumbo_session.json"
    try:
        json.loads(crudo)
        destino.write_text(crudo, encoding="utf-8")
    except ValueError:
        # Se acepta la cookie pelada (solo el valor de vtex_session).
        datos = {"cookies": [{"name": "vtex_session", "value": crudo}]}
        destino.write_text(json.dumps(datos), encoding="utf-8")
    print(f"[env] jumbo_session.json escrito ({len(crudo)} chars)")


def escribir_config_txt():
    """Token y chat de Telegram. Sin esto no se mandan avisos (no es un error)."""
    token = os.environ.get("TELEGRAM_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat:
        print("[env] sin TELEGRAM_TOKEN/TELEGRAM_CHAT_ID: no se mandaran avisos")
        return
    lineas = [f"TELEGRAM_TOKEN={token}", f"TELEGRAM_CHAT_ID={chat}"]
    bot = os.environ.get("TELEGRAM_BOT", "").strip()
    if bot:
        lineas.append(f"TELEGRAM_BOT={bot}")
    (RAIZ / "config.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print("[env] config.txt escrito")


def escribir_accesos_y_worker():
    """`acceso.txt` y `worker_url.txt` en Actions (seccion 73).

    En la PC esos dos archivos existen (gitignored) y `build_paquete.py` los
    lee para meter el codigo de cada perfil y la URL del Worker en el paquete.
    En Actions NO existen, asi que el paquete que publica el Release sale sin
    `accesos` ni `alertas_worker_url` y la PC que se actualiza pierde "Subir
    alertas" y "Probar Telegram".

    Se cargan como:
      - ACCESOS_JSON (secreto): lineas "usuario-codigo" (una por linea).
      - WORKER_URL (variable): https://<worker>.workers.dev
    """
    acc = os.environ.get("ACCESOS_JSON", "").strip()
    if acc:
        (RAIZ / "acceso.txt").write_text(acc + "\n", encoding="utf-8")
        print(f"[env] acceso.txt escrito ({len(acc.splitlines())} lineas)")
    else:
        print("[env] sin ACCESOS_JSON: el paquete no va a traer codigos de acceso")
    url = os.environ.get("WORKER_URL", "").strip()
    if url:
        (RAIZ / "worker_url.txt").write_text(url + "\n", encoding="utf-8")
        print("[env] worker_url.txt escrito")
    else:
        print("[env] sin WORKER_URL: el paquete no va a traer la URL del Worker")


def sembrar_archivos_del_repo():
    """Copia a la base lo que el repo comparte entre PC y Actions (seccion 71).

    En Actions la base nace de cero: sin esto, `telegram_chats` (a que chat
    va cada aviso) y `notificaciones` (que producto vigila cada uno) no
    existen y el envio diario no tiene a quien avisar.
    """
    # 1. Chats de Telegram: `telegram_chats.json` -> tabla telegram_chats.
    import sqlite3
    from datetime import datetime, timezone
    db = RAIZ / "db" / "marketmax.db"
    chats = RAIZ / "telegram_chats.json"
    if chats.exists() and db.exists():
        try:
            d = json.loads(chats.read_text(encoding="utf-8"))
            con = sqlite3.connect(str(db))
            con.executescript(
                "CREATE TABLE IF NOT EXISTS telegram_chats ("
                "chat_id TEXT PRIMARY KEY, user_id INTEGER, tipo TEXT, "
                "titulo TEXT, creado_en TEXT NOT NULL)")
            for chat_id, v in (d or {}).items():
                uid = v.get("user_id")
                # OJO: el `user_id` del JSON es el id de la base de la PC. En
                # el runner la base nace de cero y los ids son OTROS (mama
                # puede ser 1 en vez de 3). Si el JSON trae `usuario`, se
                # busca por nombre; asi el chat apunta a la persona correcta.
                nombre = (v.get("usuario") or "").strip().lower()
                if nombre:
                    f = con.execute(
                        "SELECT id FROM users WHERE username = ?", (nombre,)).fetchone()
                    if f:
                        uid = f[0]
                    else:
                        print(f"[env] AVISO: el chat {chat_id} apunta a "
                              f"'{nombre}', que no existe en esta base")
                        uid = None
                con.execute(
                    "INSERT INTO telegram_chats (chat_id, user_id, tipo, titulo, creado_en) "
                    "VALUES (?, ?, ?, ?, ?) "
                    "ON CONFLICT(chat_id) DO UPDATE SET user_id=excluded.user_id, "
                    "tipo=excluded.tipo, titulo=excluded.titulo",
                    (str(chat_id), uid, v.get("tipo"), v.get("titulo"),
                     datetime.now(timezone.utc).isoformat()))
            con.commit()
            con.close()
            print(f"[env] telegram_chats: {len(d)} chat(s)")
        except Exception as e:  # noqa: BLE001
            print(f"[env] AVISO no se pudieron cargar los chats: {e}")

    # 2. Alertas del paquete: `alertas_usuarios.json` -> users + notificaciones.
    #    OJO: en este momento la base todavia no tiene tablas (load.py las
    #    crea recien en el scraping). load.py lo vuelve a llamar al final;
    #    aca se omite si falta `users`.
    if (RAIZ / "alertas_usuarios.json").exists() and db.exists():
        try:
            import sys as _s
            _s.path.insert(0, str(RAIZ / "utils"))
            from importar_alertas import importar as _imp
            con = sqlite3.connect(str(db))
            con.row_factory = sqlite3.Row
            hay = con.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'"
            ).fetchone()
            if hay:
                _imp(con, RAIZ / "alertas_usuarios.json")
            con.close()
        except Exception as e:  # noqa: BLE001
            print(f"[env] AVISO no se pudieron importar las alertas: {e}")


def main():
    escribir_config()
    escribir_sesion_jumbo()
    escribir_config_txt()
    escribir_accesos_y_worker()
    sembrar_archivos_del_repo()
    # ÁTOMO POR EL TÚNEL DE CASA.
    # El sitio le bloquea la IP al runner (corta el puerto 443). Si hay un
    # túnel configurado (ATOMO_PROXY_URL + ATOMO_PROXY_TOKEN), Atomo.py sale
    # por la PC de casa y Átomo lo deja pasar. Sin túnel corre directo, como
    # siempre. La URL del quick tunnel CAMBIA en cada reinicio: la actualiza
    # utils/tunel_atomo.py en los secretos del repo.
    url_tunel = os.environ.get("ATOMO_PROXY_URL", "").strip()
    tok_tunel = os.environ.get("ATOMO_PROXY_TOKEN", "").strip()
    if url_tunel and tok_tunel:
        print(f"[env] Átomo por el túnel de casa: {url_tunel}")
    elif url_tunel or tok_tunel:
        print("[env] AVISO: falta ATOMO_PROXY_URL o ATOMO_PROXY_TOKEN;"
              " Átomo va directo y puede quedar bloqueado")
    else:
        print("[env] sin túnel de Átomo: corre directo (puede quedar bloqueado"
              " desde IPs de Actions)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
