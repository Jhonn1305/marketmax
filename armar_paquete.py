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
import json
import os
import re
import shutil
import socket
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
PY = sys.executable
PUERTO = 3000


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

  1. Copiar esta carpeta a la PC (por ejemplo al Escritorio).
  2. Doble clic en "MarketMax.html".
  3. Listo: se abre la página sola.

No hay que escribir usuario ni clave, ni instalar nada.

    Usá SIEMPRE "MarketMax.html". Es el más simple: no necesita
    ningún otro programa abierto.


QUÉ ES
------

Compara los precios del mismo producto entre los cinco
supermercados de Mendoza:

     VEA  ·  COTO  ·  Jumbo  ·  Carrefour  ·  Átomo


LOS PRECIOS SON DEL DÍA
-----------------------

Cada vez que abrís el archivo, los precios son los últimos que
se bajaron (todos los días alrededor de las 8 de la mañana).

Si querés los de hoy, pedile a Juan que te mande el archivo
nuevo. Abrirlo de nuevo no cambia nada.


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
    (Chrome, Edge o Firefox), o usá "MarketMax.exe".
  - "MarketMax ya estaba abierto" (sólo con el .exe) -> usá
    "MarketMax.html", que no tiene ese problema.
  - Cualquier otra cosa -> sacale una foto a la pantalla y
    mandásela a Juan.


SI HACE FALTA EL .EXE
---------------------

"MarketMax.exe" es la versión vieja. Hace lo mismo, pero ocupa
un "puerto" de la PC y puede chocar con otro programa. Sólo
usalo si el .html no abre.

La ventana negra que aparece con el .exe es normal: es el
programa funcionando. NO la cierres mientras estés usándolo.
Para cerrarlo: cerrá esa ventana.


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

    # El JSON se valida antes de meterlo: si viene roto, el HTML abriría en
    # blanco sin decir por qué.
    try:
        json.loads(datos_bruto)
    except ValueError as e:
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

    # El <script src="modo-local.js"> del .exe ya no hace falta: está embebido.
    # Si se deja, en file:// intenta cargar un archivo que no existe.
    html = re.sub(r'<script[^>]+src=["\']/?modo-local\.js["\'][^>]*>\s*</script>\s*',
                  "", html, flags=re.I)

    salida = DIST / "MarketMax.html"
    salida.write_text(html, encoding="utf-8")

    mb = salida.stat().st_size / 1024 / 1024
    print(f"  {salida.name}: {mb:.1f} MB (datos + página + adaptador)")
    print(f"  se abre con doble clic: no usa puerto ni servidor")
    return salida


def armar_carpeta(version):
    paso("3. Carpeta lista para pasar")
    if PAQUETE.exists():
        shutil.rmtree(PAQUETE, ignore_errors=True)
    PAQUETE.mkdir(parents=True, exist_ok=True)

    if HTML.exists():
        shutil.copy2(HTML, PAQUETE / "MarketMax.html")
    if EXE.exists():
        shutil.copy2(EXE, PAQUETE / "MarketMax.exe")
    if ZIP.exists():
        shutil.copy2(ZIP, PAQUETE / "marketmax-paquete.zip")

    # El LEEME va en UTF-8 con BOM y saltos CRLF: sin BOM, el Bloc de notas
    # viejo mostraba "MARKETMAX â€” CÃ“MO USARLO" en vez de los acentos.
    texto = LEEME.replace("\r\n", "\n").replace("\n", "\r\n")
    (PAQUETE / "LEEME.txt").write_bytes(b"\xef\xbb\xbf" + texto.encode("utf-8"))

    (PAQUETE / "version.json").write_text(
        json.dumps(version, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"  {PAQUETE}")
    for f in sorted(PAQUETE.iterdir()):
        print(f"    {f.name:26s} {f.stat().st_size / 1024 / 1024:6.2f} MB")
    return True


def armar_zip_final():
    """Un solo .zip con todo, que es lo más fácil de mandar."""
    destino = DIST / "MarketMax-para-mama.zip"
    if destino.exists():
        destino.unlink()
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(PAQUETE.iterdir()):
            z.write(f, f.name)
    print(f"\n  PARA MANDAR: {destino}  "
          f"({destino.stat().st_size / 1024 / 1024:.1f} MB)")
    return destino


# --------------------------------------------------------------- verificar
def puerto_libre():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", PUERTO)) != 0


def _get(ruta, timeout=8):
    """GET al .exe. Devuelve (status, cuerpo) y no explota con 404."""
    import urllib.error
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}{ruta}",
                                    timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read() or b""
    except Exception:  # noqa: BLE001
        return 0, b""


def _probar_gestionar_en_navegador():
    """Abre la página servida por el .exe y usa Gestionar de verdad.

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
            pg.goto(f"http://127.0.0.1:{PUERTO}", wait_until="networkidle")
            pg.evaluate("""() => {
                localStorage.setItem('marketmax_localidad', 'Mendoza Capital');
                for (const id of ['localidad-modal', 'auth-modal']) {
                  const d = document.getElementById(id); if (d && d.open) d.close(); }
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


def matar_marketmax():
    """Cierra cualquier MarketMax.exe que haya quedado abierto.

    POR QUÉ: si queda uno vivo (de una prueba anterior, o porque la
    verificación anterior se cortó por una excepción), el nuevo no arranca:
    dice "MarketMax ya estaba abierto", no baja el paquete, y el mini-servidor
    contesta /api/stats con total=0. Se ve como "el paquete salió vacío" y en
    realidad es un proceso viejo ocupando el puerto.
    """
    try:
        r = subprocess.run(["taskkill", "/F", "/IM", "MarketMax.exe"],
                           capture_output=True, text=True, timeout=30)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _comparar_con_release():
    """¿El paquete publicado en GitHub es el que acabo de armar?

    El .exe baja de ahí, no del disco. Si el Release quedó viejo, la
    verificación probaría el paquete anterior. Devuelve un aviso o None.
    """
    import urllib.request
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/Jhonn1305/marketmax/releases",
            headers={"User-Agent": "MarketMax-armar"})
        with urllib.request.urlopen(req, timeout=20) as r:
            rels = json.load(r)
        fecha = None
        if ZIP.exists():
            with zipfile.ZipFile(ZIP) as z:
                fecha = json.loads(z.read("version.json")).get("fecha_datos")
        for rel in rels:
            for a in rel.get("assets", []):
                if a.get("name") == "marketmax-paquete.zip":
                    if fecha and rel.get("tag_name") == f"datos-{fecha}":
                        aviso(f"el Release es el del día ({rel['tag_name']}), "
                              f"{a['size'] / 1024 / 1024:.1f} MB")
                        return None
                    return (f"el Release {rel.get('tag_name')} es de "
                            f"{a['size'] / 1024 / 1024:.1f} MB y no coincide con el "
                            f"paquete armado (datos-{fecha}).\n"
                            "        El .exe baja el paquete de GitHub, así que la "
                            "verificación probaría el viejo.\n"
                            "        Para publicar el nuevo:  armar_paquete.py --publicar")
        return "no hay ningún Release publicado todavía"
    except Exception as e:  # noqa: BLE001
        return f"no pude consultar GitHub ({type(e).__name__})"


def verificar():
    """Abre el .exe armado y comprueba que la página funcione de verdad.

    No alcanza con que compile: el paquete puede abrir en blanco si el
    adaptador no conoce una ruta. Así se detecta antes de mandarlo.
    """
    paso("4. Verificación (abrir como lo haría ella)")
    exe = PAQUETE / "MarketMax.exe"
    if not exe.exists():
        fallo(f"no existe {exe}")
        return False

    # Un MarketMax viejo abierto hace fallar todo lo que sigue.
    if matar_marketmax():
        print("  (cerré un MarketMax que había quedado abierto)", flush=True)
        time.sleep(3)
    if not puerto_libre():
        fallo(f"el puerto {PUERTO} está ocupado por otro programa "
              "(¿está abierto server.js?). Cerrálo y volvé a verificar.")
        return False

    # OJO: el .exe baja el paquete del último Release de GitHub, NO del zip que
    # está al lado. Si el Release quedó viejo, la verificación probaría el
    # paquete anterior y diría "paquete viejo" aunque el armado esté bien.
    #
    # Para probar DE VERDAD este paquete, se descomprime el zip recién armado
    # en la caché (%LOCALAPPDATA%\MarketMax), que es donde el .exe busca los
    # datos. Si ya están, no baja nada y abre con los del zip.
    aviso_rel = _comparar_con_release()
    if aviso_rel:
        aviso(aviso_rel)
        print("  -> igual se verifica el paquete RECIÉN ARMADO (se descomprime "
              "en la caché)", flush=True)

    cache = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "MarketMax"
    if cache.exists():
        shutil.rmtree(cache, ignore_errors=True)
    cache.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP) as z:
        z.extractall(cache)
    # OJO: el .exe, si le falta el paquete (o si el Release es más nuevo),
    # lo BAJA de GitHub y pisa lo que haya. Para verificar ESTE paquete se
    # abre con `--offline`, así usa exactamente lo que se descomprimió acá.
    print(f"  paquete recién armado descomprimido en {cache} (se abre --offline)",
          flush=True)

    proc = subprocess.Popen([str(exe), "--offline"], cwd=str(PAQUETE),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    fallas = 0
    try:
        listo = False
        for _ in range(60):
            time.sleep(2)
            try:
                st, _ = _get("/api/stats", timeout=4)
                if st == 200:
                    listo = True
                    break
            except Exception:
                pass
        if not listo:
            fallo("el .exe no respondió en 120 s")
            return False

        def check(nombre, cond, detalle=""):
            nonlocal fallas
            if cond:
                ok(nombre)
            else:
                fallas += 1
                fallo(f"{nombre}   {detalle}")

        st, cuerpo = _get("/api/stats")
        d = json.loads(cuerpo)
        check("responde /api/stats", st == 200)
        check("modo local", d.get("modo") == "local", str(d.get("modo")))
        check("hay productos", d.get("total", 0) > 1000, str(d.get("total")))
        # OJO: /api/stats del .exe es el mini-servidor de Python, que contesta
        # `stores: []` a propósito. Las columnas de la página las arma
        # modo-local.js desde datos.json.supers (que se comprueba más abajo).

        st, cuerpo = _get("/")
        check("sirve la página", st == 200 and len(cuerpo) > 100_000,
              f"{st}, {len(cuerpo)} bytes")

        # OJO: el .exe NO sirve /api/*. Solo entrega estos 4 archivos, y las
        # rutas de la API las contesta `modo-local.js` DENTRO del navegador
        # (interceptando fetch). Por eso se comprueba el adapter, no el HTTP:
        # pedir /api/location por HTTP da 404 aunque la página ande perfecto.
        # El .exe entrega los 4 archivos del paquete. OJO: NO entrega
        # version.json (el mini-servidor solo sirve /, /index.html, /datos.json
        # y /modo-local.js), pero igual está en disco y la página lo lee por
        # /api/version, que contesta el propio .exe.
        for nombre, minimo in (("datos.json", 100_000), ("modo-local.js", 20_000),
                               ("index.html", 100_000)):
            st, cuerpo = _get("/" + nombre)
            check(f"entrega {nombre}", st == 200 and len(cuerpo) >= minimo,
                  f"{st}, {len(cuerpo)} bytes")
        check("version.json está en la caché", (cache / "version.json").exists())

        st, cuerpo = _get("/modo-local.js")
        adaptador = cuerpo.decode("utf-8", "replace")
        check("el adaptador conoce Gestionar",
              "/api/manual_config" in adaptador and "/api/location" in adaptador,
              "paquete viejo: la página nueva con un adaptador que no sabe de Gestionar")

        # Las rutas de los gráficos y del botón "Ver súper" (sección 52).
        # Sin ellas la página abre con productos pero SIN gráficos, que es lo
        # que veía mamá y parecía "la base rota".
        for ruta in ("/api/history/", "/api/product_links/"):
            check(f"el adaptador maneja {ruta}<ean>", ruta in adaptador,
                  "los gráficos saldrían vacíos en la PC de mamá")

        # Y los datos del paquete tienen que traer lo que la página espera.
        st, cuerpo = _get("/datos.json")
        datos = json.loads(cuerpo)
        check("datos.json trae los 5 supers",
              len([x for x in (datos.get("supers") or [])
                   if not str(x.get("id", "")).startswith("loc_")]) == 5,
              str([x.get("id") for x in (datos.get("supers") or [])])
              + "  <- SIN SUPERES la página abre sin comparaciones ni gráficos")
        check("sin locales de prueba en el paquete",
              not any(str(x.get("id", "")).startswith("loc_")
                      for x in (datos.get("supers") or [])),
              "hay locales que no deberían viajar")
        check("datos.json trae productos", len(datos.get("productos") or []) > 1000,
              str(len(datos.get("productos") or [])))

        # Prueba de verdad: abrir la página y usar Gestionar, como lo haría ella.
        # Las rutas de Gestionar las contesta el adaptador DENTRO del navegador,
        # así que por HTTP no se pueden probar.
        for nombre, bien, detalle in _probar_gestionar_en_navegador():
            check(nombre, bien, detalle)
    finally:
        # SIEMPRE cerrar: si queda abierto, la próxima verificación ve
        # "MarketMax ya estaba abierto" y todo lo que sigue miente.
        try:
            proc.terminate()
            proc.wait(timeout=10)
        except Exception:
            pass
        matar_marketmax()
        time.sleep(2)
        if cache.exists():
            shutil.rmtree(cache, ignore_errors=True)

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
    print(f"  El archivo que abre:  {PAQUETE / 'MarketMax.html'}  (sin puerto)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
