import sqlite3
import json
import os
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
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
from tiendas import cargar_tiendas  # noqa: E402


# Los supers que hoy tienen scraper.
#
# OJO: esta constante NO es lo que activa los supers. Se probo el 13/12: estaba
# definida y no se usaba en ningun lado, asi que la tabla `stores` del runner
# quedaba vacia y el paquete salia con `supers: []`. Los 5 se siembran en
# `db/esquema.py` (INSERT OR IGNORE), que es lo que corre en cada arranque.
# Se deja aca solo como referencia de lo que se scrapea.
SUPERS_ACTIVOS = ("vea", "coto", "jumbo", "carrefour", "atomo")

# Casos confirmados por imagen/inspección donde Fravega reutiliza el EAN de
# otro producto y los nombres comparten demasiadas palabras como para que el
# heurístico general los separe (Folios Extra Cristal vs Extra Transparente).
CONFLICTOS_FRAVEGA_CONFIRMADOS = {"7796893002049"}


@dataclass(frozen=True)
class TiendaDef:
    id: str
    nombre: str
    archivo: Path
    min_lineas: int
    campos_precio: tuple
    color: str
    orden: int
    link_por_record_id: bool = False
    sku_campo: str | None = None


TIENDAS = (
    TiendaDef("vea", "VEA", VEA_FILE, MIN_LINES_VEA, ("price_final", "price"), "#6fbf73", 10),
    TiendaDef("coto", "COTO", COTO_FILE, MIN_LINES_COTO, ("price",), "#d95d52", 20, True),
    TiendaDef("jumbo", "Jumbo", JUMBO_FILE, MIN_LINES_JUMBO, ("price_final", "price"), "#0d5c2b", 30),
    TiendaDef("carrefour", "Carrefour", CARREFOUR_FILE, MIN_LINES_CARREFOUR, ("price",), "#0057a0", 40),
    TiendaDef("atomo", "Átomo", ATOMO_FILE, MIN_LINES_ATOMO, ("price",), "#f5a000", 50, False, "id"),
    TiendaDef("fravega", "Fravega", BASE_DIR / "FRAVEGA" / "fravega_catalogo_v1.jsonl",
              1000, ("price",), "#b71c1c", 60, False, "sku"),
)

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



def config_tiendas() -> dict:
    try:
        return {str(t.get("id")): t for t in cargar_tiendas()}
    except Exception:
        return {}


def tienda_publica(td: TiendaDef, cfg: dict) -> bool:
    c = cfg.get(td.id)
    if not c:
        return td.id != "fravega"
    return bool(c.get("activo", True)) and (c.get("modo") or "publicado") == "publicado"


def sincronizar_tiendas(con, cfg: dict) -> None:
    """La tabla stores sigue siendo la fuente de la UI; se actualiza desde config."""
    for td in TIENDAS:
        c = cfg.get(td.id) or {}
        con.execute(
            "INSERT INTO stores(id,nombre,color,orden,activo) VALUES(?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET nombre=excluded.nombre, color=excluded.color, "
            "orden=excluded.orden, activo=excluded.activo",
            (td.id, c.get("nombre") or td.nombre, c.get("color") or td.color,
             int(c.get("orden") or td.orden), 1 if tienda_publica(td, cfg) else 0),
        )
    con.commit()


def normalizar_oferta(td: TiendaDef, item: dict | None) -> dict | None:
    """Unifica el formato crudo de cada scraper antes de tocar la DB."""
    if not isinstance(item, dict):
        return None
    precio = None
    for campo in td.campos_precio:
        if item.get(campo) is not None:
            precio = item.get(campo)
            break
    qty = item.get("unit_multiplier", 1)
    try:
        qty = float(qty) if qty else 1
    except (TypeError, ValueError):
        qty = 1
    unitario = (precio / qty) if precio and qty > 0 else None
    if td.link_por_record_id:
        rid = item.get("record_id")
        link = f"https://www.coto.com.ar/productos/_/R-{rid}" if rid else None
    else:
        link = item.get("link")
    sku = None
    if td.sku_campo:
        sku = item.get(td.sku_campo)
    return {
        "price": precio,
        "unit_price": unitario,
        "link": link,
        "available": 1 if item.get("available") else 0,
        "discount": item.get("discount"),
        "sku": str(sku) if sku is not None else None,
    }


def palabras_nombre(nombre) -> set:
    s = unicodedata.normalize("NFKD", str(nombre or "").lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    out = []
    for w in s.split():
        w = w.strip(",.-()")
        if len(w) > 3 and w.endswith("s"):
            w = w[:-1]
        if w:
            out.append(w)
    return set(out)


def medidas_nombre(nombre) -> set:
    s = unicodedata.normalize("NFKD", str(nombre or "").lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return set(re.findall(r"\d+(?:[.,]\d+)?", s.replace(",", ".")))


def firma_medidas(nombre) -> dict:
    """Medidas comparables: volumen ml, peso g, largo mm y cantidad de pack."""
    s = unicodedata.normalize("NFKD", str(nombre or "").lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).replace("cm³", "cm3")
    vol, masa, largo, pack = set(), set(), set(), set()
    for val, unit in re.findall(r"(\d+(?:[.,]\d+)?)\s*(ml|cc|cm3|litros?|litro|lts|lt|l)\b", s):
        v = float(val.replace(",", "."))
        vol.add(round(v if unit in ("ml", "cc", "cm3") else v * 1000, 3))
    for val, unit in re.findall(r"(\d+(?:[.,]\d+)?)\s*(mg|kilos?|kgs?|kg|gramos?|grs?|gr|g)\b", s):
        v = float(val.replace(",", "."))
        masa.add(round(v * (1000 if unit.startswith("k") else 0.001 if unit == "mg" else 1), 3))
    for val, unit in re.findall(r"(\d+(?:[.,]\d+)?)\s*(milimetros?|mm|centimetros?|cm|metros?|mts?|mt|m)\b", s):
        v = float(val.replace(",", "."))
        factor = 1 if unit in ("mm", "milimetros", "milimetro") else 10 if unit in ("cm", "centimetros", "centimetro") else 1000
        largo.add(round(v * factor, 3))
    for m in re.finditer(r"\b(?:caja|pack|set|combo|bulto)\s*(?:x|de)?\s*(\d+)\b", s):
        pack.add(int(m.group(1)))
    for m in re.finditer(r"\bx\s*(\d+)\s*(?:unidades?|unid\.?|uds?\.?|u|pcs|piezas?|hojas?)\b", s):
        pack.add(int(m.group(1)))
    for m in re.finditer(r"\b(\d+)\s*(?:unidades?|unid\.?|uds?\.?|pcs|piezas?|hojas?)\b", s):
        pack.add(int(m.group(1)))
    for m in re.finditer(r"\bx\s*(\d+)\b(?!\s*(?:ml|cc|cm3|mm|cm|mts?|mt|m|kg|kgs?|g|gr|grs?|l|lt|lts|litros?)\b)", s):
        pack.add(int(m.group(1)))
    return {"vol": vol, "masa": masa, "largo": largo, "pack": pack}


def medidas_compatibles(a, b) -> bool:
    fa, fb = firma_medidas(a), firma_medidas(b)
    for k in ("vol", "masa", "largo"):
        if fa[k] and fb[k] and not (fa[k] & fb[k]):
            return False
    if fa["pack"] or fb["pack"]:
        if (fa["pack"] or {1}) != (fb["pack"] or {1}):
            return False
    return True


def nombres_compatibles(a, b) -> bool:
    if not medidas_compatibles(a, b):
        return False
    wa = palabras_nombre(a)
    wb = palabras_nombre(b)
    if not wa or not wb:
        return True
    letras = {w for w in (wa & wb) if not w.isdigit()}
    misma_medida = bool(medidas_nombre(a) & medidas_nombre(b))
    return len(letras) >= 2 or (len(letras) == 1 and misma_medida)


def ean_de_item(td: TiendaDef, item: dict) -> str | None:
    if td.id == "vea":
        return clave_vea(item)
    ean = str(item.get("ean") or "").strip()
    return ean if is_valid_ean(ean) else None


def main():
    con = sqlite3.connect(DB_FILE)
    _crear_esquema(con)

    # MIGRACION: `CREATE TABLE IF NOT EXISTS` no toca una tabla que ya existe,
    # asi que en una base vieja la columna `sku` no aparece.
    columnas = {r[1] for r in con.execute("PRAGMA table_info(store_prices)")}
    if "sku" not in columnas:
        con.execute("ALTER TABLE store_prices ADD COLUMN sku TEXT")
        con.commit()
        print("[MIGRACION] agregada la columna store_prices.sku")

    cfg = config_tiendas()
    sincronizar_tiendas(con, cfg)
    tiendas = [td for td in TIENDAS if tienda_publica(td, cfg)]

    # MANUALES: se leen ANTES de cargar porque el barrido final y el de
    # desaparecidos tienen que dejarlos en paz.
    MANUALES = {r[0] for r in con.execute(
        "SELECT DISTINCT ean FROM manual_products")}
    if MANUALES:
        print(f"[MANUAL] {len(MANUALES)} producto(s) manual(es): no se tocan en esta carga")

    datos = {}
    FECHAS = {}
    ok = {}
    for td in tiendas:
        d = load_jsonl(td.archivo, td.id.upper(), td.min_lineas)
        datos[td.id] = d
        FECHAS[td.id] = fecha_del_catalogo(td.archivo, d)
        ok[td.id] = bool(d)
    hoy_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Una fuente ausente no es una fuente vacia: si un JSONL falla se dejan
    # intactos sus precios viejos y no participa de las conclusiones de stock.
    print("fecha real de los datos por super:")
    for td in tiendas:
        f = FECHAS[td.id] or "desconocida"
        marca = "" if FECHAS[td.id] == hoy_utc else "  <- atrasado"
        estado = "" if ok[td.id] else "  (sin datos)"
        print(f"   {td.id:10s} {f}{marca}{estado}")
    for td in tiendas:
        if not ok[td.id]:
            print(f"[AVISO] {td.nombre} no trajo datos: se conservan los valores anteriores.")

    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")

    try:
        EAN_REVISADOS = dict(con.execute(
            "SELECT ean, veredicto FROM ean_revisados"))
    except sqlite3.Error:
        EAN_REVISADOS = {}
    if EAN_REVISADOS:
        print(f"EAN revisados a mano: {len(EAN_REVISADOS)} "
              f"({sum(1 for v in EAN_REVISADOS.values() if v == 'igual')} iguales, "
              f"{sum(1 for v in EAN_REVISADOS.values() if v == 'distinto')} distintos)")

    con.execute(
        "UPDATE products SET quarantine_reason = 'Sin stock en ningún súper' "
        "WHERE quarantine_reason = 'Sin stock en ambos súper'")
    con.execute(
        "UPDATE products SET quarantine_reason = "
        "'Diferencia extrema entre supers' "
        "WHERE quarantine_reason LIKE 'Diferencia extrema (%)' "
        "AND quarantine_reason NOT LIKE '% vs %'")

    all_eans = set()
    for d in datos.values():
        all_eans |= set(d.keys())

    rows = []
    separadas_fravega = []
    for ean in all_eans:
        items = {td.id: (datos.get(td.id) or {}).get(ean) for td in tiendas}
        ofertas = {}
        for td in tiendas:
            of = normalizar_oferta(td, items.get(td.id))
            if of is not None:
                ofertas[td.id] = of

        name = None
        brand = None
        cats = None
        for td in tiendas:
            item = items.get(td.id) or {}
            if name is None:
                nm = " ".join(str(item.get("name") or "").split())
                if nm:
                    name = nm
            if brand is None:
                br = " ".join(str(item.get("brand") or "").split())
                if br:
                    brand = br
            if cats is None:
                cc = item.get("cats")
                if cc:
                    cats = cc
        name = name or "Sin nombre"
        brand = brand or ""
        cats = cats or []
        cats_json = json.dumps(cats, ensure_ascii=False)

        # Fravega publica a veces un GTIN cruzado (galletitas/colchón,
        # clarificador 1 kg sobre bidón 5 L, cable sobre rollo de clavos).
        # La decisión es por NOMBRE: si el título Fravega no es compatible con
        # ningún otro título del EAN, se separa como FRV-<ean>-<sku>. No se usa
        # el precio como criterio para no partir ofertas legítimas caras/baratas.
        fv_item = items.get("fravega") or {}
        fv = ofertas.get("fravega")
        nombres_otros = [str((items.get(sid) or {}).get("name") or "").strip()
                         for sid, o in ofertas.items() if sid != "fravega"]
        nombres_otros = [n for n in nombres_otros if n]
        nombre_fv = " ".join(str(fv_item.get("name") or "").split())
        incompatible = False
        if nombre_fv and nombres_otros:
            incompatible = not any(nombres_compatibles(nombre_fv, n) for n in nombres_otros)
        if (fv and fv.get("available") and fv.get("price") is not None
                and (ean in CONFLICTOS_FRAVEGA_CONFIRMADOS or incompatible)):
            ofertas.pop("fravega", None)
            sku_fv = str(fv.get("sku") or fv_item.get("sku") or ean)
            cats_fv = fv_item.get("cats") or []
            separadas_fravega.append({
                "ean": f"FRV-{ean}-{sku_fv}",
                "name": nombre_fv or f"Fravega {sku_fv}",
                "brand": " ".join(str(fv_item.get("brand") or "").split()),
                "cats_json": json.dumps(cats_fv, ensure_ascii=False),
                "quarantine": 0, "quarantine_reason": None,
                "ofertas": {"fravega": fv},
            })

        quarantine = 0
        quarantine_reason = None

        # "Sin stock" solo se concluye con las tiendas que respondieron hoy.
        estados = [ofertas[sid]["available"] if sid in ofertas else 0
                   for sid in [td.id for td in tiendas] if ok.get(sid)]
        if estados and not any(estados):
            quarantine = 1
            quarantine_reason = "Sin stock en ningún súper"

        vea_oferta = ofertas.get("vea") or {}
        if vea_oferta.get("available") and vea_oferta.get("price") is not None and vea_oferta["price"] < 100:
            quarantine = 1
            quarantine_reason = f"Precio VEA irrisorio (${vea_oferta['price']})"

        # Diferencia extrema entre todos los supers que respondieron.
        con_precio = [(sid, o["price"]) for sid, o in ofertas.items()
                      if sid in ok and ok[sid] and o["available"] and o["price"]]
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

        # DETECTOR DE EAN CRUZADO: se mantiene solo VEA vs COTO, que es el par
        # para el que fue calibrado. No se aplica nombre-distinto a Fravega.
        v = items.get("vea")
        c = items.get("coto")
        if v and c:
            import unicodedata

            def _palabras(nombre):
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
                s = unicodedata.normalize("NFKD", nombre.lower())
                s = "".join(ch for ch in s if not unicodedata.combining(ch))
                return set(re.findall(r"\d+(?:[.,]\d+)?", s.replace(",", ".")))

            words_vea = _palabras(v.get("name", ""))
            words_coto = _palabras(c.get("name", ""))
            letras = {w for w in (words_vea & words_coto) if not w.isdigit()}
            misma_medida = bool(_medidas(v.get("name", "")) & _medidas(c.get("name", "")))
            coinciden = len(letras) >= 2 or (len(letras) == 1 and misma_medida)
            if words_vea and words_coto and not coinciden:
                revisado = EAN_REVISADOS.get(ean)
                if revisado == "distinto":
                    quarantine = 1
                    quarantine_reason = "EAN cruzado (confirmado a mano)"
                elif revisado != "igual":
                    quarantine = 1
                    quarantine_reason = "Sin confirmar (nombres distintos entre supers)"

        rows.append({
            "ean": ean, "name": name, "brand": brand, "cats_json": cats_json,
            "quarantine": quarantine, "quarantine_reason": quarantine_reason,
            "ofertas": ofertas,
        })
    rows.extend(separadas_fravega)
    if separadas_fravega:
        print(f"[FRAVEGA] {len(separadas_fravega)} oferta(s) separada(s) por EAN cruzado contra otras tiendas")

    con.executemany("""
        INSERT INTO products (ean, name, brand, cats, updated_at, quarantine, quarantine_reason)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(ean) DO UPDATE SET
            name=excluded.name, brand=excluded.brand, cats=excluded.cats,
            updated_at=excluded.updated_at,
            quarantine=excluded.quarantine, quarantine_reason=excluded.quarantine_reason
    """, [(r["ean"], r["name"], r["brand"], r["cats_json"], ahora,
           r["quarantine"], r["quarantine_reason"]) for r in rows])

    # Precios por super: se insertan solo para los supers que SI trajeron datos.
    filas_precio = []
    for td in tiendas:
        if not ok.get(td.id):
            continue
        for r in rows:
            o = r["ofertas"].get(td.id)
            if o and (o["price"] is not None or o["link"] is not None):
                filas_precio.append((r["ean"], td.id, o["price"], o["unit_price"],
                                     o["link"], o["available"], o["discount"],
                                     ahora, o["sku"]))

    # Un super que respondio y no trajo un producto: sus filas previas quedan
    # disponibles=0. Solo se toca un super que respondio bien hoy.
    for td in tiendas:
        if not ok.get(td.id):
            continue
        traidos = {f[0] for f in filas_precio if f[1] == td.id}
        if not traidos:
            continue
        con.execute("CREATE TEMP TABLE IF NOT EXISTS traidos (ean TEXT PRIMARY KEY)")
        con.execute("DELETE FROM traidos")
        con.executemany("INSERT OR IGNORE INTO traidos VALUES (?)",
                        [(e,) for e in traidos])
        con.execute(
            "UPDATE store_prices SET available = 0, discount = NULL, updated_at = ? "
            "WHERE store_id = ? AND available = 1 "
            "AND ean NOT IN (SELECT ean FROM traidos) "
            "AND ean NOT IN (SELECT ean FROM manual_products)",
            (ahora, td.id),
        )
    con.execute("DROP TABLE IF EXISTS temp.traidos")

    if filas_precio:
        con.executemany("""
            INSERT INTO store_prices (ean, store_id, price, unit_price, link, available, discount, updated_at, sku)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(ean, store_id) DO UPDATE SET
                price=excluded.price, unit_price=excluded.unit_price,
                link=excluded.link, available=excluded.available,
                discount=excluded.discount, updated_at=excluded.updated_at,
                sku=COALESCE(excluded.sku, store_prices.sku)
        """, filas_precio)

    # Barrido final: una fila sin stock no conserva precio ni descuento.
    for td in tiendas:
        if ok.get(td.id):
            con.execute(
                "UPDATE store_prices SET price = NULL, unit_price = NULL, discount = NULL "
                "WHERE store_id = ? AND available = 0 AND price IS NOT NULL",
                (td.id,),
            )

    # PRODUCTOS QUE SALIERON DEL CATALOGO. Solo se considera desaparecido si
    # TODAS las tiendas que antes lo tenian respondieron hoy. Si una tienda
    # fallo, sus exclusivos no se marcan por error. Ademas, los productos que
    # hoy estan en cualquier tienda (incluida Fravega) estan vigentes.
    vigentes = {r["ean"] for r in rows}
    prev_by_ean = {}
    for ean, sid in con.execute(
        "SELECT DISTINCT ean, store_id FROM store_prices WHERE available = 1"
    ).fetchall():
        prev_by_ean.setdefault(ean, set()).add(sid)
    ok_sids = {td.id for td in tiendas if ok.get(td.id)}
    desaparecidos = [] if not ok.get("vea") else [
        ean for ean, sids in prev_by_ean.items()
        if ean not in vigentes and ean not in MANUALES and sids <= ok_sids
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
            sids = prev_by_ean.get(ean) or set()
            if sids:
                ph = ",".join("?" for _ in sids)
                con.execute(
                    f"UPDATE store_prices SET available = 0 "
                    f"WHERE ean = ? AND store_id IN ({ph})",
                    (ean, *sorted(sids)),
                )
            con.execute(
                "UPDATE products SET quarantine = 1, "
                "quarantine_reason = 'Flag: ya no existe en VEA' WHERE ean = ?",
                (ean,),
            )
            fantasma += 1

    # HISTORIAL: cada super con SU fecha real. Si un super fallo no se escribe.
    historial_rows = []
    for fila in filas_precio:
        ean, store_id, price, unit_price, _link, avail, _desc, _ts = fila[:8]
        if avail != 1:
            continue
        fecha_super = FECHAS.get(store_id) or hoy_utc
        historial_rows.append((ean, fecha_super, store_id, price, unit_price, avail))
    por_fecha_super = sorted({(r[1], r[2]) for r in historial_rows})
    for fecha, sid in por_fecha_super:
        con.execute("DELETE FROM price_history WHERE date = ? AND store_id = ?",
                    (fecha, sid))
    if historial_rows:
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
    con.close()

if __name__ == "__main__":
    main()
