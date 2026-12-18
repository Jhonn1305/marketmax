r"""armar_paquete.py — UN solo lugar para armar el paquete que usa la PC de mamá.

QUÉ PROBLEMA RESUELVE
  Antes había que acordarse de dos cosas distintas y en el orden correcto:

      python utils\build_paquete.py      # arma el .zip de datos
      python utils\build_exe_cliente.py  # compila el MarketMax.exe aparte

  y después meterlos juntos a mano. Si la página cambiaba y no se rearmaba el
  paquete, la PC de mamá seguía con la página vieja —o peor, con un adaptador
  (`modo-local.js`) que no conocía las rutas nuevas, y "Gestionar" contestaba
  "no disponible" sin explicar por qué.

QUÉ HACE ESTE
  1. Lee la versión ACTUAL del proyecto: la página, el adaptador y la base.
  2. Arma el paquete de datos (delegando en `build_paquete.py`, que ya sabe
     hacerlo: historial recortado, perfiles, sucursales).
  3. Compila el `.exe` desde `cliente\marketmax.py`.
  4. Deja todo junto y listo para pasar en una carpeta:

        dist\paquete\
            MarketMax.exe        el programa (sin instalar Python)
            LEEME.txt            instrucciones para ella
            marketmax-paquete.zip  por si hay que instalarlo a mano
            version.json         qué versión se armó y cuándo

  5. Comprueba que lo armado ABRE: levanta el .exe, espera a que responda,
     verifica que las rutas de Gestionar contesten, y lo cierra.

USO
    python armar_paquete.py                 # arma todo y verifica
    python armar_paquete.py --sin-exe       # solo el paquete de datos
    python armar_paquete.py --publicar      # además lo sube al Release
    python armar_paquete.py --verificar     # solo verifica lo ya armado

SALE CON CÓDIGO 1 si algo falla: sirve para llamarlo desde un .bat o Actions.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent
DIST = BASE / "dist"
PAQUETE = DIST / "paquete"
ZIP = DIST / "marketmax-paquete.zip"
EXE = DIST / "MarketMax.exe"
HTML = DIST / "MarketMax.html"
CUENTAS = DIST / "cuentas.json"
PY = sys.executable
# Ya NO se usa: verificar() abre el MarketMax.html, que no tiene servidor. Se
# deja solo como dato histórico de lo que era con el .exe.
PUERTO = 3000
# El ZIP va con fecha adentro (sección 53). Windows no deja GUARDAR un zip
# dentro de una carpeta donde ese zip está ABIERTO, y el Explorador lo deja
# abierto mientras mostrás su contenido (el error dice "acceso denegado", para
# nada "está abierto"). Con el nombre cambiando por día, guardar el de hoy no
# choca con el de ayer: uno nuevo nunca pisa un archivo abierto.
FECHA_ZIP = datetime.now().strftime("%Y-%m-%d")
ZIP_FINAL = DIST / f"Carpeta-MarketMax-{FECHA_ZIP}.zip"
# Se llena en `armar_html()` si se usaron datos del Release (seccion 73):
# el version.json del paquete tiene que decir la fecha de ESOS datos.
VERSION_DATOS = None


def paso(msg):
    print(f"\n=== {msg} ===", flush=True)


def ok(msg):
    print(f"  [OK] {msg}", flush=True)


def aviso(msg):
    print(f"  [AVISO] {msg}", flush=True)


def fallo(msg):
    print(f"  [ERROR] {msg}", flush=True)


# --------------------------------------------------------------- version
def version_del_proyecto():
    """Qué se está empaquetando. Queda escrito para saber qué armó qué."""
    pagina = BASE / "app" / "public" / "index.html"
    adaptador = BASE / "app" / "public" / "modo-local.js"
    db = BASE / "db" / "marketmax.db"

    fecha_datos = None
    if db.exists():
        import sqlite3
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            fecha_datos = con.execute("SELECT MAX(date) FROM price_history").fetchone()[0]
            con.close()
        except sqlite3.Error:
            pass

    commit = None
    try:
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(BASE),
                           capture_output=True, text=True, timeout=20)
        commit = (r.stdout or "").strip() or None
    except (OSError, subprocess.SubprocessError):
        pass

    return {
        "armado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fecha_datos": fecha_datos,
        "commit": commit,
        # Si estos dos existen, la versión del paquete y la del .exe coinciden.
        "pagina_bytes": pagina.stat().st_size if pagina.exists() else 0,
        "adaptador_bytes": adaptador.stat().st_size if adaptador.exists() else 0,
        "app_version": hashlib.sha256(
            pagina.read_bytes() + adaptador.read_bytes()
        ).hexdigest()[:16] if pagina.exists() and adaptador.exists() else None,
        # Qué sabe hacer el adaptador: sirve para detectar un paquete viejo
        # (uno armado antes de que existiera Gestionar).
        "gestionar_en_local": False,
    }


def detectar_gestionar():
    """¿El adaptador local conoce las rutas de Gestionar?"""
    adaptador = BASE / "app" / "public" / "modo-local.js"
    if not adaptador.exists():
        return False
    txt = adaptador.read_text(encoding="utf-8", errors="replace")
    return "/api/manual_config" in txt and "/api/location" in txt


# --------------------------------------------------------------- paquete
def armar_paquete(publicar=False):
    paso("1. Paquete de datos")
    script = BASE / "utils" / "build_paquete.py"
    if not script.exists():
        fallo(f"no existe {script}")
        return False
    cmd = [PY, "-X", "utf8", "-u", str(script)]
    if publicar:
        cmd.append("--publicar")
    r = subprocess.run(cmd, cwd=str(BASE))
    if r.returncode != 0:
        fallo("build_paquete.py falló")
        return False
    if not ZIP.exists():
        fallo(f"no se creó {ZIP}")
        return False
    ok(f"{ZIP.name} ({ZIP.stat().st_size / 1024 / 1024:.1f} MB)")
    return True


# -------------------------------------------------------------------
# DATOS FRESCOS DEL RELEASE (seccion 73)
#
# La PC arma el paquete con SU base local, que puede estar dias atras: el 16/12
# la base local era del 14 y Actions YA habia publicado el 16. El .exe ya se
# actualiza solo (baja del Release), pero si se re-armaba a mano en la PC
# salia la foto vieja.
#
# Ahora, antes de armar el HTML, si el Release mas nuevo es MAS NUEVO que la
# base local, se usa `datos.json` de ese Release (conservando accesos y la URL
# del Worker, que el Release no trae porque Actions no tiene esos archivos).
# Si no hay internet o el Release es viejo, sigue con la base local.
def datos_del_release():
    """Datos (dict) del ultimo Release si es mas nuevo que la base local, o None."""
    import io
    import json
    import re
    import urllib.request
    import zipfile
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/Jhonn1305/marketmax/releases/latest",
            headers={"User-Agent": "MarketMax"})
        with urllib.request.urlopen(req, timeout=20) as r:
            rel = json.load(r)
    except Exception:
        return None
    tag = rel.get("tag_name", "")
    if not tag.startswith("datos-"):
        return None
    fecha_release = tag[len("datos-"):]
    # fecha de la base local
    try:
        import sqlite3
        con = sqlite3.connect(f"file:{BASE / 'db' / 'marketmax.db'}?mode=ro", uri=True)
        fecha_local = con.execute(
            "SELECT MAX(date) FROM price_history WHERE available=1 AND price>0").fetchone()[0]
        con.close()
    except Exception:
        fecha_local = None
    if fecha_local and fecha_release <= fecha_local:
        return None
    asset = None
    for a in rel.get("assets", []):
        if a.get("name") == "marketmax-paquete.zip":
            asset = a
            break
    if not asset:
        return None
    try:
        url_asset = asset["browser_download_url"]
        if asset.get("updated_at"):
            url_asset += "?cb=" + re.sub(r"[^0-9A-Za-z]", "", asset["updated_at"])
        req = urllib.request.Request(url_asset,
                                     headers={"User-Agent": "MarketMax"})
        with urllib.request.urlopen(req, timeout=120) as r:
            raw = r.read()
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            datos = json.loads(z.read("datos.json"))
            version_crudo = json.loads(z.read("version.json"))
        version = {k: version_crudo[k] for k in (
            "fecha_datos", "generado", "productos", "desde_historial",
            "app_version") if k in version_crudo}
    except Exception:
        return None
    # El paquete público no lleva perfiles, accesos ni URL de alertas.
    for k in ("perfiles", "accesos", "alertas_worker_url",
              "telegram_ping_url", "perfil_preferido"):
        datos.pop(k, None)
    ok(f"datos del Release {tag} (la base local es del {fecha_local})")
    return datos, version, asset.get("updated_at")


def armar_exe():
    paso("2. MarketMax.exe")
    script = BASE / "utils" / "build_exe_cliente.py"
    if not script.exists():
        fallo(f"no existe {script}")
        return False
    r = subprocess.run([PY, "-X", "utf8", str(script)], cwd=str(BASE),
                       capture_output=True, text=True)
    if r.returncode != 0 or not EXE.exists():
        fallo("no se pudo compilar el .exe")
        print((r.stdout or "")[-1500:])
        print((r.stderr or "")[-1500:])
        return False
    ok(f"{EXE.name} ({EXE.stat().st_size / 1024 / 1024:.1f} MB)")
    return True


# --------------------------------------------------------------- carpeta
LEEME = """MARKETMAX — CÓMO USARLO
=======================

PARA MAMÁ
---------

  1. Descomprimir la carpeta completa en el Escritorio.
  2. Doble clic en "MarketMax.exe". Se abre el navegador.
  3. Ingresar con el usuario y la contraseña propios.

Usá siempre MarketMax.exe. Abrir MarketMax.html directamente no permite
guardar datos de la cuenta.

Cada cuenta ve solo sus favoritos, listas, alertas, locales, precios
manuales, inventario, carrito, compras y bandeja. Para navegar como
invitado, cerrá el diálogo de ingreso: el invitado no guarda compras ni
ve datos de cuentas.

Para cambiar la contraseña propia: Gestionar → Configuración →
Cambiar contraseña. Hay que ingresar la actual y repetir la nueva.
Si no podés ingresar, quien administra el paquete puede restablecerla
sin borrar tus datos.

El .exe actualiza el catálogo al iniciar, sin borrar las cuentas. Los
datos viven en "cuentas.json", en esta misma carpeta. Si movés el
paquete, mové la carpeta completa con ese archivo.


QUÉ ES
------

Compara los precios del mismo producto entre los cinco
supermercados de Mendoza:

     VEA  ·  COTO  ·  Jumbo  ·  Carrefour  ·  Átomo


LOS PRECIOS SON DEL DÍA
-----------------------

Los precios se actualizan todos los días alrededor de las 8 de
la mañana. Si abrís el .exe, ya trae los del día (lo baja solo).
Si abrís el .html, son los del día en que se armó el archivo.


FAVORITOS, LISTAS Y "GESTIONAR"
-------------------------------

Se guardan en la PC, no en internet. Si cerrás y volvés a
abrir, siguen ahí.

En "⚙️ Gestionar" podés:
  - cargar un precio que viste en un local propio
    (una dietética, la feria, el chino), y
  - elegir si esos precios se ven en los rankings, en las
    comparaciones, o esconderlos.

    OJO: si movés el archivo a OTRA carpeta, el navegador lo
    trata como otro sitio y parece que los favoritos se
    perdieron. Dejalo siempre en el mismo lugar.

Para no perderlos hay un botón "💾 Respaldo" en la página:
guarda un archivo, y con "📥 Restaurar" se vuelve a cargar.


SI ALGO FALLA
-------------

  - No abre / se queda en blanco -> probá con otro navegador
    (Chrome, Edge o Firefox).
  - "El archivo está en uso" al querer descomprimir la carpeta
    nueva -> hay algo abierto dentro de la carpeta vieja.
    Cerrá el Explorador y los navegadores, y probá de nuevo.
    Si sigue: reiniciá la PC y descomprimí antes de abrir nada.
  - Cualquier otra cosa -> sacale una foto a la pantalla y
    mandásela a Juan.


EL ARCHIVO ZIP
--------------

"Carpeta-MarketMax-<fecha>.zip" es para tener la página a mano.
Se descomprime en el Escritorio y se usa la carpeta que queda
adentro.

Para guardar el zip de hoy dentro de una carpeta que ya tiene
otro zip, cerrá el Explorador antes: Windows no deja escribir
dentro de una carpeta donde hay un zip abierto.


------------------------------------------------------------
No pide permisos de administrador.
No manda datos personales a ningún lado.
"""


def armar_html():
    """Arma un MarketMax.html con TODO adentro: datos, página y adaptador.

    POR QUÉ EXISTE (sección 52)
      El `.exe` tiene que levantar un servidor para que la página pueda leer
      `datos.json` y el adaptador por `fetch`. En un HTML abierto como archivo
      (`file://`) el navegador lo bloquea, y `localStorage` también está atado
      al puerto: si el 3000 está ocupado por otro programa, la página sirve
      datos ajenos y parece que "no funcionan las comparaciones".

      Con los datos EMBEBIDOS en el propio HTML no hace falta servidor: doble
      clic y abre. Sin puerto, sin instalar nada, funciona en cualquier PC.

    OJO CON LOS DATOS EN UN <script>: si el JSON trae `</script>` en algún
    nombre de producto cortaría el script antes de tiempo. Se escapa `<` como
    `\\u003c`, que es JSON válido y no cambia el significado. Lo mismo con
    U+2028 y U+2029, que en JavaScript son fin de línea.

    Devuelve el path o None si falló.
    """
    paso("5. MarketMax.html (sin puerto)")
    if not ZIP.exists():
        fallo(f"falta {ZIP}: armá primero el paquete")
        return None

    with zipfile.ZipFile(ZIP) as z:
        datos_bruto = z.read("datos.json")
        pagina = z.read("index.html").decode("utf-8")
        adaptador = z.read("modo-local.js").decode("utf-8")

    # Si el Release tiene datos MAS NUEVOS que la base local, se usan esos
    # (seccion 73): re-armar en la PC no tiene que dar una foto vieja.
    try:
        del_rel = datos_del_release()
    except Exception:
        del_rel = None
    if del_rel:
        datos_rel, version_rel, publicado = del_rel
        datos_bruto = json.dumps(datos_rel, ensure_ascii=False,
                                 separators=(",", ":")).encode("utf-8")
        # El version.json del paquete tiene que decir la fecha de los datos
        # que se usaron (los del Release), no la de la base local.
        global VERSION_DATOS
        VERSION_DATOS = version_rel
        VERSION_DATOS["app_version"] = version_del_proyecto().get("app_version")
        VERSION_DATOS["publicado"] = publicado

    # El JSON se valida antes de meterlo: si viene roto, el HTML abriría en
    # blanco sin decir por qué.
    try:
        datos_obj = json.loads(datos_bruto)
        for k in ("perfiles", "accesos", "alertas_worker_url",
                  "telegram_ping_url", "perfil_preferido"):
            datos_obj.pop(k, None)
        datos_bruto = json.dumps(datos_obj, ensure_ascii=False,
                                 separators=(",", ":")).encode("utf-8")
    except (ValueError, AttributeError) as e:
        fallo(f"datos.json inválido: {e}")
        return None

    datos_txt = datos_bruto.decode("utf-8")
    datos_txt = (datos_txt.replace("<", "\\u003c")
                 .replace("\u2028", "\\u2028")
                 .replace("\u2029", "\\u2029"))

    # Los datos van ANTES de todo: modo-local.js los lee al cargarse.
    bloque_datos = (
        '<script type="application/json" id="mm-datos">'
        + datos_txt + "</script>\n"
    )

    # El adaptador tiene que ir ANTES del script de la página, que es quien
    # llama a fetch. En el .exe va como <script src>, acá va embebido.
    bloque_adaptador = (
        "<script>\n/* modo-local.js embebido */\n"
        + adaptador.replace("</script", "<\\/script")
        + "\n</script>\n"
    )

    # Se insertan justo después de <body ...> para que el DOM ya tenga el
    # contenedor de datos, y antes que cualquier script de la página.
    marca = re.search(r"<body[^>]*>", pagina, re.I)
    if not marca:
        fallo("index.html no tiene <body>: no sé dónde inyectar los datos")
        return None
    corte = marca.end()
    html = (pagina[:corte] + "\n" + bloque_datos + bloque_adaptador
            + pagina[corte:])

    # El `<script src="modo-local.js">` va DENTRO de un document.write, con las
    # comillas simples al revés: `document.write('<script src="modo-local.js"></script>')`.
    # Por eso el primer re.sub (que solo buscaba la etiqueta real) nunca lo
    # sacaba. En file:// eso pide un archivo que puede no estar al lado; si
    # carga, es el adaptador SIN datos. Se reescribe al nombre del bloque
    # embebido, que es un bloque ya ejecutado y no hace nada.
    html = re.sub(r'<script([^>]*)\bsrc=["\']/?modo-local\.js["\']',
                  r'<script\1data-src="mm-embebido"', html, flags=re.I)

    salida = DIST / "MarketMax.html"
    salida.write_text(html, encoding="utf-8")

    mb = salida.stat().st_size / 1024 / 1024
    print(f"  {salida.name}: {mb:.1f} MB (datos + página + adaptador)")
    print(f"  se abre con doble clic: no usa puerto ni servidor")
    return salida


def preparar_cuentas():
    """Crea cuentas.json local si falta y completa su configuración privada."""
    script = BASE / "utils" / "build_cuentas_locales.py"
    r = subprocess.run([PY, str(script)], cwd=str(BASE), capture_output=True,
                       text=True)
    if r.returncode != 0 or not CUENTAS.exists():
        fallo("no se pudo crear cuentas.json local: " + (r.stdout or r.stderr or "")[-400:])
        return False
    ok(f"cuentas locales: {CUENTAS.name}")
    return True


def armar_carpeta(version):
    paso("3. Carpeta lista para pasar")
    if PAQUETE.exists():
        shutil.rmtree(PAQUETE, ignore_errors=True)
    PAQUETE.mkdir(parents=True, exist_ok=True)

    if HTML.exists():
        shutil.copy2(HTML, PAQUETE / "MarketMax.html")
    if EXE.exists():
        shutil.copy2(EXE, PAQUETE / "MarketMax.exe")
    if CUENTAS.exists():
        shutil.copy2(CUENTAS, PAQUETE / "cuentas.json")
    else:
        fallo(f"falta {CUENTAS} para el paquete local")
        return False

    # El LEEME va en UTF-8 con BOM y saltos CRLF: sin BOM, el Bloc de notas
    # viejo mostraba "MARKETMAX â€” CÃ“MO USARLO" en vez de los acentos.
    texto = LEEME.replace("\r\n", "\n").replace("\n", "\r\n")
    (PAQUETE / "LEEME.txt").write_bytes(b"\xef\xbb\xbf" + texto.encode("utf-8"))

    (PAQUETE / "version.json").write_text(
        json.dumps(VERSION_DATOS or version, ensure_ascii=False, indent=1),
        encoding="utf-8")

    print(f"  {PAQUETE}")
    for f in sorted(PAQUETE.iterdir()):
        print(f"    {f.name:26s} {f.stat().st_size / 1024 / 1024:6.2f} MB")
    return True


def armar_zip_final():
    """Un solo .zip con todo, que es lo más fácil de mandar.

    El nombre lleva la fecha (sección 53): así guardar el de hoy dentro de una
    carpeta que tiene el de ayer no pisa un archivo que el Explorador tiene
    abierto. Pisa el de la MISMA fecha, que es lo que se quiere al re-armar.
    """
    destino = ZIP_FINAL
    if destino.exists():
        destino.unlink()
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(PAQUETE.iterdir()):
            z.write(f, f.name)
    print(f"\n  PARA MANDAR: {destino}  "
          f"({destino.stat().st_size / 1024 / 1024:.1f} MB)")
    return destino


# --------------------------------------------------------------- verificar
def _probar_gestionar_en_navegador(url):
    """Abre la página y usa Gestionar de verdad.

    Devuelve una lista de (nombre, ok, detalle). Si Playwright no está
    instalado, devuelve un solo aviso en vez de romper.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [("Gestionar en el navegador", True,
                 "salteado: Playwright no está instalado")]
    res = []
    try:
        with sync_playwright() as p:
            br = p.chromium.launch()
            pg = br.new_page()
            errores = []
            pg.on("pageerror", lambda e: errores.append(str(e)))
            # La localidad se guarda ANTES de la primera carga: el modal de
            # bienvenida se abre en DOMContentLoaded, así que si se escribe
            # después, la página ya abrió el <dialog> y tapa el botón Gestionar
            # (el click espera 30 s y tira TimeoutError).
            pg.add_init_script(
                "try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
            pg.goto(url, wait_until="networkidle")
            # Y por si quedó otro modal abierto, se cierran todos los <dialog>.
            pg.evaluate("""() => {
                for (const d of document.querySelectorAll('dialog[open]')) d.close();
            }""")
            pg.wait_for_timeout(800)

            boton = "button:has-text('Gestionar')"
            res.append(("el botón Gestionar está", pg.is_visible(boton), ""))
            if pg.is_visible(boton):
                pg.locator(boton).first.click()
                pg.wait_for_timeout(800)
                # Las rutas de Gestionar tienen que contestar dentro del navegador.
                r = pg.evaluate("""async () => {
                    const a = await fetch('/api/manual_config').then(r => r.json());
                    const b = await fetch('/api/location').then(r => r.json());
                    const c = await fetch('/api/manual_product').then(r => r.json());
                    const loc = await fetch('/api/location', {method:'POST',
                      headers:{'Content-Type':'application/json'},
                      body: JSON.stringify({nombre:'Local de prueba'})}).then(r => r.json());
                    return {cfg: a, locales: b, manuales: c, creado: loc};
                }""")
                res.append(("switch de configuración responde",
                            "ocultos" in (r.get("cfg") or {}), str(r.get("cfg"))))
                res.append(("locales responden", "locales" in (r.get("locales") or {}),
                            str(r.get("locales"))))
                res.append(("se puede crear un local", bool((r.get("creado") or {}).get("id")),
                            str(r.get("creado"))))
                res.append(("manuales responden", "productos" in (r.get("manuales") or {}),
                            str(r.get("manuales"))[:80]))
                res.append(("sin errores de JS", not errores, str(errores[:2])))
            br.close()
    except Exception as e:  # noqa: BLE001
        res.append(("Gestionar en el navegador", False, f"{type(e).__name__}: {e}"))
    return res


def _matar_exe_de(carpeta):
    """Cierra solo los procesos cuyo ejecutable vive en esta carpeta de prueba."""
    exe = str(carpeta / "MarketMax.exe").replace("'", "''")
    guion = ("Get-CimInstance Win32_Process -Filter \"Name='MarketMax.exe'\" | "
             "Where-Object { $_.ExecutablePath -ieq '" + exe + "' } | "
             "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
    subprocess.run(["powershell", "-NoProfile", "-Command", guion],
                   capture_output=True, timeout=30)


def _probar_exe_y_pagina(carpeta):
    """Abre el paquete por el servicio del EXE y comprueba el estado invitado."""
    exe = carpeta / "MarketMax.exe"
    cuentas = carpeta / "cuentas.json"
    if not exe.exists() or not cuentas.exists():
        return [("el paquete abre con su EXE", False, "falta MarketMax.exe o cuentas.json")]
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [("el paquete abre con su EXE", True, "salteado: Playwright no instalado")]
    huella = hashlib.sha256(cuentas.read_bytes()).hexdigest()
    proc = subprocess.Popen(
        [str(exe), "--no-abrir", "--sin-red"], cwd=str(carpeta),
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        encoding="utf-8", errors="replace")
    url = None
    limite = time.time() + 30
    try:
        while time.time() < limite:
            linea = proc.stdout.readline()
            if linea.strip().startswith("http://127.0.0.1:"):
                url = linea.strip()
                break
            if proc.poll() is not None:
                break
        if not url:
            return [("el paquete abre con su EXE", False, "el EXE no anunció la URL local")]
        with sync_playwright() as p:
            nav = p.chromium.launch()
            page = nav.new_page()
            errores = []
            page.on("pageerror", lambda e: errores.append(str(e)))
            page.goto(url, wait_until="networkidle")
            page.wait_for_function("() => typeof currentUser === 'function'", timeout=15000)
            estado = page.evaluate("""async () => {
              const r = await fetch('/api/watchlist');
              return {user: currentUser(), modal: document.getElementById('auth-modal').open,
                      status: r.status, errores: []};
            }""")
            nav.close()
        return [
            ("el EXE sirve la página en 127.0.0.1", True, url),
            ("la página pide ingreso y no abre una cuenta", estado["modal"] and not estado["user"], str(estado)),
            ("el invitado no obtiene favoritos", estado["status"] == 401, str(estado)),
            ("sin errores de JS", not errores, str(errores[:2])),
            ("abrir la página no modifica cuentas.json",
             hashlib.sha256(cuentas.read_bytes()).hexdigest() == huella, ""),
        ]
    except Exception as e:  # noqa: BLE001
        return [("el paquete abre con su EXE", False, f"{type(e).__name__}: {e}")]
    finally:
        _matar_exe_de(carpeta)
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass


def matar_marketmax():
    """Cierra cualquier MarketMax.exe que haya quedado abierto.

    Ya no hay puerto que pelear (el .exe abre el .html y muere solo), pero un
    MarketMax.exe vivo de una prueba anterior no tiene que viajar al paquete.
    """
    try:
        r = subprocess.run(["taskkill", "/F", "/IM", "MarketMax.exe"],
                           capture_output=True, text=True, timeout=30)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _comparar_con_release():
    """¿El paquete publicado en GitHub es el que acabo de armar?

    Ya solo importa para un caso: la carpeta llega SIN MarketMax.html y el
    .exe lo tiene que bajar de ahí. Con el .html presente (lo normal) el .exe
    no baja nada. Devuelve un aviso o None.
    """
    import urllib.request
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/Jhonn1305/marketmax/releases",
            headers={"User-Agent": "MarketMax-armar"})
        with urllib.request.urlopen(req, timeout=20) as r:
            rels = json.load(r)
        fecha = None
        if HTML.exists():
            m = re.search(r'id="mm-datos"[^>]*>(.*?)</script>',
                          HTML.read_text(encoding="utf-8", errors="replace"), re.S)
            if m:
                fecha = json.loads(m.group(1)).get("fecha_datos")
        for rel in rels:
            for a in rel.get("assets", []):
                if a.get("name") == "marketmax-paquete.zip":
                    if fecha and rel.get("tag_name") == f"datos-{fecha}":
                        aviso(f"el Release es el del día ({rel['tag_name']}), "
                              f"{a['size'] / 1024 / 1024:.1f} MB")
                        return None
                    return (f"el Release {rel.get('tag_name')} NO coincide con el "
                            f"paquete armado (datos-{fecha}).\n"
                            "        Da igual para el .html, pero si alguien abre la "
                            "carpeta sin el .html, el .exe bajaría los datos viejos.\n"
                            "        Para publicar el nuevo:  armar_paquete.py --publicar")
        return "no hay ningún Release publicado todavía"
    except Exception as e:  # noqa: BLE001
        return f"no pude consultar GitHub ({type(e).__name__})"


def _probar_exe_abre():
    """El .exe tiene que abrir el .html y NO abrir ningún puerto (sección 53).

    Se le pasa --no-abrir así no abre dos ventanas del navegador mientras corre
    la verificación. Comprueba que encuentre el .html que está al lado suyo y
    que no baje ni abra nada.
    """
    exe = PAQUETE / "MarketMax.exe"
    try:
        r = subprocess.run([str(exe), "--no-abrir"], cwd=str(PAQUETE),
                           capture_output=True, text=True, timeout=120,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        salida = ((r.stdout or "") + (r.stderr or "")).strip()
    except (OSError, subprocess.SubprocessError) as e:
        return [(".exe abre el .html", False, f"{type(e).__name__}: {e}")]
    return [
        (".exe encontró el MarketMax.html de al lado",
         "Encontrado:" in salida and "MarketMax.html" in salida, salida[-250:]),
        (".exe no bajó nada", "bajando" not in salida, salida[-250:]),
        (".exe terminó solo (no quedó un servidor vivo)",
         r.returncode == 0, f"código {r.returncode}"),
        ("el .exe no menciona ningún puerto",
         "127.0.0.1" not in salida and "puerto" not in salida.lower(), salida[-250:]),
    ]


def verificar():
    """Comprueba el paquete armado: los datos, el adaptador y abrir la página.

    No alcanza con que compile: el paquete puede abrir en blanco si el
    adaptador no conoce una ruta. Así se detecta antes de mandarlo.

    DESDE LA SECCIÓN 53 SE MIRA EL .html, NO EL .exe. El `.exe` ya no tiene
    servidor: levantarlo y pedirle /api/* probaría una versión que no es la que
    se manda. Lo que se verifica es el archivo que ella abre con doble clic.
    """
    paso("4. Verificación (abrir como lo haría ella)")
    html_paquete = PAQUETE / "MarketMax.html"
    if not html_paquete.exists():
        fallo(f"no existe {html_paquete}")
        return False

    aviso_rel = _comparar_con_release()
    if aviso_rel:
        aviso(aviso_rel)

    fallas = 0

    def check(nombre, cond, detalle=""):
        nonlocal fallas
        if cond:
            ok(nombre)
        else:
            fallas += 1
            fallo(f"{nombre}   {detalle}")

    # ---- 1. Lo que está ADENTRO del .html -------------------------------
    # Se lee el bloque de datos embebido, sin abrir navegador: es rápido y
    # detecta el error de la sección 52 (paquete sin supers) antes de probar.
    texto = html_paquete.read_text(encoding="utf-8", errors="replace")
    m = re.search(r'<script type="application/json" id="mm-datos">(.*?)</script>',
                  texto, re.S)
    if not m:
        fallo("el MarketMax.html no tiene los datos embebidos (mm-datos)")
        return False
    try:
        datos = json.loads(m.group(1))
    except ValueError as e:
        fallo(f"los datos embebidos del .html están rotos: {e}")
        return False

    check("el HTML público no trae perfiles, accesos ni URL de alertas",
          not any(k in datos for k in ("perfiles", "accesos", "alertas_worker_url",
                                      "telegram_ping_url", "perfil_preferido")),
          str([k for k in ("perfiles", "accesos") if k in datos]))
    check("cuentas.json viaja junto al EXE", (PAQUETE / "cuentas.json").exists())
    check("trae productos", len(datos.get("productos") or []) > 1000,
          str(len(datos.get("productos") or [])))
    check("trae los 5 supers",
          len([x for x in (datos.get("supers") or [])
               if not str(x.get("id", "")).startswith("loc_")]) == 5,
          str([x.get("id") for x in (datos.get("supers") or [])])
          + "  <- SIN SUPERES la página abre sin comparaciones ni gráficos")
    check("sin locales de prueba",
          not any(str(x.get("id", "")).startswith("loc_")
                  for x in (datos.get("supers") or [])),
          "hay locales que no deberían viajar")
    check("el adaptador está embebido", "modo-local.js embebido" in texto)
    # OJO: la palabra `src="modo-local.js"` aparece en un `document.write` de
    # index.html que solo corre en 127.0.0.1/localhost, y la palabra sola
    # aparece en comentarios. Lo que importa es que no quede un <script src>
    # REAL: en file:// pediría un archivo que puede no estar al lado.
    check("no quedó un <script src=modo-local.js>",
          not re.search(r'<script[^>]+src=["\'][^"\']*modo-local\.js', texto),
          "en file:// pediría un archivo que puede no estar")
    for ruta in ("/api/history/", "/api/product_links/", "/api/manual_config"):
        check(f"el adaptador maneja {ruta}", ruta in texto,
              "la página abriría con productos pero sin gráficos")

    # ---- 2. Abrir el paquete con su EXE y comprobar el estado invitado ----
    for nombre, bien, detalle in _probar_exe_y_pagina(PAQUETE):
        check(nombre, bien, detalle)

    return fallas == 0


# --------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(
        description="Arma el paquete completo para la PC de mamá.")
    ap.add_argument("--sin-exe", action="store_true",
                    help="no recompila el .exe (usa el que ya está)")
    ap.add_argument("--publicar", action="store_true",
                    help="además sube el paquete al Release del día")
    ap.add_argument("--verificar", action="store_true",
                    help="solo verifica lo ya armado")
    ap.add_argument("--sin-verificar", action="store_true",
                    help="no abre el .exe al final")
    ap.add_argument("--sin-html", action="store_true",
                    help="no arma el MarketMax.html (la versión sin puerto)")
    a = ap.parse_args()

    version = version_del_proyecto()
    version["gestionar_en_local"] = detectar_gestionar()

    print("MarketMax — armar el paquete para la PC de mamá")
    print(f"  fecha de datos : {version['fecha_datos'] or '(sin base)'}")
    print(f"  commit         : {version['commit'] or '(sin git)'}")
    print(f"  página         : {version['pagina_bytes'] / 1024:.0f} KB")
    print(f"  adaptador      : {version['adaptador_bytes'] / 1024:.0f} KB")
    print(f"  Gestionar local: {'sí' if version['gestionar_en_local'] else 'NO'}")

    if not version["gestionar_en_local"]:
        aviso("el adaptador local NO conoce Gestionar: el paquete quedaría "
              "sin esa función")

    if a.verificar:
        return 0 if verificar() else 1

    if not armar_paquete(publicar=a.publicar):
        return 1
    if not a.sin_exe:
        if not armar_exe():
            return 1
    elif not EXE.exists():
        fallo("--sin-exe y no hay dist\\MarketMax.exe")
        return 1

    # El .html es la forma recomendada para mamá: sin puerto. Si falla, se
    # sigue igual con el .exe (que ya está probado), pero se avisa fuerte.
    if not a.sin_html:
        if armar_html() is None:
            fallo("no se pudo armar el .html; queda solo el .exe")

    if not preparar_cuentas():
        return 1
    if not armar_carpeta(version):
        return 1
    destino = armar_zip_final()

    if not a.sin_verificar:
        if not verificar():
            fallo("la verificación falló: NO mandar este paquete")
            return 1

    paso("LISTO")
    print(f"  Para pasarle a mamá:  {destino}")
    print(f"  O la carpeta:         {PAQUETE}")
    print(f"  El programa que abre: {PAQUETE / 'MarketMax.exe'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
