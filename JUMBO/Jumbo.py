"""Jumbo.py - Catalogo de Jumbo via VTEX catalog_system.

Jumbo usa VTEX, igual que VEA, pero con tres diferencias que costaron
encontrar y que estan documentadas aca para no volver a perder el tiempo:

  1. NO acepta `sc=`. VEA lo necesita; Jumbo devuelve 400 con el.
  2. NO acepta paginar mas alla de `_from=2050` (medido 1/12/2026 por busqueda
     binaria: _from=2040 responde, _from=2050 devuelve 400). O sea ~2100
     productos por consulta; el comentario viejo decia 5000 y otro 1000, y los
     dos estaban mal.
  3. `fq=C:<id>` SOLO funciona con las 23 categorias de nivel 1. Las
     subcategorias del arbol (nivel 2 para abajo) devuelven 0.

Ademas, el truco central: **el 94% del catalogo no tiene stock** (303.051 de
323.014). Solo ~20.000 estan disponibles. Se filtra con `fq=P:[1 TO ...]`, que
en VTEX significa "tiene precio > 0" = "tiene oferta activa".

RENDIMIENTO (medido 1/12/2026, ver tests/rendimiento/):
El scraper tardaba 1269s y lo hacia TODO en serie: `recorrer` pedia pagina por
pagina esperando cada respuesta, aunque MAX_WORKERS decia 6 (la constante
existia pero no se usaba). Con 24-32 hilos y conexion TLS reutilizada Jumbo
responde sin un solo error a 12 pag/s contra 2.4 pag/s.

Ahora se calcula primero el plan completo (que consultas, cuantas paginas) y
despues se bajan todas en una sola tanda paralela.
"""
import base64
import json
import re
import sys
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "utils"))
from http_rapido import Sesion, pedir_varios  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "jumbo_catalogo_v1.jsonl"

HOST = "www.jumbo.com.ar"
S = "/api/catalog_system/pub/products/search"
TREE = "/api/catalog_system/pub/category/tree/3"

# --- SESION Y SUCURSAL ---
# Sin el regionId de Mendoza, Jumbo devuelve IsAvailable=True para TODO y
# precios de otra sucursal. Con el regionId, la respuesta trae el stock real de
# la sucursal 5222 (Godoy Cruz, Balcarce 897) y el precio de esa sucursal.
# La sesion vive en jumbo_session.json, igual que VEA/vea_session.json.
SESSION_FILE = Path(__file__).resolve().parent / "jumbo_session.json"
REGION_MENDOZA = "U1cjanVtYm9hcmdlbnRpbmFqNTIyMm1lbmRvemE="   # SW#jumboargentinaj5222mendoza


def _cabeceras():
    """Cookie de sesion + segmento de Mendoza para que el catalogo sea el real."""
    h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
    try:
        ses = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
        vtex = next((c["value"] for c in ses.get("cookies", [])
                     if c.get("name") == "vtex_session"), None)
    except Exception:
        vtex = None
    if not vtex:
        print("[AVISO] sin jumbo_session.json: el stock y los precios NO son de Mendoza")
        return h
    seg = base64.b64encode(json.dumps({
        "channel": "32", "regionId": REGION_MENDOZA,
        "currencyCode": "ARS", "countryCode": "ARG",
    }).encode()).decode()
    h["Cookie"] = f"vtex_session={vtex}; vtex_segment={seg}"
    return h


H = _cabeceras()

MAX_WORKERS = 24            # medido: 24 hilos a 12 pag/s sin errores (6 a 2.4)
PAGINA = 50                 # el endpoint no acepta mas de 50 por pedido
# VTEX de Jumbo solo deja paginar hasta 2550 productos por consulta: el ultimo
# _from que responde es 2500 y desde 2550 da 400 (medido 1/12/2026 por busqueda
# binaria en Almacen, Hogar y textil y Tiempo Libre). OJO: el header
# `resources` SIGUE diciendo el total real (ej. 4751) aunque el _from ya paso el
# tope, asi que no sirve para decidir cuantas paginas pedir. Es un tope fijo,
# no una proporcion del total.
TOPE_PRODUCTOS = 2550
DISPONIBLE = "P:[1 TO 99999999]"   # precio > 0 = tiene oferta activa


def log(m):
    print(f"[{datetime.now():%H:%M:%S}] {m}", flush=True)


def _url(fqs, desde=0, hasta=PAGINA - 1):
    qs = "&".join("fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs)
    return f"{S}?{qs}&sc=32&_from={desde}&_to={hasta}"


def _totales(lista_fqs, hilos=16):
    """Total de productos por consulta, todas en paralelo (header resources)."""
    from http_rapido import totales
    return totales(HOST, H, [_url(f, 0, 4) for f in lista_fqs], hilos=hilos, timeout=45)


def _precio(prod):
    """Precio y disponibilidad REAL de la sucursal de Mendoza.

    Con el regionId en el segmento, IsAvailable y AvailableQuantity reflejan
    el stock de Godoy Cruz. Sin el, vienen siempre True/100 y no sirven.
    """
    for item in prod.get("items") or []:
        for s in item.get("sellers") or []:
            co = s.get("commertialOffer") or {}
            p = co.get("Price")
            if p and p > 0:
                return (float(p), float(co.get("ListPrice") or 0),
                        bool(co.get("IsAvailable")))
    return None, None, False


def _ean(prod):
    for item in prod.get("items") or []:
        e = (item.get("ean") or "").strip()
        if e and e.isdigit() and 8 <= len(e) <= 14:
            return e
    return None


def slim(prod):
    precio, lista, disp = _precio(prod)
    if not precio:
        return None
    # Solo productos CON STOCK en la sucursal de Mendoza. Antes entraban los
    # sin stock y aparecian en la pagina como si se pudieran comprar.
    if not disp:
        return None
    ean = _ean(prod)
    if not ean:
        return None

    # ListPrice de Jumbo NO es el precio de lista: viene SIEMPRE 82,6446 veces
    # el precio (medido el 2/12 en 24 productos, desviacion 0,00004).
    # 82,6446 = 100 / 1,21: es el precio SIN IVA multiplicado por 100.
    # Al corregirlo (list / 100 * 1,21) da EXACTAMENTE el mismo numero que
    # `Price`, asi que no hay descuento que extraer: no es un "antes", es el
    # precio de venta con otra escala. Se descarta. Solo se usa `Price`.
    lista = None
    descuento = None

    nombre = " ".join(str(prod.get("productName") or "").split())
    marca = " ".join(str(prod.get("brand") or "").split())

    # El endpoint de promociones pide el itemId (SKU), no el productId ni el
    # EAN. Se guarda para poder cruzar despues en Jumbo_promotions.py.
    sku = None
    for item in prod.get("items") or []:
        if item.get("itemId"):
            sku = str(item["itemId"])
            break

    cats = prod.get("categories") or []
    return {
        "id": prod.get("productId"),
        "sku": sku,
        "name": nombre,
        "brand": marca,
        "cats": [list(cats)] if cats else [],
        "price": precio,
        "list_price": lista,
        "discount": descuento,
        "ean": ean,
        "available": disp,
        "unit_multiplier": 1,
        "link": prod.get("link"),
        "image_url": _imagen(prod),
    }


def _imagen(prod):
    for item in prod.get("items") or []:
        for im in item.get("images") or []:
            if isinstance(im, dict) and isinstance(im.get("imageUrl"), str) and im["imageUrl"].startswith("http"):
                return im["imageUrl"]
    return None


# Cortes de precio para partir categorias grandes. Medido el 9/12 en Frutas y
# Verduras: el tramo [1 TO 300] se lleva TODO el catalogo (2.550 = el tope), asi
# que el primer corte tiene que ser mucho mas fino. El precio que ve el filtro
# no es el de la ficha: un producto de $3.290 cae en [0 TO 50]. Por eso hay
# tramos chicos abajo y se van abriendo a medida que sube el precio.
CORTES = [0, 5, 10, 20, 30, 50, 75, 100, 150, 200, 300, 400, 500, 700,
          900, 1200, 1500, 1800, 2200, 2600, 3000, 3500, 4000, 5000, 6000,
          8000, 10000, 13000, 17000, 22000, 30000, 40000, 60000, 100000,
          99999999]


def _planificar(arbol):
    """Decide QUE consultas hacer y CUANTAS paginas tiene cada una.

    Devuelve [(fqs, total, etiqueta)]. No descarga productos, solo totales.

    OJO con `DISPONIBLE` (fq=P:[1 TO 99999999]): NO se puede combinar con otro
    `fq=P:`. Medido el 9/12 en Frutas y Verduras (C:3):

        C:3 + P:[1 TO 300]   + DISPONIBLE -> 513    (siempre 513)
        C:3 + P:[300 TO 500] + DISPONIBLE -> 513    (siempre 513)
        C:3 + P:[1 TO 300]                ->   0
        C:3 + P:[300 TO 500]              ->   1

    Cuando van los dos, VEA/Jumbo aplica solo el de disponibilidad y descarta el
    del rango: todos los tramos devuelven el MISMO conjunto. Asi el scraper
    "planificaba" 24 tramos y bajaba 24 veces los mismos 513 productos, con lo
    que la categoria quedaba en 103 de 249 reales.

    El arreglo: los rangos de precio van SOLOS y el stock se filtra despues,
    leyendo `IsAvailable` de cada producto (que es lo que ya hace `slim`).
    """
    consultas = []
    cats = [(c["id"], c["name"]) for c in arbol]
    # Total por categoria SIN el filtro de disponibilidad: es con lo que se
    # decide si entra en una sola consulta o hay que partirla.
    tot_cat = _totales([[f"C:{cid}"] for cid, _ in cats], hilos=MAX_WORKERS)

    for (cid, nombre), n in zip(cats, tot_cat):
        if n <= 0:
            continue
        if n <= TOPE_PRODUCTOS:
            consultas.append(([f"C:{cid}"], n, nombre))
            continue
        # Categoria grande: partir por tramos de precio, todos en paralelo.
        fqs_rango = [[f"C:{cid}", f"P:[{lo} TO {hi}]"] for lo, hi in zip(CORTES, CORTES[1:])]
        tot_rango = _totales(fqs_rango, hilos=MAX_WORKERS)
        log(f"  {nombre}: {n} -> partiendo por precio")
        pendientes = [(f, t, nombre) for f, t in zip(fqs_rango, tot_rango) if t > 0]

        # Los tramos que siguen siendo grandes se parten al medio, por niveles.
        for _prof in range(6):
            grandes = [(f, t, e) for f, t, e in pendientes if t > TOPE_PRODUCTOS]
            if not grandes:
                break
            hijos = []
            for f, _t, e in grandes:
                m = re.search(r"P:\[(\d+) TO (\d+)\]", f[-1])
                if not m:
                    continue
                lo, hi = int(m.group(1)), int(m.group(2))
                if hi - lo <= 1:
                    continue
                medio = lo + (hi - lo) // 2
                hijos.append((f[:-1] + [f"P:[{lo} TO {medio}]"], e))
                hijos.append((f[:-1] + [f"P:[{medio} TO {hi}]"], e))
            if not hijos:
                break
            ts = _totales([f for f, _ in hijos], hilos=MAX_WORKERS)
            # Reemplazar los padres por los hijos con resultado
            padres = {tuple(f) for f, _, _ in grandes}
            pendientes = [(f, t, e) for f, t, e in pendientes if tuple(f) not in padres]
            pendientes += [(f, t, e) for (f, e), t in zip(hijos, ts) if t > 0]

        for f, t, e in pendientes:
            if t > TOPE_PRODUCTOS:
                log(f"    [AVISO] {e}: {t} no se puede partir mas; se recorta")
            consultas.append((f, t, e))

    return consultas


def main():
    t0 = time.time()
    ses = Sesion(HOST, headers=H, timeout=45, verboso=False)
    try:
        arbol = ses.json(TREE) or []
        total_cat = ses.total(_url([], 0, 4))
        total_disp = ses.total(_url([DISPONIBLE], 0, 4))
    finally:
        ses.cerrar()
    log(f"Catalogo total: {total_cat} | con stock: {total_disp}")

    consultas = _planificar(arbol)
    hojas = [n for _f, n, _e in consultas if n <= TOPE_PRODUCTOS]
    log(f"{len(consultas)} consultas, {sum(hojas)} productos esperados")

    # Plan de paginas: todas juntas, sin importar de que categoria vengan.
    tareas = []
    for fqs, n, _e in consultas:
        for desde in range(0, min(n, TOPE_PRODUCTOS), PAGINA):
            tareas.append(_url(fqs, desde, desde + PAGINA - 1))
    log(f"{len(tareas)} paginas a descargar con {MAX_WORKERS} hilos")

    cuerpos = pedir_varios(HOST, H, tareas, hilos=MAX_WORKERS, timeout=60)

    # Se escribe a un temporal y solo se consolida si ninguna pagina fallo.
    # Guardar un catalogo a medias haria que load.py marcara como "sin stock"
    # miles de productos que solo no se llegaron a bajar.
    temporal = OUT.with_suffix(".jsonl.parcial")
    fallaron = 0
    vistos = set()
    total = 0
    with temporal.open("w", encoding="utf-8") as f:
        for k, (cuerpo, ruta) in enumerate(zip(cuerpos, tareas), 1):
            if not cuerpo:
                fallaron += 1
                continue
            try:
                datos = json.loads(cuerpo)
            except (TypeError, ValueError):
                fallaron += 1
                continue
            for prod in datos:
                p = slim(prod)
                if not p or p["ean"] in vistos:
                    continue
                vistos.add(p["ean"])
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
                total += 1
            if k % 100 == 0:
                log(f"  {k}/{len(tareas)} paginas | {total} productos | {time.time() - t0:.0f}s")

    if fallaron:
        log(f"[FALLO] {fallaron} de {len(tareas)} paginas no se pudieron descargar.")
        log(f"        Se descarta lo parcial ({total} productos) para no guardar un")
        log(f"        catalogo incompleto. {OUT.name} queda como estaba.")
        temporal.unlink(missing_ok=True)
        return 1

    temporal.replace(OUT)
    log(f"FINAL: {total} productos en {OUT.name} en {time.time()-t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

