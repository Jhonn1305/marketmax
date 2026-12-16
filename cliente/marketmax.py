r"""MarketMax en la PC de mama: abre la pagina (el .html) y nada mas.

DESDE LA SECCION 53 ESTE PROGRAMA SOLO ABRE EL MarketMax.html.
  Antes levantaba un servidor en el puerto 3000 para que la pagina pudiera leer
  `datos.json` por fetch. Eso traia tres problemas que se veian seguido:
    - dos MarketMax abiertos peleaban el puerto y uno servia datos del otro;
    - `localStorage` (los favoritos) queda atado al puerto: si el 3000 lo
      ocupaba otro programa, parecian perdidos;
    - y en la PC de mama el `.exe` que contestaba podia ser uno viejo que
      tiraba datos vacios, y la pagina abria SIN comparaciones ni graficos.

  Con los datos EMBEBIDOS en el MarketMax.html no hace falta servidor. Este
  `.exe` existe solo para que ella tenga un icono para hacer doble clic.

  RARA VEZ BAJA ALGO. El .html es una foto: trae los precios del dia que se
  armo. La unica vez que este programa baja algo es cuando en la carpeta NO hay
  ningun MarketMax.html (primera vez, o se borro). En ese caso baja el paquete
  publicado en GitHub y arma el .html con ESOS datos, igual que lo hace
  `armar_paquete.py`. Si ya hay un .html, se abre ese y no se toca nada.

  OJO CON LOS DATOS EN UN <script>: si el JSON trae `</script>` en algun nombre
  de producto cortaria el script antes de tiempo. Se escapa `<` como
  `\\u003c`, que es JSON valido y no cambia el significado. Lo mismo con
  U+2028 y U+2029, que en JavaScript son fin de linea. (Es la misma regla que
  aplica `armar_paquete.py`; si una cambia, la otra tambien.)

DONDE SE GUARDA LO QUE LA PERSONA CAMBIA:
  en el `localStorage` del navegador, para el archivo `file://`. Sigue atado al
  navegador y al LUGAR del archivo: si lo mueve de carpeta, el navegador lo
  trata como otro sitio y parece que los favoritos se perdieron. Por eso el
  `.exe` lo busca al lado suyo primero y NO en una carpeta temporal (que se
  borra en cada arranque).

Uso:
  MarketMax.exe             (lo normal: doble clic)
  MarketMax.exe --arpdf RUTA (lo usa Windows cuando el .exe es el programa
                              predeterminado para abrir los .html)
  MarketMax.exe --no-abrir  (solo verificar que encuentre el .html)
"""
import argparse
import io
import json
import os
import re
import sys
import urllib.error
import urllib.request
import webbrowser
import zipfile
from pathlib import Path

# ------------------------------------------------------------------ config
REPO = "Jhonn1305/marketmax"
# El .exe armado por PyInstaller vive en %TEMP%\_MEIxxxx y esa carpeta se borra
# al salir: los datos NO pueden quedar ahi.
FROZEN = getattr(sys, "frozen", False)
AQUI = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
# Donde se busca el .html, en orden. 'datos' es la cache del .exe viejo (por si
# ella ya tenía sus favoritos ahí y no queremos mudarle el sitio).
CACHE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "MarketMax"
BUSQUEDA = [AQUI, AQUI / "paquete", CACHE]


def log(msg=""):
    print(msg, flush=True)


def html_actual():
    """El MarketMax.html que hay que abrir, o None."""
    for carpeta in BUSQUEDA:
        f = carpeta / "MarketMax.html"
        if f.exists():
            return f
    return None


# ------------------------------------------------------------------ descarga
def ultimo_release():
    """(tag, url_del_zip) del ultimo release de datos, o (None, None).

    Marca `sin_permiso` en el llamador cuando GitHub responde 404: en un repo
    publico 404 significa "no hay releases todavia"; en uno privado significa
    "no tengo permiso de leer". El mensaje al usuario cambia segun el caso.
    """
    api = f"https://api.github.com/repos/{REPO}/releases"
    req = urllib.request.Request(api, headers={"User-Agent": "MarketMax"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            releases = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            log("  GitHub respondió 404.")
            log(f"  Con un repositorio PRIVADO ese 404 significa 'sin permiso'.")
            log(f"  El repo {REPO} tiene que ser PUBLICO, o configurar un token.")
        elif e.code == 403:
            log("  GitHub bloqueó la consulta (límite de pedidos). Probá más tarde.")
        else:
            log(f"  GitHub respondió {e.code}.")
        return None, None
    except (urllib.error.URLError, TimeoutError) as e:
        log(f"  No pude llegar a GitHub: {e}")
        log("  Revisá la conexión a internet.")
        return None, None

    if not releases:
        log("  El repositorio no tiene ningún release publicado todavía.")
        log("  El paquete se publica solo con la actualización diaria.")
        return None, None

    for rel in releases:
        if not rel.get("tag_name", "").startswith("datos-"):
            continue
        for asset in rel.get("assets", []):
            if asset["name"].endswith(".zip"):
                return rel["tag_name"], asset["browser_download_url"]
    log("  Hay releases pero ninguno tiene el paquete (.zip).")
    return None, None


def armar_html(datos_bruto, pagina, adaptador):
    """El mismo procedimiento que `armar_paquete.armar_html()`, con texto.

    Se duplica a proposito: `armar_paquete.py` NO viaja en el paquete (usa la
    base y git), asi que el .exe no puede importarlo ni tiene que poder.
    """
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


def bajar_y_armar():
    """No hay ningun .html: baja el paquete publicado y lo arma. Path o None."""
    tag, url = ultimo_release()
    if not url:
        return None
    log(f"  bajando {tag} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "MarketMax"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = r.read()
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
        log(f"  no pude bajar los datos: {e}")
        return None
    log(f"  {len(data) / 1024 / 1024:.1f} MB recibidos")

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        datos = z.read("datos.json")
        pagina = z.read("index.html").decode("utf-8")
        adaptador = z.read("modo-local.js").decode("utf-8")
        version = z.read("version.json")
    json.loads(datos)          # si viene roto, el .html abriria en blanco

    # CONSERVAR LOS DATOS QUE EL RELEASE NO TRAE (seccion 73):
    # En GitHub Actions no existen `acceso.txt` ni `worker_url.txt` (estan
    # gitignored), asi que el `datos.json` del Release sale con `accesos: {}`
    # y `alertas_worker_url: null`. Si el .exe rearmara el .html solo con eso,
    # "Subir mis alertas" y "Probar Telegram" dejarian de andar en la PC que
    # se actualizo. Se copian del html que habia antes.
    try:
        d = json.loads(datos)
        viejo = html_actual()
        if viejo is not None and viejo.exists():
            previo = json.loads(
                re.search(r'id="mm-datos"[^>]*>(.*?)</script>',
                          viejo.read_text(encoding="utf-8"), re.S).group(1))
            if not d.get("accesos") and previo.get("accesos"):
                d["accesos"] = previo["accesos"]
            if not d.get("alertas_worker_url") and previo.get("alertas_worker_url"):
                d["alertas_worker_url"] = previo["alertas_worker_url"]
            if not d.get("telegram_ping_url") and previo.get("telegram_ping_url"):
                d["telegram_ping_url"] = previo["telegram_ping_url"]
            # armar_html espera BYTES (les escapa <, U+2028...): antes aca se
            # dejaba como str y reventaba con 'str' object has no attribute
            # 'decode' (seccion 73). Con el .exe viejo no pasaba porque no
            # habia conservacion.
            datos = json.dumps(d, ensure_ascii=False,
                               separators=(",", ":")).encode("utf-8")
    except Exception:  # noqa: BLE001   si algo raro, se arma como vino
        pass

    destino = AQUI / "MarketMax.html"
    destino.write_text(armar_html(datos, pagina, adaptador), encoding="utf-8")
    (AQUI / "version.json").write_bytes(version)
    log(f"  armado {destino} ({destino.stat().st_size / 1024 / 1024:.1f} MB)")
    return destino


def fecha_local():
    """La fecha_datos del version.json que hay al lado del .html, o None."""
    for carpeta in BUSQUEDA:
        f = carpeta / "version.json"
        if f.exists():
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                return d.get("fecha_datos")
            except (OSError, ValueError):
                return None
    return None


def actualizar_si_hay_nueva():
    """Chequea si el Release del dia es mas nuevo que el .html que hay.

    AHORA (seccion 73) el .exe se actualiza solo: antes solo bajaba si NO habia
    .html y la foto quedaba vieja para siempre (el 16/12 la PC tenia datos del
    14). Si el Release tiene otra fecha, baja el zip y rearma el .html.

    Si no hay internet o el release falla, NO rompe: devuelve el .html que ya
    estaba (la pagina tiene que abrir igual, con los datos que tenga).
    Devuelve el Path del .html a abrir, o None.
    """
    actual = html_actual()
    if actual is None:
        return bajar_y_armar()
    tag, url = ultimo_release()
    if not url:
        return actual
    # El tag es "datos-YYYY-MM-DD"; la fecha va adentro del nombre.
    fecha_release = tag[len("datos-"):] if tag and tag.startswith("datos-") else None
    local = fecha_local()
    if not fecha_release or local == fecha_release:
        return actual
    log(f"  hay datos nuevos ({fecha_release}): el html es del {local or '?'}.")
    log("  bajando el paquete nuevo ...")
    nuevo = bajar_y_armar()
    return nuevo or actual


# ------------------------------------------------------------------ navegador
def abrir_en_el_navegador(archivo):
    """Abre el .html. En Windows, por el shell, para que use su navegador."""
    if os.name == "nt":
        os.startfile(str(archivo))       # usa el programa predeterminado de .html
    else:
        webbrowser.open(archivo.as_uri())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arpdf", metavar="RUTA",
                    help="abrir este .html (lo pasa Windows)")
    ap.add_argument("--no-abrir", action="store_true",
                    help="no abrir el navegador, solo verificar")
    a = ap.parse_args()

    log("=" * 52)
    log("  MarketMax")
    log("=" * 52)

    # Windows pasa un ARGUMENTO con la ruta cuando el .exe es el programa
    # predeterminado de los .html. Si la ruta parece un .html, ese manda.
    archivo = None
    if a.arpdf:
        cand = Path(a.arpdf)
        if cand.suffix.lower() in (".html", ".htm") and cand.exists():
            archivo = cand
        else:
            log(f"  (no hay ningún .html en {a.arpdf})")
    archivo = archivo or html_actual()

    if archivo is None:
        log()
        log("  No hay ningún MarketMax.html en la carpeta.")
        log("  Lo bajo del paquete del día y lo armo...")
        archivo = bajar_y_armar()
    else:
        # Se actualiza solo si el Release del día es mas nuevo (seccion 73).
        # Antes solo bajaba si NO habia .html: la foto quedaba vieja para
        # siempre (el 16/12 la PC tenia datos del 14). Sin internet no rompe.
        archivo = actualizar_si_hay_nueva() or archivo

    if archivo is None:
        log()
        log("  No pude conseguir la página.")
        log()
        log("  Si el mensaje de arriba dijo 404 o 'sin permiso':")
        log(f"    el repositorio {REPO} tiene que ser PUBLICO,")
        log("    o pedile a quien lo mantiene la carpeta MarketMax-para-mama.")
        log()
        input("  Enter para cerrar...")
        return 1

    if a.no_abrir:
        log(f"  Encontrado: {archivo}")
        return 0

    log(f"  Abriendo: {archivo.name}")
    # NO se relanza el navegador acá: si el .html ya viene abierto, abrirlo de
    # nuevo mete una segunda ventana (lo vio la verificación: "Abierto 2 veces").
    # Se abre esa misma dirección y el navegador reusa la ventana.
    #
    # OJO CON EL CWD: si este .exe quedó como programa predeterminado de los
    # .html, Windows arranca el navegador (y a los hijos que heredan carpeta de
    # trabajo) con la carpeta de ESTE programa. Abrir una consola con Python
    # ahí haría que el arranque del día falle al borrar/mover esta carpeta.
    # Se intenta soltar la referencia antes de salir; igual es cortés sacar al
    # .exe de esa asociación (el LEEME lo explica).
    try:
        os.chdir(CACHE if CACHE.exists() else Path.home())
    except OSError:
        pass
    try:
        abrir_en_el_navegador(archivo)
    except OSError as e:
        log(f"  No pude abrir el navegador: {e}")
        log(f"  Abrí el archivo a mano: {archivo}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
