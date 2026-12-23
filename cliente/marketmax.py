r"""MarketMax local: sirve la página y guarda las cuentas junto al .exe.

El navegador no escribe archivos. `MarketMax.exe` atiende solo en 127.0.0.1,
verifica usuario y contraseña, y es el único que lee o escribe `cuentas.json`
en la carpeta del ejecutable. El catálogo público se actualiza por separado:
nunca se mezcla con las cuentas ni con sus datos.

Uso:
  MarketMax.exe                 inicia el servicio y abre el navegador
  MarketMax.exe --no-abrir      inicia el servicio sin abrir el navegador
  MarketMax.exe --sin-red       no consulta GitHub al iniciar
"""
import argparse
import hashlib
import hmac
import html
import io
import json
import os
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
import zipfile
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

REPO = "Jhonn1305/marketmax"
API_RELEASES = os.environ.get(
    "MARKETMAX_RELEASES_API", f"https://api.github.com/repos/{REPO}/releases")
FROZEN = getattr(sys, "frozen", False)
AQUI = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
HTML = AQUI / "MarketMax.html"
CUENTAS = AQUI / "cuentas.json"
VERSION = AQUI / "version.json"
BLOQUEO = threading.RLock()
RESET_ACTIVO = None
SCRYPT = {"n": 2 ** 14, "r": 8, "p": 1}
PRIVADOS = ("perfiles", "accesos", "alertas_worker_url", "telegram_ping_url",
            "perfil_preferido")


def log(msg=""):
    print(msg, flush=True)


# ------------------------------------------------------------------ cuentas
def _scrypt(password, sal, n, r, p):
    return hashlib.scrypt(
        password.encode("utf-8"), salt=sal, n=n, r=r, p=p,
        maxmem=64 * 1024 * 1024, dklen=32).hex()


def nueva_clave(password, usuario):
    sal = secrets.token_bytes(16)
    return {"sal": sal.hex(), "hash": _scrypt(password, sal, **SCRYPT), **SCRYPT}


def verificar_clave(usuario, password, datos):
    try:
        sal = bytes.fromhex(datos["sal"])
        esperado = datos["hash"]
        actual = _scrypt(password, sal, int(datos["n"]), int(datos["r"]),
                         int(datos["p"]))
        return hmac.compare_digest(actual, esperado)
    except (KeyError, ValueError, TypeError):
        return False


def _cuentas_vacio():
    return {"version": 1, "accounts": {}, "sessions": {}}


def cargar_cuentas():
    with BLOQUEO:
        if not CUENTAS.exists():
            return _cuentas_vacio()
        datos = json.loads(CUENTAS.read_text(encoding="utf-8"))
        if not isinstance(datos, dict) or not isinstance(datos.get("accounts"), dict):
            raise ValueError("cuentas.json inválido")
        datos.setdefault("sessions", {})
        ahora = time.time()
        datos["sessions"] = {
            k: v for k, v in datos["sessions"].items()
            if isinstance(v, dict) and float(v.get("expira", 0)) > ahora
        }
        return datos


def guardar_cuentas(datos):
    with BLOQUEO:
        CUENTAS.parent.mkdir(parents=True, exist_ok=True)
        temporal = CUENTAS.with_name(CUENTAS.name + ".tmp")
        temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=1),
                            encoding="utf-8")
        os.replace(temporal, CUENTAS)


def _digest_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _buscar_usuario(accounts, pedido):
    pedido = str(pedido or "").strip().lower()
    for nombre in accounts:
        if nombre.lower() == pedido:
            return nombre
    return None


def _registrar_remoto(usuario, codigo):
    """Avisa al Worker el hash del codigo de acceso de una cuenta local."""
    try:
        cfg = dict(cargar_cuentas().get("config") or {})
        base = str(cfg.get("worker_url") or "").strip().rstrip("/")
        if not base or not codigo:
            return False
        req = urllib.request.Request(
            base + "/cuentas/registrar",
            data=json.dumps({"usuario": usuario, "codigo": codigo}).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json",
                     "User-Agent": "MarketMax"},
            method="POST")
        with urllib.request.urlopen(req, timeout=15) as r:
            datos = json.loads(r.read().decode("utf-8"))
        return bool(isinstance(datos, dict) and datos.get("ok"))
    except (OSError, ValueError, urllib.error.URLError, TimeoutError):
        return False


def login(usuario, password):
    with BLOQUEO:
        datos = cargar_cuentas()
        nombre = _buscar_usuario(datos["accounts"], usuario)
        cuenta = datos["accounts"].get(nombre) if nombre else None
        if not cuenta or not verificar_clave(nombre, str(password or ""), cuenta):
            return None
        cfg = datos.setdefault("config", {})
        accesos = cfg.setdefault("accesos", {})
        codigo = accesos.get(nombre)
        if not codigo:
            codigo = nombre + "-" + secrets.token_urlsafe(32)
            accesos[nombre] = codigo
            cuenta["remoto_pendiente"] = True
        if cuenta.get("remoto_pendiente"):
            if _registrar_remoto(nombre, codigo):
                cuenta.pop("remoto_pendiente", None)
            else:
                cuenta["remoto_pendiente"] = True
            guardar_cuentas(datos)
        token = secrets.token_urlsafe(32)
        datos["sessions"][_digest_token(token)] = {
            "usuario": nombre, "expira": time.time() + 30 * 24 * 3600}
        guardar_cuentas(datos)
        return {"token": token, "username": nombre, "recordar": True,
                "local": True, "modo": "local"}


def registrar(usuario, password):
    """Crea una cuenta local nueva, con el mismo estado vacio que las demas."""
    nombre = str(usuario or "").strip().lower()
    clave = str(password or "")
    if len(nombre) < 3 or len(nombre) > 32:
        return 400, {"error": "El usuario debe tener entre 3 y 32 caracteres"}
    if not re.fullmatch(r"[a-z0-9._]+", nombre):
        return 400, {"error": "Solo letras, números, punto y guion bajo"}
    if len(clave) < 6:
        return 400, {"error": "La contraseña debe tener al menos 6 caracteres"}
    if len(clave) > 200:
        return 400, {"error": "La contraseña es demasiado larga"}
    with BLOQUEO:
        datos = cargar_cuentas()
        if _buscar_usuario(datos["accounts"], nombre):
            return 409, {"error": "Ese usuario ya existe"}
        cuenta = nueva_clave(clave, nombre)
        cuenta["estado"] = {
            "favoritos": [], "alertas": [], "manuales": [], "locales": [],
            "config": {"en_rankings": True, "en_comparaciones": True, "ocultos": False},
            "compras": [], "bandeja": [], "listas_vacias": [], "inv_super": {},
            "carrito": [],
        }
        config = datos.setdefault("config", {})
        config.setdefault("accesos", {})[nombre] = nombre + "-" + secrets.token_urlsafe(32)
        cuenta["remoto_pendiente"] = True
        datos["accounts"][nombre] = cuenta
        guardar_cuentas(datos)
    sesion = login(nombre, clave)
    if sesion is None:
        return 500, {"error": "No se pudo iniciar la sesión nueva"}
    return 200, sesion


def usuario_de_token(token):
    if not token:
        return None
    with BLOQUEO:
        datos = cargar_cuentas()
        sesion = datos["sessions"].get(_digest_token(token))
        if not sesion or float(sesion.get("expira", 0)) <= time.time():
            return None
        nombre = sesion.get("usuario")
        return nombre if nombre in datos["accounts"] else None


def cerrar_sesion(token):
    if not token:
        return
    with BLOQUEO:
        datos = cargar_cuentas()
        if datos["sessions"].pop(_digest_token(token), None) is not None:
            guardar_cuentas(datos)


def leer_estado(token):
    nombre = usuario_de_token(token)
    if not nombre:
        return None
    with BLOQUEO:
        datos = cargar_cuentas()
        cuenta = datos["accounts"][nombre]
        cfg = datos.setdefault("config", {})
        accesos = cfg.setdefault("accesos", {})
        codigo = accesos.get(nombre)
        cambio = False
        if not codigo:
            codigo = nombre + "-" + secrets.token_urlsafe(32)
            accesos[nombre] = codigo
            cuenta["remoto_pendiente"] = True
            cambio = True
        if cuenta.get("remoto_pendiente"):
            if _registrar_remoto(nombre, codigo):
                cuenta.pop("remoto_pendiente", None)
            cambio = True
        if cambio:
            guardar_cuentas(datos)
        return json.loads(json.dumps(cuenta.get("estado", {})))


def guardar_estado(token, estado):
    nombre = usuario_de_token(token)
    if not nombre:
        return False
    if not isinstance(estado, dict):
        return False
    with BLOQUEO:
        datos = cargar_cuentas()
        datos["accounts"][nombre]["estado"] = estado
        guardar_cuentas(datos)
    return True


def probar_telegram(token):
    """Pide al Worker que mande el pong. El código no sale del proceso del EXE."""
    nombre = usuario_de_token(token)
    if not nombre:
        return 401, {"ok": False, "error": "Ingresá para continuar"}
    with BLOQUEO:
        cfg = dict(cargar_cuentas().get("config") or {})
    base = str(cfg.get("worker_url") or "").strip().rstrip("/")
    codigo = (cfg.get("accesos") or {}).get(nombre)
    if not base:
        return 503, {"ok": False,
                     "error": "Este paquete no trae la URL del Worker para probar Telegram."}
    if not codigo:
        return 400, {"ok": False,
                     "error": "Este paquete no trae tu código de acceso para probar Telegram."}
    if base.endswith("/alertas"):
        base = base[:-len("/alertas")]
    req = urllib.request.Request(
        base + "/probar",
        data=json.dumps({"codigo": codigo}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json",
                 "User-Agent": "MarketMax"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            status, cuerpo = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, cuerpo = e.code, e.read()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 502, {"ok": False, "error": "No se pudo llegar al Worker: " + str(e)}
    try:
        datos = json.loads(cuerpo.decode("utf-8"))
        if not isinstance(datos, dict):
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        return 502, {"ok": False, "error": "El Worker respondió algo inválido"}
    return status, {"ok": bool(datos.get("ok")), "pong": bool(datos.get("pong")),
                    "error": None if datos.get("ok") else (
                        datos.get("error") or "Telegram no aceptó el mensaje")}


def publicar_alertas(token):
    """Sube al Worker las alertas de la cuenta de esta sesión."""
    nombre = usuario_de_token(token)
    if not nombre:
        return 401, {"ok": False, "error": "Ingresá para continuar"}
    with BLOQUEO:
        datos = cargar_cuentas()
        cfg = dict(datos.get("config") or {})
        estado = datos["accounts"][nombre].get("estado") or {}
        alertas = [str(e) for e in (estado.get("alertas") or [])]
    base = str(cfg.get("worker_url") or "").strip().rstrip("/")
    codigo = (cfg.get("accesos") or {}).get(nombre)
    if not base:
        return 503, {"ok": False,
                     "error": "Este paquete no trae la URL para subir alertas."}
    if not codigo:
        return 400, {"ok": False,
                     "error": "Este paquete no trae tu código de acceso para subir alertas."}
    if base.endswith("/alertas"):
        base = base[:-len("/alertas")]
    req = urllib.request.Request(
        base + "/alertas",
        data=json.dumps({"codigo": codigo, "alertas": alertas}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json",
                 "User-Agent": "MarketMax"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            status, cuerpo = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, cuerpo = e.code, e.read()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 502, {"ok": False, "error": "No se pudo llegar al Worker: " + str(e)}
    try:
        respuesta = json.loads(cuerpo.decode("utf-8"))
        if not isinstance(respuesta, dict):
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        return 502, {"ok": False, "error": "El Worker respondió algo inválido"}
    if respuesta.get("ok"):
        return 200, {"ok": True, "usuario": respuesta.get("usuario") or nombre,
                     "alertas": int(respuesta.get("alertas") or 0)}
    return status, {"ok": False,
                    "error": respuesta.get("error") or "No se pudieron subir las alertas."}


def cambiar_clave(token, actual, nueva):
    """Cambia la contraseña de la cuenta de la sesión y cierra sus sesiones."""
    nombre = usuario_de_token(token)
    if not nombre:
        return 401, {"ok": False, "error": "Ingresá para continuar"}
    actual, nueva = str(actual or ""), str(nueva or "")
    if len(nueva) < 8:
        return 400, {"ok": False, "error": "La contraseña nueva debe tener al menos 8 caracteres."}
    if len(nueva) > 200:
        return 400, {"ok": False, "error": "La contraseña nueva es demasiado larga."}
    if actual == nueva:
        return 400, {"ok": False, "error": "La contraseña nueva debe ser distinta de la actual."}
    with BLOQUEO:
        datos = cargar_cuentas()
        cuenta = datos["accounts"][nombre]
        if not verificar_clave(nombre, actual, cuenta):
            return 400, {"ok": False, "error": "La contraseña actual no es correcta."}
        cuenta.update(nueva_clave(nueva, nombre))
        datos["sessions"] = {
            k: v for k, v in datos["sessions"].items()
            if v.get("usuario") != nombre
        }
        guardar_cuentas(datos)
    return 200, {"ok": True}


def restablecer_local(token, nueva, repetir):
    """Cambia la clave desde el modo --restablecer, sin pedir la anterior."""
    global RESET_ACTIVO
    if (RESET_ACTIVO is None or RESET_ACTIVO.get("usado") or
            not hmac.compare_digest(str(token or ""), RESET_ACTIVO["token"])):
        return 403, {"ok": False, "error": "El enlace de restablecimiento no es válido o ya se usó."}
    nueva, repetir = str(nueva or ""), str(repetir or "")
    if len(nueva) < 8:
        return 400, {"ok": False, "error": "La contraseña nueva debe tener al menos 8 caracteres."}
    if len(nueva) > 200:
        return 400, {"ok": False, "error": "La contraseña nueva es demasiado larga."}
    if nueva != repetir:
        return 400, {"ok": False, "error": "Las dos contraseñas no coinciden."}
    with BLOQUEO:
        datos = cargar_cuentas()
        nombre = RESET_ACTIVO["usuario"]
        cuenta = datos["accounts"].get(nombre)
        if not cuenta:
            return 404, {"ok": False, "error": "La cuenta ya no existe en cuentas.json."}
        cuenta.update(nueva_clave(nueva, nombre))
        datos["sessions"] = {
            k: v for k, v in datos["sessions"].items()
            if v.get("usuario") != nombre
        }
        guardar_cuentas(datos)
        RESET_ACTIVO["usado"] = True
    return 200, {"ok": True}


def pagina_restablecer(usuario):
    nombre = html.escape(str(usuario))
    return """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Restablecer contraseña · MarketMax</title>
<style>
body{font-family:Segoe UI,Arial,sans-serif;background:#f3f6f4;color:#22302b;margin:0}
main{max-width:460px;margin:50px auto;background:white;border:1px solid #d7e2dc;border-radius:14px;padding:26px;box-shadow:0 8px 28px #1f403318}
h1{font-size:23px;margin:0 0 8px} p{line-height:1.45} label{display:block;font-weight:600;margin:14px 0 6px}
input{width:100%;box-sizing:border-box;padding:11px;border:1px solid #b9c9c1;border-radius:8px;font-size:16px}
button{margin-top:16px;width:100%;padding:11px;border:0;border-radius:8px;background:#19754b;color:white;font-size:16px;font-weight:600;cursor:pointer}
button:disabled{opacity:.6} #aviso{margin-top:16px;min-height:24px;font-weight:600} .malo{color:#b42318}.bien{color:#177245}
small{color:#5b6b64}
</style></head><body><main>
<h1>Restablecer contraseña</h1>
<p>Cuenta: <b>__USUARIO__</b></p>
<p>Escribí una contraseña nueva de al menos 8 caracteres. Se conservarán tus datos y se cerrarán tus sesiones abiertas.</p>
<form id="form">
<label for="nueva">Contraseña nueva</label>
<input id="nueva" type="password" autocomplete="new-password" required>
<label for="repetir">Repetir contraseña nueva</label>
<input id="repetir" type="password" autocomplete="new-password" required>
<button id="guardar" type="submit">Guardar contraseña nueva</button>
</form>
<div id="aviso" role="status"></div>
<p><small>Esta ventana es local. La contraseña no se envía a internet.</small></p>
</main>
<script>
const form=document.getElementById('form'), aviso=document.getElementById('aviso');
form.addEventListener('submit', async (ev) => {
  ev.preventDefault();
  const nueva=document.getElementById('nueva').value;
  const repetir=document.getElementById('repetir').value;
  aviso.className='malo'; aviso.textContent='';
  if (nueva.length < 8) { aviso.textContent='La contraseña nueva debe tener al menos 8 caracteres.'; return; }
  if (nueva !== repetir) { aviso.textContent='Las dos contraseñas no coinciden.'; return; }
  const boton=document.getElementById('guardar'); boton.disabled=true; boton.textContent='Guardando…';
  try {
    const token=new URLSearchParams(location.search).get('token') || '';
    const r=await fetch('/api/local/reset',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({token,nueva,repetir})});
    const d=await r.json().catch(()=>({}));
    if (!r.ok || !d.ok) throw new Error(d.error || 'No se pudo restablecer la contraseña.');
    form.style.display='none';
    aviso.className='bien';
    aviso.textContent='Contraseña restablecida. Ya podés cerrar esta pestaña y abrir MarketMax.exe con la contraseña nueva.';
  } catch (e) {
    aviso.textContent=e.message || String(e);
    boton.disabled=false; boton.textContent='Guardar contraseña nueva';
  }
});
</script></body></html>""".replace("__USUARIO__", nombre)


# ------------------------------------------------------------------ catálogo público
def limpiar_datos_publicos(datos):
    """Saca cualquier identidad, perfil o secreto antes de publicar/servir."""
    limpio = dict(datos)
    for clave in PRIVADOS:
        limpio.pop(clave, None)
    return limpio


def armar_html(datos_bruto, pagina, adaptador):
    """Incrusta catálogo público, página y adaptador en un solo HTML."""
    if isinstance(datos_bruto, dict):
        datos_bruto = json.dumps(limpiar_datos_publicos(datos_bruto),
                                 ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    else:
        datos = json.loads(datos_bruto)
        datos_bruto = json.dumps(limpiar_datos_publicos(datos),
                                 ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    datos_txt = (datos_bruto.decode("utf-8")
                 .replace("<", "\\u003c")
                 .replace("\u2028", "\\u2028")
                 .replace("\u2029", "\\u2029"))
    bloque_datos = ('<script type="application/json" id="mm-datos">'
                    + datos_txt + "</script>\n")
    bloque_adaptador = ("<script>\n/* modo-local.js embebido */\n"
                        + adaptador.replace("</script", "<\\/script")
                        + "\n</script>\n")
    marca = re.search(r"<body[^>]*>", pagina, re.I)
    if not marca:
        raise ValueError("la pagina no tiene <body>")
    corte = marca.end()
    html = (pagina[:corte] + "\n" + bloque_datos + bloque_adaptador
            + pagina[corte:])
    return re.sub(r'<script[^>]+src=["\']/?modo-local\.js["\'][^>]*>\s*</script>\s*',
                  "", html, flags=re.I)


def _escribir_atomico(ruta, contenido):
    temporal = ruta.with_name(ruta.name + ".tmp")
    if isinstance(contenido, bytes):
        temporal.write_bytes(contenido)
    else:
        temporal.write_text(contenido, encoding="utf-8")
    os.replace(temporal, ruta)


def instalar_publico(zip_bytes, publicado=None):
    """Instala catálogo/página nuevos. No toca cuentas.json."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        datos = json.loads(z.read("datos.json"))
        pagina = z.read("index.html").decode("utf-8")
        adaptador = z.read("modo-local.js").decode("utf-8")
        version_bytes = z.read("version.json")
    if not isinstance(datos, dict):
        raise ValueError("datos.json inválido")
    if datos.get("perfiles") or datos.get("accesos"):
        raise ValueError("el paquete público trae datos privados; no se instala")
    version = json.loads(version_bytes)
    if publicado:
        version["publicado"] = publicado
    html = armar_html(datos, pagina, adaptador)
    _escribir_atomico(HTML, html)
    _escribir_atomico(VERSION, json.dumps(version, ensure_ascii=False, indent=1))
    return version


def ultimo_release():
    req = urllib.request.Request(API_RELEASES, headers={"User-Agent": "MarketMax"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            releases = json.load(r)
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        log(f"  No pude consultar el catálogo nuevo: {e}")
        return None, None, None
    for rel in releases if isinstance(releases, list) else []:
        if not rel.get("tag_name", "").startswith("datos-"):
            continue
        for asset in rel.get("assets", []):
            if asset.get("name", "").endswith(".zip"):
                return rel["tag_name"], asset["browser_download_url"], asset.get("updated_at")
    return None, None, None


def bajar_y_armar(tag=None, url=None, publicado=None):
    if not url:
        tag, url, publicado = ultimo_release()
    if not url:
        return None
    log(f"  bajando catálogo {tag} ...")
    try:
        url_descarga = url
        if publicado:
            marca = re.sub(r"[^0-9A-Za-z]", "", str(publicado))
            url_descarga += ("&" if "?" in url_descarga else "?") + "cb=" + marca
        req = urllib.request.Request(url_descarga, headers={"User-Agent": "MarketMax"})
        with urllib.request.urlopen(req, timeout=180) as r:
            data = r.read()
        instalar_publico(data, publicado)
        log(f"  catálogo actualizado ({len(data) / 1024 / 1024:.1f} MB); cuentas intactas")
        return HTML
    except Exception as e:  # noqa: BLE001
        log(f"  no pude actualizar el catálogo: {e}")
        return None


def _version_local():
    try:
        return json.loads(VERSION.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def actualizar_si_hay_nueva():
    if not HTML.exists():
        return bajar_y_armar() or None
    tag, url, publicado = ultimo_release()
    if not url:
        return HTML
    local = _version_local()
    fecha_nueva = tag[len("datos-"):] if tag.startswith("datos-") else ""
    fecha_vieja = str(local.get("fecha_datos") or "")
    cambio_catalogo = fecha_nueva > fecha_vieja
    cambio_pagina = not local.get("publicado") or local.get("publicado") != publicado
    if not cambio_catalogo and not cambio_pagina:
        return HTML
    log("  hay versión nueva del paquete público.")
    return bajar_y_armar(tag, url, publicado) or HTML


# ------------------------------------------------------------------ servicio local
class Manejador(BaseHTTPRequestHandler):
    server_version = "MarketMaxLocal"

    def log_message(self, fmt, *args):
        pass

    def _enviar(self, status, cuerpo, tipo="application/json; charset=utf-8"):
        if isinstance(cuerpo, (dict, list)):
            cuerpo = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        elif isinstance(cuerpo, str):
            cuerpo = cuerpo.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _cuerpo(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return {}
        if n <= 0 or n > 4 * 1024 * 1024:
            return {}
        try:
            valor = json.loads(self.rfile.read(n).decode("utf-8"))
            return valor if isinstance(valor, dict) else {}
        except (ValueError, UnicodeDecodeError):
            return {}

    def _token(self):
        h = self.headers.get("Authorization") or ""
        return h[7:].strip() if h.lower().startswith("bearer ") else ""

    def do_GET(self):
        ruta = self.path.split("?", 1)[0]
        if RESET_ACTIVO is not None:
            token = parse_qs(urlsplit(self.path).query).get("token", [""])[0]
            if (ruta in ("/", "/reset") and not RESET_ACTIVO.get("usado") and
                    hmac.compare_digest(token, RESET_ACTIVO["token"])):
                self._enviar(200, pagina_restablecer(RESET_ACTIVO["usuario"]),
                             "text/html; charset=utf-8")
            else:
                self._enviar(404, {"error": "Enlace de restablecimiento inválido o vencido"})
            return
        if ruta in ("/", "/MarketMax.html", "/index.html"):
            try:
                self._enviar(200, HTML.read_bytes(), "text/html; charset=utf-8")
            except OSError:
                self._enviar(404, {"error": "Falta MarketMax.html"})
            return
        if ruta == "/api/stats":
            self._enviar(200, {"modo": "local"})
            return
        if ruta == "/api/local/me":
            nombre = usuario_de_token(self._token())
            if not nombre:
                self._enviar(401, {"error": "Ingresá para continuar"})
            else:
                self._enviar(200, {"username": nombre, "modo": "local"})
            return
        if ruta == "/api/local/state":
            estado = leer_estado(self._token())
            if estado is None:
                self._enviar(401, {"error": "Ingresá para continuar"})
            else:
                self._enviar(200, {"state": estado})
            return
        self._enviar(404, {"error": "No encontrado"})

    def do_POST(self):
        ruta = self.path.split("?", 1)[0]
        if RESET_ACTIVO is not None:
            if ruta != "/api/local/reset":
                self._enviar(404, {"error": "No encontrado"})
                return
            cuerpo = self._cuerpo()
            status, datos = restablecer_local(
                cuerpo.get("token"), cuerpo.get("nueva"), cuerpo.get("repetir"))
            self._enviar(status, datos)
            if status == 200:
                threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if ruta == "/api/local/login":
            cuerpo = self._cuerpo()
            sesion = login(cuerpo.get("username"), cuerpo.get("password"))
            if sesion is None:
                self._enviar(401, {"error": "Usuario o contraseña incorrectos"})
            else:
                self._enviar(200, sesion)
            return
        if ruta == "/api/local/register":
            cuerpo = self._cuerpo()
            status, datos = registrar(cuerpo.get("username"), cuerpo.get("password"))
            self._enviar(status, datos)
            return
        if ruta == "/api/local/logout":
            cerrar_sesion(self._token())
            self._enviar(200, {"ok": True})
            return
        if ruta == "/api/local/telegram/ping":
            status, datos = probar_telegram(self._token())
            self._enviar(status, datos)
            return
        if ruta == "/api/local/alertas/publicar":
            status, datos = publicar_alertas(self._token())
            self._enviar(status, datos)
            return
        if ruta == "/api/local/password":
            cuerpo = self._cuerpo()
            status, datos = cambiar_clave(
                self._token(), cuerpo.get("actual"), cuerpo.get("nueva"))
            self._enviar(status, datos)
            return
        self._enviar(404, {"error": "No encontrado"})

    def do_PUT(self):
        ruta = self.path.split("?", 1)[0]
        if ruta != "/api/local/state":
            self._enviar(404, {"error": "No encontrado"})
            return
        cuerpo = self._cuerpo()
        if not guardar_estado(self._token(), cuerpo.get("state")):
            self._enviar(401, {"error": "Ingresá para continuar"})
            return
        self._enviar(200, {"ok": True})


def abrir_en_el_navegador(url):
    if os.name == "nt":
        os.startfile(url)
    else:
        webbrowser.open(url)


def main():
    global RESET_ACTIVO, CUENTAS, HTML, VERSION
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-abrir", action="store_true",
                    help="inicia el servicio sin abrir el navegador")
    ap.add_argument("--sin-red", action="store_true",
                    help="no consulta GitHub al iniciar")
    ap.add_argument("--restablecer", metavar="USUARIO",
                    help="abre una página local para restablecer esa contraseña")
    ap.add_argument("--carpeta", metavar="RUTA",
                    help="carpeta del paquete cuyo cuentas.json se va a usar")
    a = ap.parse_args()
    if a.carpeta:
        carpeta = Path(a.carpeta).expanduser().resolve()
        if not carpeta.is_dir():
            log(f"  No existe la carpeta: {carpeta}")
            return 1
        CUENTAS, HTML, VERSION = (carpeta / "cuentas.json", carpeta / "MarketMax.html",
                                  carpeta / "version.json")

    log("=" * 52)
    log("  MarketMax")
    log("=" * 52)
    if not CUENTAS.exists():
        log(f"  Falta {CUENTAS.name} en la carpeta de MarketMax.exe.")
        if not a.no_abrir:
            input("  Enter para cerrar...")
        return 1
    if a.restablecer:
        try:
            cuentas = cargar_cuentas()["accounts"]
        except (OSError, ValueError) as e:
            log(f"  No pude leer cuentas.json: {e}")
            return 1
        nombre = _buscar_usuario(cuentas, a.restablecer)
        if not nombre:
            log("  No existe la cuenta indicada en cuentas.json.")
            return 1
        RESET_ACTIVO = {"token": secrets.token_urlsafe(24), "usuario": nombre,
                        "usado": False}
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
        url = f"http://127.0.0.1:{servidor.server_address[1]}/reset?token={quote(RESET_ACTIVO['token'])}"
        log("  Restablecimiento abierto en el navegador.")
        if not a.no_abrir:
            try:
                abrir_en_el_navegador(url)
            except OSError as e:
                log(f"  No pude abrir el navegador: {e}")
        else:
            log(url)
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            servidor.server_close()
        return 0
    if not a.sin_red:
        actualizar_si_hay_nueva()
    if not HTML.exists():
        log("  No hay MarketMax.html. Abrí el paquete completo una vez con internet.")
        if not a.no_abrir:
            input("  Enter para cerrar...")
        return 1

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
    url = f"http://127.0.0.1:{servidor.server_address[1]}/"
    log(url)
    if not a.no_abrir:
        try:
            abrir_en_el_navegador(url)
        except OSError as e:
            log(f"  No pude abrir el navegador: {e}")
        log("  Cerrá esta ventana para detener MarketMax.")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
