import sqlite3
import json
import os
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
VEA_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
COTO_FILE = BASE_DIR / "COTO" / "coto_catalogo_v1.jsonl"
JUMBO_FILE = BASE_DIR / "JUMBO" / "jumbo_catalogo_v1.jsonl"
CARREFOUR_FILE = BASE_DIR / "CARREFOUR" / "carrefour_catalogo_v1.jsonl"
ATOMO_FILE = BASE_DIR / "ATOMO" / "atomo_catalogo_v1.jsonl"
CFG_FILE = BASE_DIR / "config.json"
DB_FILE = Path(__file__).resolve().parent / "marketmax.db"
# Misma variable que usa app/server.js. Sirve para correr la carga contra una
# COPIA de la base (probar sin tocar la real) sin cambiar el codigo.
if os.environ.get("MARKETMAX_DB"):
    DB_FILE = Path(os.environ["MARKETMAX_DB"])

MIN_LINES_VEA = 500
MIN_LINES_COTO = 1000
MIN_LINES_JUMBO = 1000
MIN_LINES_CARREFOUR = 1000
# Atomo es chico (~3.700). Con 800 ya se nota si el barrido fallo a medias.
MIN_LINES_ATOMO = 800

# --- VEA: para reconsultar productos que desaparecieron del JSONL ---
_CFG = json.loads(CFG_FILE.read_text(encoding="utf-8")) if CFG_FILE.exists() else {}
_VEA_SC = _CFG.get("vea_salesChannel", "34")
_VEA_REGION = _CFG.get("vea_regionId", "")
_VEA_SEGMENT = _CFG.get("vea_segment_cookie", "")
_VEA_HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if _VEA_SEGMENT:
    _VEA_HEADERS["Cookie"] = f"vtex_segment={_VEA_SEGMENT}"
VEARCH = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
VEA_WORKERS = 8

# 🔥 SCHEMA MULTI-SUPER: los precios viven por producto+supermercado.
# Agregar Jumbo/Carrefour/Átomo es meter filas en `stores`, nada mas:
# no hay que crear columnas ni tocar el servidor.
# El esquema completo vive en db/esquema.py.
# ANTES estaba escrito aca, y solo con 5 tablas (products, stores,
# store_prices, price_history, manual_products). Las de usuarios las creaba
# `app/server.js`, porque en la PC la base ya existe. En GitHub Actions la base
# NO existe (esta en .gitignore) y el runner arranca de cero: la primera corrida
# completa murio en `build_paquete.py` y en `avisos_diarios.py` con
# `no such table: users`. Ver ESTADO_DEL_PROYECTO.md seccion 43.
#
# `CREATE TABLE IF NOT EXISTS` no toca lo que ya existe: en la PC esto no
# cambia nada.
# Se agrega la propia carpeta al path porque `load.py` se corre desde la raiz
# del repo (`python -u db/load.py`), y ahi `esquema` no se encuentra solo.
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
# utils/ tambien: `importar_alertas.py` vive ahi (seccion 71).
_sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "utils"))
from esquema import crear as _crear_esquema  # noqa: E402


# Los supers que hoy tienen scraper.
#
# OJO: esta constante NO es lo que activa los supers. Se probo el 13/12: estaba
# definida y no se usaba en ningun lado, asi que la tabla `stores` del runner
# quedaba vacia y el paquete salia con `supers: []`. Los 5 se siembran en
# `db/esquema.py` (INSERT OR IGNORE), que es lo que corre en cada arranque.
# Se deja aca solo como referencia de lo que se scrapea.
SUPERS_ACTIVOS = ("vea", "coto", "jumbo", "carrefour", "atomo")

# La verduleria y los productos a granel de VEA no tienen un EAN de fabricante:
# llevan un numero de la banda 200-299 que GS1 reserva para uso interno del
# comercio, y VEA lo regenera entre corridas. Esos productos se identifican con
# el RefId (el "SKU" de la ficha web), que si es estable.
PREFIJO_INTERNO_MIN = 200
PREFIJO_INTERNO_MAX = 299


def es_granel(ean):
    """EAN de la banda interna: existe, pero no identifica al producto en el tiempo."""
    if not ean or not isinstance(ean, str) or not ean.isdigit():
        return False
    if len(ean) != 13:
        return False
    return PREFIJO_INTERNO_MIN <= int(ean[:3]) <= PREFIJO_INTERNO_MAX


def clave_vea(p):
    """Clave estable de un producto de VEA: el RefId si es granel, si no el EAN.

    Antes se descartaba todo lo de la banda 200-299, y con eso se perdia el 71%
    de la verduleria (554 de 780 productos). El EAN sigue guardandose en la fila
    (para el link y para mirar la ficha), pero NO se usa como clave porque
    cambia entre corridas y partiria el historial de precios en dos.
    """
    if not p:
        return None
    ean = p.get("ean")
    if es_granel(ean):
        refid = p.get("refid")
        if refid and str(refid).isdigit():
            return str(refid)
        # Sin RefId no hay clave estable: se deja afuera antes que duplicar.
        return None
    return ean if is_valid_ean(ean) else None


def is_valid_ean(ean):
    if not ean or not isinstance(ean, str) or not ean.isdigit(): return False
    if len(ean) not in (8, 12, 13, 14): return False
    p = int(ean[:3])
    if 978 <= p <= 979: return False
    return True


def vea_lookup_ean(ean):
    """Consulta VEA por EAN. Devuelve {price, available, link, cats, name} o None.

    catalog_system ignora el stock salvo que se filtre: devuelve igual el producto
    con su precio real, así podemos recuperar los que desaparecieron del JSONL.
    """
    url = f"{VEARCH}?fq=alternateIds_Ean:{ean}&sc={_VEA_SC}"
    if _VEA_REGION:
        url += "&regionId=" + urllib.parse.quote(_VEA_REGION, safe="")

    for intento in range(3):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers=_VEA_HEADERS), timeout=25
            ) as r:
                data = json.loads(r.read())
            break
        except Exception:
            if intento == 2:
                return None
            time.sleep(2)
    else:
        return None

    if not data:
        return None

    prod = data[0]
    mejor = None
    for item in prod.get("items") or []:
        for s in item.get("sellers") or []:
            if str(s.get("sellerId")) != "1":
                continue
            off = s.get("commertialOffer") or {}
            precio = off.get("Price")
            if not precio or precio <= 0:
                continue
            cand = {
                "price": float(precio),
                "list_price": round(float(off["ListPrice"]) / 100, 2) if off.get("ListPrice") else None,
                "available": off.get("IsAvailable") is True,
                "item_id": item.get("itemId"),
            }
            if mejor is None or (cand["available"], -cand["price"]) > (mejor["available"], -mejor["price"]):
                mejor = cand

    if mejor is None:
        return None

    mejor["link"] = prod.get("link")
    mejor["cats"] = prod.get("categories", [])
    mejor["name"] = prod.get("productName")
    mejor["brand"] = prod.get("brand")
    return mejor


def recuperar_desaparecidos(eans):
    """Reconsulta en VEA los EANs que ya no vinieron en el JSONL.

    Devuelve {ean: info} sólo para los que VEA sigue conociendo.
    """
    if not eans:
        return {}

    encontrados = {}
    with ThreadPoolExecutor(max_workers=VEA_WORKERS) as ex:
        futuros = {ex.submit(vea_lookup_ean, ean): ean for ean in eans}
        for i, fut in enumerate(futuros, 1):
            ean = futuros[fut]
            try:
                info = fut.result()
            except Exception:
                info = None
            if info:
                encontrados[ean] = info
    return encontrados



def load_jsonl(filepath, source_name, min_lines):
    if not filepath.exists(): return {}
    data = {}
    line_count = 0
    granel = 0
    con_fecha = 0
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line_count += 1
            try: p = json.loads(line)
            except: continue
            if p.get("scraped_at"):
                con_fecha += 1
            # VEA trae granel: su clave sale del RefId, no del EAN.
            if source_name == "VEA":
                clave = clave_vea(p)
                if clave:
                    if es_granel(p.get("ean")):
                        granel += 1
                    data[clave] = p
                continue
            ean = p.get("ean")
            if is_valid_ean(ean): data[ean] = p
    if line_count < min_lines: return {}
    if granel:
        print(f"[{source_name}] {granel} productos a granel identificados por RefId")
    return data


# --------------------------------------------------------------- fechas reales
#
# PROBLEMA (seccion 58): este script sellaba TODO el historial con la fecha de
# hoy. Cuando un scraper falla, sus precios viejos quedan igual en la base pero
# quedan FECHADOS COMO DE HOY. Medido con la corrida #15: atomo fallo, sus
# precios eran identicos a los del 11/12, y el paquete decia
# "atomo fecha=2026-12-13 al_dia=True". El chip de la pagina le mentia a mama.
#
# DE DONDE SALE LA FECHA REAL:
#   1. `scraped_at` de los productos, si el scraper lo escribe (hoy solo Atomo).
#   2. La fecha del ARCHIVO (mtime). Funciona para los cinco porque todos los
#      scrapers escriben a un temporal y solo lo consolidan si terminaron bien:
#        - si el scraper anduvo, el archivo se acaba de escribir -> hoy
#        - si fallo, el archivo viejo NO se toco -> la fecha del archivo
#   3. Si nada de eso sirve, la fecha de hoy (con aviso).
#
# OJO CON LA ZONA HORARIA: la base guarda fechas en UTC (`date('now')`). El mtime
# tambien se toma en UTC, para que no se corra un dia segun la hora del runner.
def fecha_del_catalogo(filepath, data):
    """'YYYY-MM-DD' del dato mas nuevo de esta fuente, o None si no se sabe."""
    if not data:
        return None
    # 1. scraped_at: es el mas preciso (lo pone el scraper al escribir).
    fechas = set()
    for p in data.values():
        s = p.get("scraped_at") if isinstance(p, dict) else None
        if s:
            fechas.add(str(s)[:10])
    if fechas:
        return max(fechas)
    # 2. mtime del archivo: la red de seguridad para quien no escribe scraped_at.
    try:
        mtime = datetime.fromtimestamp(Path(filepath).stat().st_mtime, timezone.utc)
        return mtime.strftime("%Y-%m-%d")
    except OSError:
        return None



def main():
    con = sqlite3.connect(DB_FILE)
    _crear_esquema(con)

    # MIGRACION: `CREATE TABLE IF NOT EXISTS` no toca una tabla que ya existe,
    # asi que en una base vieja la columna `sku` no aparece. Se agrega a mano
    # (ALTER TABLE ADD COLUMN es barato y no reescribe la tabla).
    columnas = {r[1] for r in con.execute("PRAGMA table_info(store_prices)")}
    if "sku" not in columnas:
        con.execute("ALTER TABLE store_prices ADD COLUMN sku TEXT")
        con.commit()
        print("[MIGRACION] agregada la columna store_prices.sku")

    # MANUALES: se leen ANTES de cargar porque el barrido final y el de
    # desaparecidos tienen que dejarlos en paz (ver MANUALES_PROTEGIDOS).
    MANUALES = {r[0] for r in con.execute(
        "SELECT DISTINCT ean FROM manual_products")}
    if MANUALES:
        print(f"[MANUAL] {len(MANUALES)} producto(s) manual(es): no se tocan en esta carga")

    vea_data = load_jsonl(VEA_FILE, "VEA", MIN_LINES_VEA)
    coto_data = load_jsonl(COTO_FILE, "COTO", MIN_LINES_COTO)
    jumbo_data = load_jsonl(JUMBO_FILE, "JUMBO", MIN_LINES_JUMBO)
    carrefour_data = load_jsonl(CARREFOUR_FILE, "CARREFOUR", MIN_LINES_CARREFOUR)
    atomo_data = load_jsonl(ATOMO_FILE, "ATOMO", MIN_LINES_ATOMO)

    # La fecha REAL de los datos de cada super (seccion 58). Sin esto el
    # historial se sellaba entero con la fecha de hoy y un super caido quedaba
    # marcado como "al dia" con precios de dias atras.
    FECHAS = {}
    for sid, ruta, datos in (("vea", VEA_FILE, vea_data),
                             ("coto", COTO_FILE, coto_data),
                             ("jumbo", JUMBO_FILE, jumbo_data),
                             ("carrefour", CARREFOUR_FILE, carrefour_data),
                             ("atomo", ATOMO_FILE, atomo_data)):
        FECHAS[sid] = fecha_del_catalogo(ruta, datos)
    hoy_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Si una fuente fallo (JSONL corto por sitio caido), su dict viene vacio.
    # ANTES eso se escribia como "sin precio y sin stock" en TODOS los
    # productos: COTO devolvio 86 en vez de 38k el 23/11 y la base quedo con
    # 317 comparables de 6.643. Una fuente ausente no es una fuente vacia:
    # hay que dejar los datos viejos intactos.
    vea_ok = bool(vea_data)
    coto_ok = bool(coto_data)
    jumbo_ok = bool(jumbo_data)
    carrefour_ok = bool(carrefour_data)
    atomo_ok = bool(atomo_data)
    if not vea_ok:
        print("[AVISO] VEA no trajo datos: se conservan los valores anteriores.")
    if not coto_ok:
        print("[AVISO] COTO no trajo datos: se conservan los valores anteriores.")
    if not jumbo_ok:
        print("[AVISO] JUMBO no trajo datos: se conservan los valores anteriores.")
    if not carrefour_ok:
        print("[AVISO] CARREFOUR no trajo datos: se conservan los valores anteriores.")
    if not atomo_ok:
        print("[AVISO] ATOMO no trajo datos: se conservan los valores anteriores.")

    print("fecha real de los datos por super:")
    for sid in ("vea", "coto", "jumbo", "carrefour", "atomo"):
        f = FECHAS[sid] or "desconocida"
        marca = "" if FECHAS[sid] == hoy_utc else "  <- atrasado"
        estado = "" if ({"vea": vea_ok, "coto": coto_ok, "jumbo": jumbo_ok,
                         "carrefour": carrefour_ok, "atomo": atomo_ok}[sid]) else "  (sin datos)"
        print(f"   {sid:10s} {f}{marca}{estado}")

    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # Veredictos de la persona sobre EAN dudosos (sección 60): {ean: veredicto}.
    # Se lee una vez por carga; si la tabla no existe (base vieja) queda vacío.
    try:
        EAN_REVISADOS = dict(con.execute(
            "SELECT ean, veredicto FROM ean_revisados"))
    except sqlite3.Error:
        EAN_REVISADOS = {}
    if EAN_REVISADOS:
        print(f"EAN revisados a mano: {len(EAN_REVISADOS)} "
              f"({sum(1 for v in EAN_REVISADOS.values() if v == 'igual')} iguales, "
              f"{sum(1 for v in EAN_REVISADOS.values() if v == 'distinto')} distintos)")

    # Los motivos de cuarentena se escribieron para dos supers. Los que ya no
    # corresponden al texto se normalizan una vez, para que la pagina no muestre
    # dos versiones del mismo motivo.
    con.execute(
        "UPDATE products SET quarantine_reason = 'Sin stock en ningún súper' "
        "WHERE quarantine_reason = 'Sin stock en ambos súper'")
    con.execute(
        "UPDATE products SET quarantine_reason = "
        "'Diferencia extrema entre supers' "
        "WHERE quarantine_reason LIKE 'Diferencia extrema (%)' "
        "AND quarantine_reason NOT LIKE '% vs %'")

    rows_to_upsert = []
    # OJO: antes era solo `vea | coto`. Un producto que EXISTE SOLO en Jumbo
    # nunca entraba a la carga, asi que su fila quedaba congelada para siempre
    # con el precio y el descuento del dia que entro (6.877 filas asi al sumar
    # Jumbo). Ahora tambien entran los de Jumbo.
    all_eans = (set(vea_data.keys()) | set(coto_data.keys())
                | set(jumbo_data.keys()) | set(carrefour_data.keys())
                | set(atomo_data.keys()))
    
    for ean in all_eans:
        v = vea_data.get(ean)
        c = coto_data.get(ean)
        j = jumbo_data.get(ean)
        
        # COTO manda ~1400 nombres con \r\n al principio y al final. Si eso llega
        # a la pagina, el nombre se mete en un atributo onclick y el salto de
        # linea CORTA el atributo: el boton deja de existir y la fila queda muerta.
        # Se limpia aca, en el origen.
        #
        # El orden importa y NO es arbitrario:
        #   1. VEA, COTO, Jumbo  -> nombre "de vidriera", con mayusculas y marca.
        #   2. Carrefour         -> nombre normal, pero sus links no siempre lo
        #                           traen; igual es mejor que nada.
        #   3. Atomo             -> nombre en MINUSCULAS y abreviado ("sach",
        #                           "descr"): el ultimo recurso.
        # Atomo y Carrefour ANTES no estaban en la cadena: un producto que
        # existia SOLO en Atomo entraba a la base con "Sin nombre" aunque el
        # scraper le habia traido el nombre. Era el 37,6% de Atomo (1.308
        # productos) que la pagina no podia mostrar.
        cf0 = carrefour_data.get(ean)
        at0 = atomo_data.get(ean)
        name = ((v or {}).get("name") or (c or {}).get("name")
                or (j or {}).get("name") or (cf0 or {}).get("name")
                or (at0 or {}).get("name") or "Sin nombre")
        name = " ".join(str(name).split())
        brand = ((v or {}).get("brand") or (c or {}).get("brand")
                 or (j or {}).get("brand") or (cf0 or {}).get("brand")
                 or (at0 or {}).get("brand") or "")
        brand = " ".join(str(brand).split())
        cats = ((v or {}).get("cats") or (c or {}).get("cats")
                or (j or {}).get("cats") or (cf0 or {}).get("cats")
                or (at0 or {}).get("cats") or [])
        cats_json = json.dumps(cats, ensure_ascii=False)
        
        # price_final = precio con promo aplicada; price = precio de lista del catalog_system
        vea_price = None
        if v:
            vea_price = v.get("price_final")
            if vea_price is None:
                vea_price = v.get("price")
        vea_avail = 1 if v and v.get("available") else 0
        vea_link = v.get("link") if v else None
        vea_qty = v.get("unit_multiplier", 1) if v else 1
        vea_unit_price = (vea_price / vea_qty) if vea_price and vea_qty > 0 else None
        vea_discount = v.get("discount") if v else None
        
        coto_price = c.get("price") if c else None
        # Texto de la oferta: "-25%Dto", "3x2", "70% 2da", "1 Pago 20%".
        # El carrito decide que hacer con cada formato.
        coto_discount = c.get("discount") if c else None

        # Jumbo: igual que VEA. `price` es el precio de LISTA y `price_final`
        # el precio con la promo aplicada (Jumbo_promotions.py).
        jumbo_price = None
        if j:
            jumbo_price = j.get("price_final")
            if jumbo_price is None:
                jumbo_price = j.get("price")
        jumbo_avail = 1 if j and j.get("available") else 0
        jumbo_qty = j.get("unit_multiplier", 1) if j else 1
        jumbo_unit_price = (jumbo_price / jumbo_qty) if jumbo_price and jumbo_qty > 0 else None
        jumbo_discount = j.get("discount") if j else None
        jumbo_link = j.get("link") if j else None

        # Carrefour: a diferencia de VEA/Jumbo, el descuento real ya viene en
        # `price` (es el precio que muestra la web); `list_price` es el tachado
        # y `discount` el "-7%" calculado. Las promos condicionales (Tarjeta
        # Carrefour, 2do al 70%) NO cambian el precio: van en `promociones`.
        cf = carrefour_data.get(ean)
        carrefour_price = cf.get("price") if cf else None
        carrefour_avail = 1 if cf and cf.get("available") else 0
        carrefour_qty = cf.get("unit_multiplier", 1) if cf else 1
        carrefour_unit_price = (carrefour_price / carrefour_qty
                                if carrefour_price and carrefour_qty > 0 else None)
        carrefour_discount = cf.get("discount") if cf else None
        carrefour_link = cf.get("link") if cf else None

        # Atomo: el listado ya trae el precio exacto (verificado contra el
        # JSON-LD de la ficha, 10/10). SIN precio tachado y SIN descuento: el
        # sitio no publica contra que precio compara, asi que no hay % que sacar.
        # El scraper ya deja price=None cuando no hay stock.
        at = atomo_data.get(ean)
        atomo_price = at.get("price") if at else None
        atomo_avail = 1 if at and at.get("available") else 0
        atomo_qty = at.get("unit_multiplier", 1) if at else 1
        atomo_unit_price = (atomo_price / atomo_qty
                            if atomo_price and atomo_qty > 0 else None)
        atomo_discount = at.get("discount") if at else None
        atomo_link = at.get("link") if at else None

        coto_avail = 1 if c and c.get("available") else 0
        coto_qty = c.get("unit_multiplier", 1) if c else 1
        coto_unit_price = (coto_price / coto_qty) if coto_price and coto_qty > 0 else None
        
        coto_link = None
        if c:
            record_id = c.get("record_id")
            if record_id:
                coto_link = f"https://www.coto.com.ar/productos/_/R-{record_id}"
        
        # --- CUARENTENA ---
        # Solo se puede concluir "sin stock" si AMBAS fuentes trajeron datos.
        # Con una caida, ese juicio seria falso y mandaria todo a cuarentena.
        quarantine = 0
        quarantine_reason = None
        
        # "Sin stock en ambos super" se escribio cuando solo habia dos supers.
        # Hoy hay cuatro, y la condicion seguia mirando VEA y COTO: un producto
        # agotado en los dos pero disponible en Jumbo o Carrefour quedaba en
        # cuarentena igual (1694 productos). Ahora se exige que NINGUN super
        # que respondio lo tenga, que es lo que el motivo dice.
        #
        # OJO: solo se mira un super si respondio hoy; si no, se ignora. Si no
        # respondio ninguno, no se puede concluir nada.
        estados = []
        if vea_ok:
            estados.append(vea_avail)
        if coto_ok:
            estados.append(coto_avail)
        if jumbo_ok:
            estados.append(jumbo_avail)
        if carrefour_ok:
            estados.append(carrefour_avail)
        if atomo_ok:
            estados.append(atomo_avail)
        if estados and not any(estados):
            quarantine = 1
            quarantine_reason = "Sin stock en ningún súper"
            
        if vea_avail and vea_price is not None and vea_price < 100:
            quarantine = 1
            quarantine_reason = f"Precio VEA irrisorio (${vea_price})"

        # Diferencia extrema: antes comparaba solo VEA contra COTO. Con cuatro
        # supers se comparan TODOS los pares: si alguno difiere mas de 6x, hay
        # un error de EAN o de unidad en alguno.
        con_precio = [(sid, pr) for sid, pr, av in (
            ("vea", vea_price, vea_avail), ("coto", coto_price, coto_avail),
            ("jumbo", jumbo_price, jumbo_avail),
            ("carrefour", carrefour_price, carrefour_avail),
            ("atomo", atomo_price, atomo_avail))
            if av and pr]
        if len(con_precio) >= 2:
            barato = min(con_precio, key=lambda x: x[1])
            caro = max(con_precio, key=lambda x: x[1])
            if barato[1] > 0:
                ratio = caro[1] / barato[1]
                if ratio > 6:
                    quarantine = 1
                    quarantine_reason = (f"Diferencia extrema ({ratio:.1f}x: "
                                         f"{barato[0]} ${barato[1]:,.0f} vs "
                                         f"{caro[0]} ${caro[1]:,.0f})")

        # 🚨 DETECTOR DE EAN CRUZADO
        # Compara las primeras palabras IGNORANDO EL ORDEN: VEA y COTO a veces
        # las escriben al reves ("Aceituna Verde" vs "Aceitunas Verdes"). Mirar
        # solo las 2 primeras en orden marcaba miles de productos validos.
        if v and c:
            import unicodedata

            def _palabras(nombre):
                # Sin acentos, sin plurales simples: "aceitunas" == "aceituna".
                # TODO el nombre, no las 4 primeras palabras: VEA pone la marca
                # al final y COTO al principio, asi que cortar en 4 hacia que
                # dos productos iguales nunca compartieran nada.
                s = unicodedata.normalize("NFKD", nombre.lower())
                s = "".join(ch for ch in s if not unicodedata.combining(ch))
                out = []
                for w in s.split():
                    w = w.strip(",.-()")
                    if len(w) > 3 and w.endswith("s"):
                        w = w[:-1]
                    if w:
                        out.append(w)
                return set(out)

            def _medidas(nombre):
                # Numeros y medidas ("500 ml", "3 un", "370 gr"): dos productos
                # pueden llamarse distinto y ser el mismo si comparten la medida.
                s = unicodedata.normalize("NFKD", nombre.lower())
                s = "".join(ch for ch in s if not unicodedata.combining(ch))
                return set(re.findall(r"\d+(?:[.,]\d+)?", s.replace(",", ".")))

            words_vea = _palabras(v.get("name", ""))
            words_coto = _palabras(c.get("name", ""))

            # CRITERIO: se marca "posible error de EAN" solo si los nombres son
            # realmente incompatibles. Tres casos, de mas confiable a menos:
            #
            #   2+ palabras en comun                 -> es el mismo producto
            #   1 palabra + la misma medida           -> es el mismo producto
            #   1 palabra sola (normalmente la marca)  -> DUDA, se deja marcado
            #   ninguna palabra                       -> DUDA, se deja marcado
            #
            # Los casos dudosos NO son un error: son "sin confirmar". El
            # validador semanal contra SEPA es el que los resuelve con datos.
            letras = {w for w in (words_vea & words_coto) if not w.isdigit()}
            misma_medida = bool(_medidas(v.get("name", "")) & _medidas(c.get("name", "")))
            coinciden = len(letras) >= 2 or (len(letras) == 1 and misma_medida)

            if words_vea and words_coto and not coinciden:
                # ¿La persona ya revisó este EAN? (sección 60)
                # 'igual'     -> es el mismo producto, no se marca más
                # 'distinto'  -> es otro producto: es un EAN cruzado CONFIRMADO
                # Cualquier otro valor (o nada) -> se marca como duda, como antes.
                revisado = EAN_REVISADOS.get(ean)
                if revisado == "igual":
                    pass
                elif revisado == "distinto":
                    quarantine = 1
                    quarantine_reason = "EAN cruzado (confirmado a mano)"
                else:
                    quarantine = 1
                    quarantine_reason = "Sin confirmar (nombres distintos entre supers)"
                
        rows_to_upsert.append((
            ean, name, brand, cats_json,
            vea_price, vea_unit_price, vea_link, vea_avail,
            coto_price, coto_unit_price, coto_link, coto_avail,
            ahora, quarantine, quarantine_reason, vea_discount,
            coto_discount,
            jumbo_price, jumbo_unit_price, jumbo_link, jumbo_avail, jumbo_discount,
            carrefour_price, carrefour_unit_price, carrefour_link, carrefour_avail,
            carrefour_discount,
            atomo_price, atomo_unit_price, atomo_link, atomo_avail,
            atomo_discount
        ))
        
    # Una fuente caida no puede borrar lo que ya estaba guardado: las filas de
    # store_prices se insertan solo para los supers que SI trajeron datos, asi
    # que el super caido conserva sus precios anteriores sin hacer nada.

    con.executemany("""
        INSERT INTO products (ean, name, brand, cats, updated_at, quarantine, quarantine_reason)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(ean) DO UPDATE SET
            name=excluded.name, brand=excluded.brand, cats=excluded.cats,
            updated_at=excluded.updated_at,
            quarantine=excluded.quarantine, quarantine_reason=excluded.quarantine_reason
    """, [(r[0], r[1], r[2], r[3], r[12], r[13], r[14]) for r in rows_to_upsert])

    # Precios por super: una fila por (producto, super).
    # Si una fuente fallo, SUS filas no se tocan: se filtra por store_id.
    filas_precio = []
    if vea_ok:
        for r in rows_to_upsert:
            ean, _n, _b, _c, vea_price, vea_unit, vea_link, vea_avail, *_ = r
            if vea_price is not None or vea_link is not None:
                filas_precio.append((ean, "vea", vea_price, vea_unit, vea_link,
                                     vea_avail, r[15], ahora))
    if coto_ok:
        for r in rows_to_upsert:
            # El tuple se desarma ENTERO: si falta un campo, los siguientes se
            # corren de lugar y el descuento se lee de la columna equivocada.
            (ean, _n, _b, _c, _vp, _vu, _vl, _va,
             coto_price, coto_unit, coto_link, coto_avail,
             _ahora, _cuarentena, _motivo, _vea_dto, coto_dto, *_jumbo) = r
            if coto_price is not None or coto_link is not None:
                filas_precio.append((ean, "coto", coto_price, coto_unit, coto_link,
                                     coto_avail, coto_dto, ahora))
    if jumbo_ok:
        for r in rows_to_upsert:
            # El tuple se desarma ENTERO (ver nota de COTO arriba): son 26 campos.
            (ean, _n, _b, _c, _vp, _vu, _vl, _va,
             _cp, _cu, _cl, _ca,
             _ahora, _cuarentena, _motivo, _vea_dto, _coto_dto,
             jumbo_price, jumbo_unit, jumbo_link, jumbo_avail, jumbo_dto,
             *_carrefour) = r
            if jumbo_price is not None or jumbo_link is not None:
                filas_precio.append((ean, "jumbo", jumbo_price, jumbo_unit, jumbo_link,
                                     jumbo_avail, jumbo_dto, ahora))
    if carrefour_ok:
        for r in rows_to_upsert:
            # Atomo va DESPUES de Carrefour: se usa `*_` para el resto, si no
            # el desempaquetado se rompe cada vez que se agrega un super.
            (ean, _n, _b, _c, _vp, _vu, _vl, _va,
             _cp, _cu, _cl, _ca,
             _ahora, _cuarentena, _motivo, _vea_dto, _coto_dto,
             _jp, _ju, _jl, _ja, _jd,
             cf_price, cf_unit, cf_link, cf_avail, cf_dto, *_resto) = r
            if cf_price is not None or cf_link is not None:
                filas_precio.append((ean, "carrefour", cf_price, cf_unit, cf_link,
                                     cf_avail, cf_dto, ahora))
    if atomo_ok:
        for r in rows_to_upsert:
            # Atomo: 31 campos. Se desempaqueta ENTERO igual que los otros: si
            # falta un campo los siguientes se corren y el descuento se lee de
            # la columna equivocada (bug que ya tuvimos con COTO).
            (ean, _n, _b, _c, _vp, _vu, _vl, _va,
             _cp, _cu, _cl, _ca,
             _ahora, _cuarentena, _motivo, _vea_dto, _coto_dto,
             _jp, _ju, _jl, _ja, _jd,
             _cf_p, _cf_u, _cf_l, _cf_a, _cf_d,
             at_price, at_unit, at_link, at_avail, at_dto, *_resto) = r
            if at_price is not None or at_link is not None:
                filas_precio.append((ean, "atomo", at_price, at_unit, at_link,
                                     at_avail, at_dto, ahora))

    # Un super que respondio y NO trajo un producto significa que ese producto
    # ya no esta disponible ahi: sus filas anteriores hay que marcarlas. Si no,
    # quedan vivas con el precio y el stock de ayer para siempre.
    # OJO: solo se toca un super si su fuente respondio bien ese dia.
    #
    # Se limpia TAMBIEN el descuento: una fila muerta con "-35%" es peor que
    # una sin precio, porque si el producto vuelve a stock en otro super el
    # cartel de oferta viejo sigue ahi.
    for sid, ok in (("vea", vea_ok), ("coto", coto_ok), ("jumbo", jumbo_ok),
                    ("carrefour", carrefour_ok), ("atomo", atomo_ok)):
        if not ok:
            continue
        traidos = {f[0] for f in filas_precio if f[1] == sid}
        if not traidos:
            continue
        # `NOT IN (?,?,...)` revienta con "too many SQL variables" cuando el
        # super trae miles de productos (VEA llegaba a 23k tras recuperar el
        # granel). Una tabla temporal no tiene ese limite.
        con.execute("CREATE TEMP TABLE IF NOT EXISTS traidos (ean TEXT PRIMARY KEY)")
        con.execute("DELETE FROM traidos")
        con.executemany("INSERT OR IGNORE INTO traidos VALUES (?)",
                        [(e,) for e in traidos])
        # Los manuales NO estan en `traidos` porque nunca vienen de un JSONL.
        # Sin esta excepcion, cada actualizacion les ponia available = 0 y el
        # producto desaparecia de la pagina el dia que se cargo.
        con.execute(
            "UPDATE store_prices SET available = 0, discount = NULL, updated_at = ? "
            "WHERE store_id = ? AND available = 1 "
            "AND ean NOT IN (SELECT ean FROM traidos) "
            "AND ean NOT IN (SELECT ean FROM manual_products)",
            (ahora, sid),
        )
    con.execute("DROP TABLE IF EXISTS temp.traidos")

    if filas_precio:
        # SKU por (super, ean). Hoy solO Atomo lo trae en el JSONL (`id`, que es
        # el data-id-product del sitio). Se resuelve aca con un dict en vez de
        # agregar un campo mas a cada tuple: los tuples se desempaquetan por
        # POSICION y ya se rompieron antes al agregar un super.
        skus = {}
        for ean, at in (atomo_data or {}).items():
            if at.get("id"):
                skus[(ean, "atomo")] = str(at["id"])
        filas_precio = [
            f + (skus.get((f[0], f[1])),) for f in filas_precio
        ]
        con.executemany("""
            INSERT INTO store_prices (ean, store_id, price, unit_price, link, available, discount, updated_at, sku)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(ean, store_id) DO UPDATE SET
                price=excluded.price, unit_price=excluded.unit_price,
                link=excluded.link, available=excluded.available,
                discount=excluded.discount, updated_at=excluded.updated_at,
                sku=COALESCE(excluded.sku, store_prices.sku)
        """, filas_precio)

    # Barrido final: una fila SIN STOCK no debe conservar precio ni descuento.
    # Su precio no sirve para comparar (no se puede comprar) y hacia dos cosas
    # malas: inflaba el conteo de "comparables" y ensuciaba el historial de
    # precios con valores que ya no existen.
    #
    # OJO CON EL ORDEN: esto va DESPUES del INSERT. Si se hace antes, el INSERT
    # vuelve a escribir el precio de las filas sin stock y el barrido no sirve
    # de nada (paso el 1/12/2026: 18.406 filas quedaron con precio muerto).
    # Se aplica solo a los supers que respondieron bien hoy.
    for sid, ok in (("vea", vea_ok), ("coto", coto_ok), ("jumbo", jumbo_ok),
                    ("carrefour", carrefour_ok), ("atomo", atomo_ok)):
        if ok:
            con.execute(
                "UPDATE store_prices SET price = NULL, unit_price = NULL, discount = NULL "
                "WHERE store_id = ? AND available = 0 AND price IS NOT NULL",
                (sid,),
            )

    
    # 🚩 PRODUCTOS QUE SALIERON DEL CATÁLOGO.
    # Antes de flaggearlos, se reconsultan contra VEA: puede que el scrape no los
    # haya traído (sin stock al momento, cambio de categoría) y sigan existiendo
    # con otro precio. Si VEA los conoce, se usan esos datos en lugar del dato viejo.
    #
    # Si VEA fallo, "salio del catalogo" es mentira: no hay nada que comparar.
    # Se saltea el bloque entero para no flaggear todo el catalogo de una vez.
    # Los MANUALES quedan afuera: por definicion no vienen de ningun scraper, y
    # si entraran aca se los marcaria "ya no existe en VEA" y quedarian con
    # quarantine = 1 (o sea, ocultos de la pagina).
    vigentes = {r[0] for r in rows_to_upsert}
    desaparecidos = [] if not vea_ok else [
        ean for (ean,) in con.execute(
            "SELECT DISTINCT ean FROM store_prices WHERE available = 1"
        ).fetchall()
        if ean not in vigentes and ean not in MANUALES
    ]

    recuperados = {}
    if desaparecidos:
        print(f"[*] {len(desaparecidos)} productos fuera del JSONL: reconsultando VEA...")
        recuperados = recuperar_desaparecidos(desaparecidos)
        print(f"[*] recuperados desde VEA: {len(recuperados)}")

    fantasma = 0
    for ean in desaparecidos:
        info = recuperados.get(ean)
        if info and not info["available"]:
            # Existe en VEA pero sin stock: se guarda el precio real y se flaggea.
            con.execute(
                "INSERT INTO store_prices (ean, store_id, price, unit_price, link, available, discount, updated_at) "
                "VALUES (?, 'vea', ?, ?, NULL, 0, NULL, ?) "
                "ON CONFLICT(ean, store_id) DO UPDATE SET "
                "price=excluded.price, unit_price=excluded.unit_price, "
                "available=0, discount=NULL, updated_at=excluded.updated_at",
                (ean, info["price"], info["price"], ahora),
            )
            con.execute(
                "UPDATE products SET quarantine = 1, quarantine_reason = ? WHERE ean = ?",
                (f"Flag: sin stock en VEA (${info['price']:,.0f})".replace(",", "."), ean),
            )
            fantasma += 1
        elif info:
            # Existe y tiene stock: vuelve a la lista sin flag.
            con.execute(
                "INSERT INTO store_prices (ean, store_id, price, unit_price, link, available, discount, updated_at) "
                "VALUES (?, 'vea', ?, ?, ?, 1, NULL, ?) "
                "ON CONFLICT(ean, store_id) DO UPDATE SET "
                "price=excluded.price, unit_price=excluded.unit_price, "
                "link=COALESCE(excluded.link, store_prices.link), available=1, "
                "discount=NULL, updated_at=excluded.updated_at",
                (ean, info["price"], info["price"], info["link"], ahora),
            )
            con.execute(
                "UPDATE products SET quarantine = 0, quarantine_reason = NULL, "
                "cats = CASE WHEN ? != '[]' THEN ? ELSE cats END WHERE ean = ?",
                (json.dumps(info["cats"], ensure_ascii=False),
                 json.dumps(info["cats"], ensure_ascii=False), ean),
            )
        else:
            # VEA ya no lo conoce: se flaggea sin tocar el precio viejo.
            # El stock de COTO solo se pisa si COTO trajo datos de verdad.
            con.execute(
                "UPDATE store_prices SET available = 0 "
                "WHERE ean = ? AND store_id IN ('vea'"
                + (", 'coto'" if coto_ok else "")
                + (", 'jumbo'" if jumbo_ok else "")
                + (", 'carrefour'" if carrefour_ok else "")
                + (", 'atomo'" if atomo_ok else "") + ")",
                (ean,),
            )
            con.execute(
                "UPDATE products SET quarantine = 1, "
                "quarantine_reason = 'Flag: ya no existe en VEA' WHERE ean = ?",
                (ean,),
            )
            fantasma += 1

    # 📈 GUARDAR HISTORIAL (una fila por ean+super, CON LA FECHA REAL del dato)
    # Con una fuente caida, el punto de hoy quedaria con ese super en NULL y el
    # grafico "Ver mas" mostraria una caida que nunca existio.
    #
    # CAMBIO DE LA SECCION 58: antes todo se sellaba con `hoy`. En la corrida #15
    # atomo fallo y sus precios viejos (del 11) quedaron fechados como del 13,
    # asi que el paquete decia "atomo al dia" con datos de hace tres dias.
    # Ahora cada super sella con SU fecha (FECHAS), y se limpia solo la fecha de
    # cada super que si trajo datos, no un `date = hoy` global.
    if vea_ok and coto_ok:
        historial_rows = []
        for fila in filas_precio:
            # Los primeros 8 campos son ean, store, price, unit, link, avail,
            # desc, ts. El 9no es el SKU (se agrego despues): se ignora aca.
            # Se toma por POSICION y no con `*` para que agregar un campo mas
            # adelante no rompa este desempaquetado.
            ean, store_id, price, unit_price, _link, avail, _desc, _ts = fila[:8]
            if avail != 1:
                continue
            fecha_super = FECHAS.get(store_id) or hoy_utc
            historial_rows.append((ean, fecha_super, store_id, price,
                                   unit_price, avail))

        # Se borra SOLO la fecha que se va a volver a escribir, por super.
        # Antes era `DELETE ... WHERE date = date('now')`: si un super sellaba
        # con su fecha real, ese dia no se pisaba y quedaban filas duplicadas.
        por_fecha_super = sorted({(r[1], r[2]) for r in historial_rows})
        for fecha, sid in por_fecha_super:
            con.execute("DELETE FROM price_history WHERE date = ? AND store_id = ?",
                        (fecha, sid))

        con.executemany("""
            INSERT INTO price_history (ean, date, store_id, price, unit_price, available)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(ean, date, store_id) DO UPDATE SET
                price=excluded.price, unit_price=excluded.unit_price,
                available=excluded.available
        """, historial_rows)

        selladas = {}
        for r in historial_rows:
            selladas[r[1]] = selladas.get(r[1], 0) + 1
        for f, n in sorted(selladas.items()):
            print(f"   historial sellado {f}: {n:,} filas")

    con.commit()

    # ALERTAS DEL PAQUETE (seccion 71): en Actions la base nace de cero y no
    # hay usuarios ni campanitas. El paquete de mama sube sus alertas al
    # Worker, que las deja en `alertas_usuarios.json`; aca se pasan a la base
    # como si se hubieran marcado en la web. Sin esto, en la corrida diaria
    # `avisos_diarios.py` no tiene a quien avisar.
    try:
        from importar_alertas import importar as _importar_alertas
        _importar_alertas(con, Path(__file__).resolve().parent.parent
                          / "alertas_usuarios.json")
    except Exception as e:  # noqa: BLE001
        print(f"[AVISO] no se pudieron importar las alertas del paquete: {e}")
    con.commit()

    comp = con.execute("""
        SELECT COUNT(*) FROM (
            SELECT ean FROM store_prices WHERE price IS NOT NULL
            GROUP BY ean HAVING COUNT(*) >= 2)
    """).fetchone()[0]
    baneados = con.execute("SELECT COUNT(*) FROM products WHERE quarantine=1").fetchone()[0]
    
    print(f"[OK] Carga finalizada. Comparables: {comp} | Baneados: {baneados} | "
          f"Fuera de catálogo: {fantasma} | Recuperados de VEA: {len(recuperados)}")
    if not (vea_ok and coto_ok):
        print("[AVISO] No se guardo el historial de hoy: faltaron datos de una fuente.")
    con.close()

if __name__ == "__main__":
    main()
