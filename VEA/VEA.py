"""VEA.py - Catalogo de VEA via VTEX.

VEA usa VTEX igual que Jumbo, pero con canal de venta propio (`sc` en
config.json) y un regionId de Mendoza. El catalogo tiene ~375k SKUs, pero solo
~8k tienen stock: por eso se recorre por categoria y, dentro de las grandes,
por rango de precio.

DIFERENCIAS CON JUMBO (para no confundirlos):
  - VEA SI necesita `sc`. Jumbo devuelve 400 con el.
  - VEA pagina hasta _from=4950. Jumbo corta en _from~2050.
  - Ambos aceptan 50 por pagina como maximo; no hay pagina mas grande.

RENDIMIENTO (medido 1/12/2026, ver tests/rendimiento/):
El costo real de este scraper NO es descargar: es PREGUNTAR. Para saber
cuantos productos hay en cada rango de precio se pide 1 solo item y se lee el
header `resources`. Eran 220 peticiones EN SERIE con sleep(0.25) entre pasos:
264s de espera pura sobre 475s totales.

Ahora las sondas de un mismo nivel se piden todas juntas (32 en paralelo, una
conexion TLS por hilo que se reutiliza, sin sleep). El resto de la logica
-que categorias visitar, como partir por precio, que campos guardar- es la
misma de antes, porque funcionaba.
"""
import json
import re
import sys
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "utils"))
from http_rapido import Sesion, pedir_varios, totales  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


# --- CONFIGURACION REGIONAL ---
def _project_root(start: Path) -> Path:
    """Busca el directorio que contiene config.json (sirve desde la raiz o desde VEA/)."""
    for d in (start, *start.parents):
        if (d / "config.json").exists():
            return d
    return start


BASE_DIR = _project_root(Path(__file__).resolve().parent)
CFG_PATH = BASE_DIR / "config.json"
CFG = json.loads(CFG_PATH.read_text(encoding="utf-8")) if CFG_PATH.exists() else {}

REGION_ID = CFG.get("vea_regionId", "")
SALES_CHANNEL = CFG.get("vea_salesChannel", "1")
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

HOST = "www.vea.com.ar"
CS_PATH = "/api/catalog_system/pub/products/search"
IS_PATH = "/api/io/_v/api/intelligent-search/product_search/"
TREE_PATH = "/api/catalog_system/pub/category/tree/3"

H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if SEGMENT_COOKIE:
    H["Cookie"] = f"vtex_segment={SEGMENT_COOKIE}"

OUT = Path(__file__).resolve().parent / "vea_catalogo_v4.jsonl"
SAFE_A, SAFE_C = 2400, 4900
MAX_PAGES_A, MAX_DEPTH = 48, 4
MAX_WORKERS = 32     # medido: 32 hilos sin un solo 429/503 en VEA
PAGINA = 50          # maximo que acepta VTEX

PRICE_STEPS = [
    (0.01, 500), (500, 1000), (1000, 2000), (2000, 5000),
    (5000, 10000), (10000, 50000), (50000, 100000),
    (100000, 500000), (500000, 1000000), (1000000, 5000000),
    (5000000, 20000000), (20000000, 100000000),
]

# La API de VEA corta en _from=2550 sin importar el total real de la consulta
# (medido el 9/12 en C:3: total 4.918, y _from=2550 devuelve HTTP 400). No es un
# limite de paginas: es el mismo tope con cualquier _to.
TOPE_API = 2550

# Cada orden entrega la misma categoria desde una "ventana" distinta. Sirven
# cuatro; la union cubre 4.910 de 4.918 de C:3. Se ponen primero los que mas
# aportan (medido) para que, si alguno se cae, falte lo menos posible.
ORDENES = ["OrderByReleaseDateDESC", "OrderByBestDiscountDESC",
           "OrderByNameASC", "OrderByScoreDESC"]



def log(m):
    print(f"[{datetime.now():%H:%M:%S}] {m}", flush=True)


def _url_cs(fqs, desde=0, hasta=0):
    params = [f"_from={desde}", f"_to={hasta}"]
    if SALES_CHANNEL:
        params.append(f"sc={SALES_CHANNEL}")
    if REGION_ID:
        params.append("regionId=" + urllib.parse.quote(REGION_ID, safe=""))
    params += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    return CS_PATH + "?" + "&".join(params)


def _offer(item, off):
    """Normaliza la oferta del seller 1: precio, item_id y lista salen del mismo offer."""
    price = off.get("Price")
    if price is None or price <= 0:
        return None
    list_price = off.get("ListPrice")
    return {
        "available": off.get("IsAvailable") is True,
        "price": float(price),
        "item_id": item.get("itemId"),
        # ListPrice viene con 2 decimales corridos (243719 -> 2437.19)
        "list_price": round(float(list_price) / 100, 2) if list_price else None,
    }


def _refid(item):
    """SKU estable del vendedor (el "SKU" que muestra la ficha web).

    Hace falta porque la verduleria y los productos a granel NO tienen un EAN
    real: VEA les pone un numero de la banda 200-299 (uso interno GS1) que
    cambia entre corridas. El RefId es el mismo entre corridas y ademas es el
    que la web muestra como SKU, asi que sirve de clave estable.
    """
    for r in item.get("referenceId") or []:
        if r.get("Key") == "RefId" and r.get("Value"):
            return r["Value"]
    return None


def slim(p):
    ean = None
    refid = None
    best = None

    for item in p.get("items") or []:
        if ean is None and item.get("ean"):
            ean = item["ean"]
        if refid is None:
            refid = _refid(item)

        for s in item.get("sellers") or []:
            if str(s.get("sellerId")) != "1":
                continue
            cand = _offer(item, s.get("commertialOffer") or {})
            if cand is None:
                continue
            # Preferimos disponible; entre iguales, el mas barato.
            if best is None or (cand["available"], -cand["price"]) > (best["available"], -best["price"]):
                best = cand

    return {
        "id": p["productId"],
        "item_id": best["item_id"] if best else None,
        "name": p.get("productName"),
        "brand": p.get("brand"),
        "link": p.get("link"),
        "cats": p.get("categories", []),
        "price": best["price"] if best else None,
        "list_price": best["list_price"] if best else None,
        "ean": ean,
        "refid": refid,
        "available": best["available"] if best else False,
        "image_url": _imagen(p),
    }


def _imagen(p):
    for item in p.get("items") or []:
        for im in item.get("images") or []:
            if isinstance(im, dict) and isinstance(im.get("imageUrl"), str) and im["imageUrl"].startswith("http"):
                return im["imageUrl"]
    return None


def _paginas(fqs, total):
    """Descarga TODAS las paginas de una consulta en paralelo."""
    n_pag = min(MAX_PAGES_A, -(-total // PAGINA))
    if n_pag <= 0:
        return []
    rutas = [_url_cs(fqs, p * PAGINA, p * PAGINA + PAGINA - 1) for p in range(n_pag)]
    out = []
    for c in pedir_varios(HOST, H, rutas, hilos=MAX_WORKERS, timeout=45):
        if not c:
            continue
        try:
            out.append(json.loads(c))
        except (TypeError, ValueError):
            continue
    return out






def fase_a():
    """Recorre las 23 categorias de nivel 1. Devuelve {productId: producto}.

    Tres etapas, cada una con UNA tanda paralela:

      1. sondear el total de las 23 categorias
      2. partir por precio las que no entran en una sola consulta
      3. descargar TODAS las paginas de TODAS las hojas de una vez

    Antes la etapa 3 se hacia hoja por hoja: cada hoja pagaba su latencia de
    arranque antes de que la siguiente empezara, y eso eran ~180s de espera
    con los hilos casi ociosos.
    """
    log(f"A) catalog_system (Canal: {SALES_CHANNEL})")
    ses = Sesion(HOST, headers=H, timeout=45, verboso=False)
    try:
        arbol = ses.json(TREE_PATH) or []
    finally:
        ses.cerrar()
    top = [n for n in arbol if n.get("id")]
    log(f"   {len(top)} categorias de nivel 1")

    # Etapa 1: total de cada categoria, todas juntas.
    fqs_por_cat = [[f"C:/{n['id']}/"] for n in top]
    totales_cat = totales(HOST, H, [_url_cs(f, 0, 4) for f in fqs_por_cat], hilos=MAX_WORKERS)

    # Etapa 2: cada categoria se vuelve una o varias hojas.
    hojas = []   # (fqs, total, nombre_categoria)
    for node, t, cat_fq in zip(top, totales_cat, fqs_por_cat):
        log(f"   {node['name']}: {t} SKUs")
        if t <= 0:
            continue
        if t <= SAFE_A:
            hojas.append((cat_fq, t, node["name"]))
        else:
            # OJO: partir por precio (fq=P:) NO sirve para verduleria ni granel.
            # Medido el 9/12: C:3 tiene 4.918 productos y P:[0.01 TO 500] devuelve
            # 1, P:[1000 TO 2000] devuelve 35. El indice de precio de VEA no
            # refleja el precio real de los productos por kg, asi que las hojas
            # por precio dejan afuera casi toda la verduleria.
            #
            # Lo que SI funciona: bajar la categoria entera con varios ordenes.
            # Cada orden devuelve como maximo 2.550 productos (tope duro de la
            # API), pero desde una "ventana" distinta: la union de los ordenes
            # cubre el catalogo completo (medido: 4.910 de 4.918 en C:3).
            for orden in ORDENES:
                hojas.append((cat_fq + ["O=" + orden], t, node["name"]))

    # Etapa 3: todas las paginas de todas las hojas, en una sola tanda.
    # Se piden hasta TOPE_API (no hasta el total): pedir mas alla devuelve 400
    # y antes eso abortaba la corrida entera.
    tareas = []   # (ruta, indice_hoja)
    for hi, (fqs, t, _nombre) in enumerate(hojas):
        n_pag = min(MAX_PAGES_A, -(-min(t, TOPE_API) // PAGINA))
        for p in range(n_pag):
            tareas.append((_url_cs(fqs, p * PAGINA, p * PAGINA + PAGINA - 1), hi))
    log(f"   {len(hojas)} hojas, {len(tareas)} paginas a descargar")

    rutas = [r for r, _ in tareas]
    cuerpos = pedir_varios(HOST, H, rutas, hilos=MAX_WORKERS, timeout=45)

    # Una pagina que falla NO aborta la corrida: desde que se piden varios
    # ordenes de la misma categoria, un orden caido solo pierde su ventana y
    # los otros cubren. Abortar seria peor: 4 ordenes x 23 categorias es mucha
    # gente pegandole a la API y algun 503 suelto es normal.
    faltaron = sum(1 for c in cuerpos if not c)
    if faltaron:
        log(f"   [AVISO] {faltaron} de {len(rutas)} paginas fallaron; "
            f"los ordenes restantes cubren lo que falte")

    seen = {}
    with OUT.open("w", encoding="utf-8") as f:
        for ruta, (cuerpo, (_r, hi)) in zip(rutas, zip(cuerpos, tareas)):
            if not cuerpo:
                continue
            try:
                datos = json.loads(cuerpo)
            except (TypeError, ValueError):
                continue
            fqs = hojas[hi][0]
            cat_label = hojas[hi][2]
            for prod in datos:
                pid = prod["productId"]
                if pid in seen:
                    continue
                seen[pid] = slim(prod)
                f.write(json.dumps(seen[pid], ensure_ascii=False) + "\n")
        f.flush()

    log(f"A FIN: {len(seen)} con precio >0")
    return seen



# ---------- fase C: ISearch (que productos tienen stock) ----------
def _url_is(price_path, page=1, count=100):
    url = IS_PATH
    if price_path:
        url += f"price/{price_path}"
    q = {"query": "", "count": count, "page": page, "hideUnavailableItems": "true"}
    if SALES_CHANNEL:
        q["sc"] = SALES_CHANNEL
    if REGION_ID:
        q["regionId"] = REGION_ID
    return url + "?" + urllib.parse.urlencode(q)


def fase_c():
    """Devuelve el set de productIds con stock segun ISearch."""
    log("C) ISearch disponibles...")
    seen = set()

    # Sondas de los 12 tramos de precio, todas juntas.
    tramos = [f"{lo}:{hi}" for lo, hi in PRICE_STEPS]
    ts = totales(HOST, H, [_url_is(tp, 1, 1) for tp in tramos], hilos=MAX_WORKERS, cuerpo=True)

    # Los tramos que superan SAFE_C se parten en 10. Los totales de los hijos
    # se piden en una sola tanda paralela.
    consultas = []
    hijos = []
    for tramo, (lo, hi), t in zip(tramos, PRICE_STEPS, ts):
        if t <= 0:
            continue
        if t <= SAFE_C:
            consultas.append((tramo, t))
        else:
            paso = (hi - lo) / 10
            for k in range(10):
                hijos.append(f"{lo + k * paso}:{lo + (k + 1) * paso}")

    if hijos:
        sub_ts = totales(HOST, H, [_url_is(pp, 1, 1) for pp in hijos], hilos=MAX_WORKERS, cuerpo=True)
        consultas += [(pp, t) for pp, t in zip(hijos, sub_ts) if t > 0]

    rutas = []
    for pp, t in consultas:
        if not t or t <= 0:
            continue
        for page in range(1, min(50, -(-t // 100)) + 1):
            rutas.append(_url_is(pp, page, 100))

    log(f"   {len(rutas)} paginas de ISearch")
    for c in pedir_varios(HOST, H, rutas, hilos=MAX_WORKERS, timeout=45):
        if not c:
            continue
        try:
            d = json.loads(c)
        except (TypeError, ValueError):
            continue
        for p in d.get("products", []):
            pid = p.get("productId")
            if pid:
                seen.add(pid)

    log(f"C FIN: {len(seen)} ids disponibles")
    return seen


def merge(seen_a, avail_ids):
    tmp = OUT.with_suffix(".jsonl.tmp")
    n = av = 0
    with tmp.open("w", encoding="utf-8") as fo:
        for pid, prod in seen_a.items():
            if pid in avail_ids:
                prod["available"] = True
            if prod["available"]:
                av += 1
            fo.write(json.dumps(prod, ensure_ascii=False) + "\n")
            n += 1
    tmp.replace(OUT)
    log(f"FINAL: {n} productos, {av} disponibles")


if __name__ == "__main__":
    t0 = time.time()
    try:
        seen_a = fase_a()
        avail = fase_c()
        merge(seen_a, avail)
    except RuntimeError as e:
        log(f"[FALLO] {e}")
        log("        El catalogo anterior NO se toco; se puede reintentar.")
        sys.exit(1)
    log(f"Tiempo total: {time.time()-t0:.1f}s")
