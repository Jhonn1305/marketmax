r"""Arma el paquete de datos diario para la PC de mama.

Genera `dist/marketmax-paquete.zip` con SOLO lo que la PC de ella necesita:

    datos.json      todo lo que hoy pide la API: productos, precios, historial,
                    favoritos, listas, alertas y precios manuales
    index.html      la pagina (la misma de siempre)
    modo-local.js   el adaptador que hace que index.html lea datos.json
    version.json    sello: fecha de los datos, cuantos productos, perfil

NO lleva la base SQLite ni los catalogos JSONL: eso es de la maquina que
scrapea. El paquete pesa unos pocos MB y se publica como asset de un GitHub
Release.

Uso:
  python utils\build_paquete.py                (arma el zip)
  python utils\build_paquete.py --publicar     (ademas lo sube al Release)

El historial se recorta a los ultimos DIAS_HISTORIAL dias. Con todo el
historial el paquete pesa cientos de MB y en un anio no entra en ningun lado.
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from catalogo_electron import publicar_en_release
from tiendas import cargar_tiendas

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "db" / "marketmax.db"
PUBLIC = BASE / "app" / "public" / "index.html"
DIST = BASE / "dist"
ZIP = DIST / "marketmax-paquete.zip"
# Tiene que coincidir con REPO en cliente/marketmax.py (ahi lo usa la PC de mama).
REPO = "Jhonn1305/marketmax"

# Cuantos dias de historial viajan. Alcanza para el grafico "Ver mas" y mantiene
# el paquete liviano. Si se sube, el zip crece proporcional.
DIAS_HISTORIAL = 120

# IDs de tiendas publicadas: la fuente es config/tiendas.json, no una lista fija.
# Si `stores` no tiene exactamente estos ids activos, el paquete sale sin
# comparaciones y no se nota hasta que la pagina abre vacia (seccion 52).
def _docs_publicos() -> tuple:
    try:
        ids = tuple(t["id"] for t in cargar_tiendas()
                    if t.get("activo", True) and (t.get("modo") or "publicado") == "publicado")
        if ids:
            return ids
    except Exception:
        pass
    return ("vea", "coto", "jumbo", "carrefour", "atomo")


DOCS = _docs_publicos()


# Codigo de acceso en claro de cada usuario (seccion 71). Lo crea
# `db/generar_acceso.py` / `preparar_acceso.bat`. `access_hash` de la base es
# sha256 y de ahi NO se puede volver al codigo: para que el paquete pueda
# subir alertas al Worker hace falta el codigo en claro, y este archivo es
# donde vive. Va por usuario, para que la PC de mama use el suyo.
ACCESO_TXT = BASE / "acceso.txt"


def _leer_acceso(usuario):
    """Devuelve el codigo `usuario-secreto` de acceso.txt, o None.

    Acepta los DOS formatos que hubo: `codigo` pelado (el de ahora) y
    `usuario=codigo` (el que escribio la primera version, que estaba mal).
    """
    try:
        for linea in ACCESO_TXT.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if not linea or linea.startswith("#"):
                continue
            valor = linea.split("=", 1)[1].strip() if "=" in linea else linea
            if valor.lower().startswith(usuario.lower() + "-"):
                return valor
    except OSError:
        pass
    return None


def conectar():
    if not DB.exists():
        sys.exit(f"No existe la base: {DB}")
    # Solo lectura: este script nunca escribe en la base de produccion.
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def armar_datos(con):
    con.row_factory = sqlite3.Row

    # La fecha de los datos es la del SUPER mas reciente, no la de cualquier
    # fila de `price_history` (seccion 54).
    #
    # POR QUE: `MAX(date)` sin filtro toma la fila mas nueva que haya, aunque sea
    # de UN solo producto. Medido el 13/12: la unica fila del 11 era un precio
    # centinela de VEA (999999) y el resto de los supers era del 10; el paquete
    # salia con `fecha_datos: 2026-12-13` y la pagina mostraba "Actualizado:
    # 2026-12-13" mientras cada chip decia "3 d". Dos fechas en la misma
    # pantalla. Un local propio de prueba con un precio cargado hoy tenia el
    # mismo efecto.
    fecha = con.execute("""
        SELECT MAX(date) d FROM price_history
        WHERE available = 1 AND price > 0 AND store_id IN (%s)
    """ % ",".join(f"'{d}'" for d in DOCS)).fetchone()["d"]
    print(f"fecha de los datos: {fecha}")

    # --- productos con su mejor precio, igual que la vista principal ---
    productos = [dict(r) for r in con.execute("""
        SELECT p.ean, p.name, p.brand, p.cats,
               p.quarantine, p.quarantine_reason,
               MIN(sp.price) AS menor, MAX(sp.price) AS mayor,
               COUNT(sp.store_id) AS n_supers
        FROM products p
        JOIN store_prices sp ON sp.ean = p.ean
        WHERE sp.available = 1 AND sp.price > 0
        GROUP BY p.ean
    """)]
    print(f"  productos: {len(productos):,}")

    # --- imágenes remotas (solo URL; nunca se bajan al paquete) ---
    # Los scrapers pueden dejar `image_url` en su JSONL. Si todavía no lo
    # hacen, el catálogo simplemente no trae imagen y la tarjeta usa su emoji.
    imagenes = {}
    imagenes_coto = {}
    imagenes_ref = {}
    try:
        imagenes_fallback = json.loads(
            (BASE / "utils" / "imagenes_fallback.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        imagenes_fallback = {}
    for ruta in (
        BASE / "VEA" / "vea_catalogo_v4.jsonl",
        BASE / "COTO" / "coto_catalogo_v1.jsonl",
        BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl",
        BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl",
        BASE / "ATOMO" / "atomo_catalogo_v1.jsonl",
        BASE / "FRAVEGA" / "fravega_catalogo_v1.jsonl",
    ):
        try:
            with ruta.open("r", encoding="utf-8", errors="replace") as fh:
                for linea in fh:
                    try:
                        d = json.loads(linea)
                    except Exception:
                        continue
                    ean = str(d.get("ean") or "")
                    img = d.get("image_url") or d.get("image") or d.get("imageUrl") or d.get("imagen") or d.get("foto")
                    if not img and isinstance(d.get("images"), list) and d["images"]:
                        primera = d["images"][0]
                        img = primera.get("imageUrl") if isinstance(primera, dict) else primera
                    if ean and isinstance(img, str) and img.startswith(("http://", "https://")):
                        # Coto a veces bloquea su CDN estático para IPs de casa.
                        # Preferir otra tienda cuando existe la misma foto.
                        if "static.cotodigital3.com.ar" in img:
                            imagenes_coto.setdefault(ean, img)
                        else:
                            imagenes.setdefault(ean, img)
                    # VEA usa un EAN interno en el JSONL para pesados, pero
                    # store_prices usa el RefId. Mapear los dos.
                    refid = str(d.get("refid") or "")
                    if refid and isinstance(img, str) and img.startswith(("http://", "https://")):
                        imagenes_ref.setdefault(refid, img)
        except OSError:
            pass
    if imagenes or imagenes_coto:
        for p in productos:
            ean = str(p["ean"])
            p["image_url"] = (imagenes.get(ean) or imagenes_ref.get(ean)
                              or imagenes_coto.get(ean))
        print(f"  imágenes remotas: {len(imagenes):,} no-Coto + "
              f"{len(imagenes_coto):,} Coto")

    # --- precios por super ---
    precios = {}
    for r in con.execute("""
        SELECT ean, store_id, price, unit_price, link, available, discount
        FROM store_prices WHERE available = 1 AND price > 0
    """):
        precios.setdefault(r["ean"], {})[r["store_id"]] = {
            "price": r["price"], "unit_price": r["unit_price"],
            "link": r["link"], "available": r["available"],
            "discount": r["discount"],
        }
    print(f"  precios: {sum(len(v) for v in precios.values()):,} filas")

    # Dos fotos de VEA que su JSONL no trae (el scraper las busca por EAN/RefId).
    fotos_extra = {
        "23220395001": "https://jumboargentina.vteximg.com.br/arquivos/ids/825624/Mix-De-Pimientos-Y-Cebolla-1-39165.jpg?v=638538141659400000",
        "33110748010": "https://jumboargentina.vteximg.com.br/arquivos/ids/761331/Galletas-De-Miel-X-1-Kg-1-14491.jpg?v=638053545997500000",
    }
    # COTO publica la foto en su CDN con el record_id del link del producto.
    # El JSONL de COTO puede faltar o estar viejo; el link si viaja en precios.
    for p in productos:
        if p.get("image_url"):
            continue
        ean = str(p["ean"])
        if fotos_extra.get(ean):
            p["image_url"] = fotos_extra[ean]
            continue
        for oferta in (precios.get(ean) or {}).values():
            link = oferta.get("link") if isinstance(oferta, dict) else None
            m = re.search(r"/R-(\d+)-", str(link or ""))
            if m:
                rid = m.group(1)
                p["image_url"] = (
                    f"https://static.cotodigital3.com.ar/sitios/fotos/large/"
                    f"{rid[:6]}00/{rid}.jpg"
                )
                break

    # Algunas fotos historicas de VEA no estan en el JSONL actual; quedan
    # guardadas por EAN. Si siguen faltando y el unico super es Atomo, usar
    # el placeholder oficial que el sitio ya devolvia antes (el filtro de
    # Atomo.py lo descartaba y la tarjeta quedaba vacia).
    # El viejo placeholder remoto de Atomo ahora responde 404. Usar un icono
    # embebido garantiza que la tarjeta no quede rota aunque no haya foto real.
    ATOMO_PLACEHOLDER = "data:image/svg+xml;charset=utf-8," + quote(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 240 240'>"
        "<rect width='240' height='240' rx='28' fill='#eef4fb'/>"
        "<path d='M78 88h84l10 100H68z' fill='none' stroke='#8ea6c4' stroke-width='9' stroke-linejoin='round'/>"
        "<path d='M96 88V72a24 24 0 0 1 48 0v16' fill='none' stroke='#8ea6c4' stroke-width='9' stroke-linecap='round'/>"
        "</svg>", safe="")
    for p in productos:
        if p.get("image_url"):
            continue
        ean = str(p["ean"])
        if imagenes_fallback.get(ean):
            p["image_url"] = imagenes_fallback[ean]
        elif "atomo" in (precios.get(ean) or {}):
            p["image_url"] = ATOMO_PLACEHOLDER

    # --- historial recortado ---
    desde = con.execute(
        "SELECT date(MAX(date), ?) FROM price_history", (f"-{DIAS_HISTORIAL} days",)
    ).fetchone()[0]
    historial = {}
    for r in con.execute("""
        SELECT ean, date, store_id, price FROM price_history
        WHERE available = 1 AND price > 0 AND date >= ?
        ORDER BY date ASC, ean ASC, store_id ASC
    """, (desde,)):
        historial.setdefault(r["ean"], {}).setdefault(r["date"], {})[r["store_id"]] = r["price"]
    print(f"  historial: {len(historial):,} productos desde {desde}")

    # --- supers ---
    # El paquete NO puede salir sin esto: sin superse la página abre con
    # productos pero sin semáforo, sin comparaciones y sin gráficos, que es el
    # "parece que la base se rompió" de la PC de mamá (sección 52).
    #
    # OJO CON EL FILTRO: `WHERE activo = 1` está bien SOLO si los ids son los
    # del documento. Si el seed guardó 'Átomo' o 'Jumbo' con mayúscula, este
    # query devuelve [] y el paquete sale mudo sin que falle nada. Por eso se
    # filtra por los documentos acá y se avisa si falta alguno (sección 53).
    supers = [dict(r) for r in con.execute(
        "SELECT id, nombre, color, orden FROM stores WHERE activo = 1 ORDER BY orden")]
    supers = [s for s in supers if s["id"] in DOCS]
    faltan = [d for d in DOCS if d not in [s["id"] for s in supers]]
    if faltan:
        print(f"  [ERROR] falta el super {', '.join(faltan)} en la tabla stores")
        print("          el paquete saldría SIN comparaciones ni gráficos")
        sys.exit(1)
    print(f"  supers: {', '.join(s['id'] for s in supers)}")

    # --- cuando se actualizo CADA super ---
    # `store_prices.updated_at` no sirve: load.py lo pisa con la hora de la
    # carga, asi que los cinco quedan con el mismo valor aunque uno haya fallado
    # hace dias. La fecha real esta en `price_history`, que escribe cada scraper
    # con los datos que bajó ESE dia.
    #
    # Si un super no trajo nada hoy, su ultima fecha queda atras y la pagina
    # puede decir "datos de ayer" en vez de mostrarlo como fresco.
    #
    # SOLO LOS 5 SUPERMERCADOS (seccion 54): los locales propios de los usuarios
    # viven en `price_history` con id `loc_...`. Como el paquete NO los lleva
    # (se sacan de `supers`), pero `actualizacion` los traia igual, un local de
    # prueba con un precio cargado HOY ponia la fecha mas nueva y el encabezado
    # decia "Actualizado: 2026-12-13" mientras todos los chips decian "3 d".
    # Se filtra por los documentos, no por `supers`, para que un local real
    # tampoco corra la fecha del paquete.
    actualizacion = {}
    for r in con.execute("""
        SELECT store_id, MAX(date) AS ultima, COUNT(*) AS puntos
        FROM price_history
        WHERE available = 1 AND price > 0
        GROUP BY store_id
    """):
        if r["store_id"] not in DOCS:
            continue
        actualizacion[r["store_id"]] = {
            "fecha": r["ultima"],
            "puntos": r["puntos"],
            "al_dia": r["ultima"] == fecha,
        }
    # Un super que hoy no trajo nada igual tiene que aparecer, marcado como viejo.
    for s in supers:
        actualizacion.setdefault(s["id"], {
            "fecha": None, "puntos": 0, "al_dia": False})
    viejos = [k for k, v in actualizacion.items() if not v["al_dia"]]
    if viejos:
        print(f"  ATENCION: sin datos de hoy -> {', '.join(viejos)}")

    # --- perfiles: favoritos, listas, alertas ---
    # Se mandan los de todos los usuarios: el archivo de mama abre con SU perfil
    # y el paquete trae el de casa, por si algun dia entra desde otra maquina.
    perfiles = {}
    accesos = {}
    for u in con.execute("SELECT id, username, access_hash FROM users"):
        uid = u["id"]
        # El codigo de acceso del perfil (seccion 71). El hash en la base es
        # sha256 del codigo `usuario-<secreto>`: el codigo en si NO se puede
        # recuperar de ahi, asi que sale de `acceso.txt` (lo escribe
        # `db/generar_acceso.py` / `preparar_acceso.bat`). Si no esta en el
        # archivo, el perfil va sin acceso y el paquete igual se arma.
        acc = _leer_acceso(u["username"])
        if acc:
            accesos[u["username"]] = acc
        perfiles[u["username"]] = {
            "favoritos": [r[0] for r in con.execute(
                "SELECT ean FROM watchlist WHERE user_id = ? AND list_name = 'Favoritos'", (uid,))],
            "listas": [dict(r) for r in con.execute(
                "SELECT ean, list_name, note, created_at FROM watchlist "
                "WHERE user_id = ?", (uid,))],
            "alertas": [dict(r) for r in con.execute(
                "SELECT ean, activo, umbral_pct, dias_freno, ultimo_aviso "
                "FROM notificaciones WHERE user_id = ?", (uid,))],
            "grupo": con.execute(
                "SELECT grupo_id FROM users WHERE id = ?", (uid,)).fetchone()["grupo_id"],
        }
    print(f"  perfiles: {', '.join(perfiles)}")
    if accesos:
        print(f"  acceso para subir alertas: {', '.join(accesos)}")

    # URL publica del tunel al servidor de Juan. El boton "Probar Telegram" del
    # paquete la usa para pedir el pong.
    #
    # OJO (seccion 69): `logs/url_publica.txt` puede quedar VIEJO (lo escribe
    # arrancar.bat una vez). La URL que esta sirviendo AHORA se lee de
    # /metrics del tunel (puerto 20241) — mismo truco que utils/tunel_atomo.py.
    # Si el tunel no esta arriba, se cae al archivo.
    telegram_ping_url = None
    host_vivo = None
    try:
        import re as _re
        import urllib.request as _u
        with _u.urlopen("http://127.0.0.1:20241/metrics", timeout=3) as r:
            txt = r.read().decode("utf-8", "replace")
        m = _re.search(r'userHostname="(https://[^"]+)"', txt)
        if m:
            host_vivo = m.group(1)
    except Exception:
        host_vivo = None
    if host_vivo:
        telegram_ping_url = host_vivo.rstrip("/") + "/api/telegram/ping"
    if not telegram_ping_url:
        try:
            u = (BASE / "logs" / "url_publica.txt").read_text(encoding="utf-8").strip()
            if u.startswith("http"):
                telegram_ping_url = u.rstrip("/") + "/api/telegram/ping"
        except Exception:
            pass
    print(f"  telegram ping: {telegram_ping_url or '(sin URL publica)'}")

    # URL del Worker de alertas (seccion 71). Se lee de `worker_url.txt` en la
    # raiz (lo crea quien despliega el Worker, una vez). Si no esta, el paquete
    # sale igual: el boton "Subir mis alertas" dice que no hay URL.
    alertas_worker_url = None
    try:
        wu = (BASE / "worker_url.txt").read_text(encoding="utf-8").strip()
        if wu.startswith("http"):
            alertas_worker_url = wu.rstrip("/") + "/alertas"
    except OSError:
        pass
    print(f"  worker alertas: {alertas_worker_url or '(sin URL del Worker)'}")

    return {
        "version": 1,
        "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fecha_datos": fecha,
        "desde_historial": desde,
        "supers": supers,
        "actualizacion": actualizacion,
        "productos": productos,
        "precios": precios,
        "historial": historial,
    }


def escribir_zip(datos):
    import zipfile

    DIST.mkdir(exist_ok=True)
    if ZIP.exists():
        ZIP.unlink()

    version = {
        "fecha_datos": datos["fecha_datos"],
        "generado": datos["generado"],
        "productos": len(datos["productos"]),
        "desde_historial": datos["desde_historial"],
        "app_version": hashlib.sha256(
            PUBLIC.read_bytes() +
            (BASE / "app" / "public" / "modo-local.js").read_bytes()
        ).hexdigest()[:16],
    }

    bruto = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
    print(f"datos.json sin comprimir: {len(bruto) / 1024 / 1024:.1f} MB")

    # Sucursales por localidad: van DENTRO de datos.json para que el modo local
    # pueda responder /api/sucursales sin servidor. Si el archivo no existe, el
    # paquete sale igual y la pagina no ofrece el selector.
    sucursales = None
    ruta_suc = BASE / "sucursales.json"
    if ruta_suc.exists():
        try:
            sucursales = json.loads(ruta_suc.read_text(encoding="utf-8"))
            print(f"  sucursales: {len(sucursales.get('localidades', []))} localidades")
        except ValueError:
            print("  [AVISO] sucursales.json ilegible: el paquete va sin sucursales")

    if sucursales:
        # Se re-serializa con las sucursales adentro.
        datos["localidades"] = sucursales.get("localidades", [])
        datos["sucursales"] = sucursales
        bruto = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
        print(f"datos.json con sucursales: {len(bruto) / 1024 / 1024:.1f} MB")

    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("datos.json", bruto)
        z.writestr("version.json", json.dumps(version, ensure_ascii=False, indent=1))
        z.write(PUBLIC, "index.html")
        # El adaptador que hace que index.html lea datos.json en vez de la API.
        # Sin este archivo la pagina abre en blanco: no hay servidor que responda.
        z.write(BASE / "app" / "public" / "modo-local.js", "modo-local.js")

    print(f"paquete: {ZIP}  ({ZIP.stat().st_size / 1024 / 1024:.1f} MB)")
    for n in ("datos.json", "version.json", "index.html", "modo-local.js"):
        print(f"   {n}")
    return version


def _token():
    """Token de GitHub para publicar.

    Se busca, en este orden:
      1. la variable de entorno GITHUB_TOKEN / GH_TOKEN
      2. `git credential fill` para el host github.com: es la MISMA credencial
         que usa el push diario, asi que si el respaldo funciona, esto tambien.

    Nunca se imprime ni se guarda en el repo.
    """
    for var in ("GITHUB_TOKEN", "GH_TOKEN"):
        t = os.environ.get(var)
        if t:
            return t.strip()

    # Git Credential Manager guarda el token del push. Se lo pide sin
    # interactuar: si no hay nada guardado, `git` devuelve vacio o falla.
    try:
        p = subprocess.run(
            ["git", "credential", "fill"],
            input="protocol=https\nhost=github.com\n\n",
            capture_output=True, text=True, timeout=20)
        for linea in (p.stdout or "").splitlines():
            if linea.startswith("password="):
                return linea.split("=", 1)[1].strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _github(metodo, ruta, token, datos=None, binario=None, tipo=None):
    """Llamada a la API de GitHub. Devuelve (status, json)."""
    url = f"https://api.github.com/repos/{REPO}{ruta}"
    if binario is None:
        cuerpo = json.dumps(datos).encode() if datos is not None else None
        cabeceras = {"Accept": "application/vnd.github+json",
                     "Content-Type": "application/json"}
    else:
        cuerpo = binario
        cabeceras = {"Accept": "application/vnd.github+json",
                     "Content-Type": tipo or "application/octet-stream"}
    cabeceras["Authorization"] = f"Bearer {token}"
    cabeceras["User-Agent"] = "MarketMax-build"

    req = urllib.request.Request(url, data=cuerpo, method=metodo, headers=cabeceras)
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            texto = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(texto) if texto.strip() else {})
    except urllib.error.HTTPError as e:
        texto = e.read().decode("utf-8", "replace")
        return e.code, {"error": texto[:400]}


def publicar(version):
    """Sube el zip como asset del release del dia usando la API REST.

    No usa `gh` (no esta instalado en esta PC). Con el token del push diario
    alcanza. Si el repo es PRIVADO, el que baja los datos tambien necesita
    credenciales: para que la PC de destino funcione sola, el repo tiene que
    ser publico.
    """
    tag = f"datos-{version['fecha_datos']}"
    token = _token()
    if not token:
        print("[ERROR] no encontre credencial de GitHub. Define GITHUB_TOKEN "
              "o configura git para github.com (git push ya funciona).")
        return False

    print(f"publicando release {tag} ...")

    # 1. ver si el release del dia ya existe
    st, rel = _github("GET", f"/releases/tags/{tag}", token)
    if st == 404:
        st, rel = _github("POST", "/releases", token, {
            "tag_name": tag,
            "name": f"Datos {version['fecha_datos']}",
            "body": f"Paquete de datos del {version['fecha_datos']}. "
                    f"{version['productos']} productos.",
        })
        if st not in (200, 201):
            print(f"[ERROR] creando el release: {st} {rel.get('error', rel)}")
            return False
    elif st != 200:
        print(f"[ERROR] consultando el release: {st} {rel.get('error', rel)}")
        return False

    release_id = rel.get("id")
    # 2. sacar el asset viejo si ya estaba (mismo dia, regenerado)
    for asset in rel.get("assets", []):
        if asset.get("name") == ZIP.name:
            _github("DELETE", f"/releases/assets/{asset['id']}", token)
            print("  reemplazando el asset del mismo dia")

    # 3. subir el zip
    upload = (f"https://uploads.github.com/repos/{REPO}/releases/{release_id}"
              f"/assets?name={ZIP.name}")
    cuerpo = ZIP.read_bytes()
    req = urllib.request.Request(upload, data=cuerpo, method="POST", headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/zip",
        "User-Agent": "MarketMax-build",
    })
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            if r.status in (200, 201):
                print(f"[OK] publicado: {ZIP.name} "
                      f"({len(cuerpo) / 1024 / 1024:.1f} MB)")
                return True
            print(f"[ERROR] subiendo el asset: HTTP {r.status}")
            return False
    except urllib.error.HTTPError as e:
        print(f"[ERROR] subiendo el asset: {e.code} "
              f"{e.read().decode('utf-8', 'replace')[:300]}")
        return False
    except OSError as e:
        print(f"[ERROR] subiendo el asset: {e}")
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--publicar", action="store_true",
                    help="sube el zip al GitHub Release del dia")
    a = ap.parse_args()

    con = conectar()
    try:
        datos = armar_datos(con)
    finally:
        con.close()
    version = escribir_zip(datos)
    tag = f"datos-{version['fecha_datos']}"
    manifest = None
    if a.publicar:
        # El codigo de salida importa: actualizar.bat lo usa para avisar.
        # `False` como codigo de salida NO funciona (bool es subclass de int y
        # False vale 0): la falla se reportaba como exito. Se usa 1 explicito.
        if not publicar(version):
            return 1
        try:
            manifest = publicar_en_release(
                datos, version, tag, DIST / "catalogo-electron", _token())
        except Exception as e:
            print(f"[ERROR] catálogo incremental: {type(e).__name__}: {e}")
            return 1
        # Qué versión quedó publicada, escrito A MANO (no con print): el paso
        # "4. Paquete de datos" de Actions quedó en verde dos veces publicando
        # un paquete con `supers: []` (sección 53), y el log del job solo se ve
        # entrando a la web. Con esto, `utils/resumen_final.py` lo lee y la
        # corrida falla si un paquete salió sin supermercados.
        marca = Path("logs") / "paquete_publicado.json"
        marca.parent.mkdir(exist_ok=True)
        marca.write_text(json.dumps({
            "publicado": True,
            "fecha_datos": datos["fecha_datos"],
            "productos": len(datos.get("productos") or []),
            "supers": [s["id"] for s in datos.get("supers") or []],
            "bytes": ZIP.stat().st_size,
            "catalogo_version": (manifest or {}).get("to_version"),
        }, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        try:
            manifest = publicar_en_release(
                datos, version, tag, DIST / "catalogo-electron", None)
        except Exception as e:
            print(f"[ERROR] catálogo incremental: {type(e).__name__}: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
