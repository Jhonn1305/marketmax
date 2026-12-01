"""Jumbo.py - Catalogo de Jumbo via VTEX catalog_system.

Jumbo usa VTEX, igual que VEA, pero con tres diferencias que costaron
encontrar y que estan documentadas aca para no volver a perder el tiempo:

  1. NO acepta `sc=`. VEA lo necesita; Jumbo devuelve 400 con el.
  2. NO acepta paginar mas alla de `_from=5000`. Con 323.000 productos en el
     catalogo, no se puede recorrer de a 50 en 50 hasta el final.
  3. `fq=C:<id>` SOLO funciona con las 23 categorias de nivel 1. Las
     subcategorias del arbol (nivel 2 para abajo) devuelven 0. Por eso el
     recorrido es por esas 23, y las dos que superan el limite se parten por
     rango de precio.

Ademas, el truco central: **el 94% del catalogo no tiene stock** (303.051 de
323.014). Solo 19.963 productos estan disponibles, y esos entran comodos en
las categorias de nivel 1. Se filtra con `fq=P:[1 TO ...]`, que en VTEX
significa "tiene precio > 0" = "tiene oferta activa".

Resultado esperado: ~19.900 productos, ~3 minutos.
"""
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import sys
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "jumbo_catalogo_v1.jsonl"

S = "https://www.jumbo.com.ar/api/catalog_system/pub/products/search"
TREE = "https://www.jumbo.com.ar/api/catalog_system/pub/category/tree/3"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}

MAX_WORKERS = 6
PAGINA = 50                 # el endpoint no acepta mas de 50 por pedido
# VTEX de Jumbo corta la paginacion en ~1000 resultados POR CONSULTA: con
# _from=945 todavia responde, con 1000 devuelve 400. NO es el tope de 5000
# que usa VEA. Cada segmento (categoria + rango de precio) tiene que tener
# menos de 1000 productos; si tiene mas, se parte al medio recursivamente.
TOPE_FROM = 950
DISPONIBLE = "P:[1 TO 99999999]"   # precio > 0 = tiene oferta activa

lock = threading.Lock()


def log(m):
    with lock:
        print(f"[{datetime.now():%H:%M:%S}] {m}", flush=True)


def _traer(fqs, desde=0, hasta=PAGINA - 1, reintentos=3):
    qs = "&".join("fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs)
    url = f"{S}?{qs}&_from={desde}&_to={hasta}"
    for intento in range(reintentos):
        try:
            req = urllib.request.Request(url, headers=H)
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep([3, 8, 20][intento]); continue
            if e.code == 400:
                return None      # rango invalido
            time.sleep(3)
        except Exception:
            time.sleep(3)
    return None


def total(fqs):
    """Cuantos productos hay con esos filtros (lo dice el header resources)."""
    qs = "&".join("fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs)
    url = f"{S}?{qs}&_from=0&_to=4"
    for intento in range(3):
        try:
            req = urllib.request.Request(url, headers=H)
            with urllib.request.urlopen(req, timeout=40) as r:
                return int(r.headers.get("resources", "/0/0").split("/")[-1])
        except Exception:
            time.sleep(2)
    return 0


def _precio(prod):
    """Precio del primer seller disponible. VTEX trae Price y ListPrice."""
    for item in prod.get("items") or []:
        for s in item.get("sellers") or []:
            co = s.get("commertialOffer") or {}
            p = co.get("Price")
            if p and p > 0:
                return float(p), float(co.get("ListPrice") or 0), bool(co.get("IsAvailable"))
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
    ean = _ean(prod)
    if not ean:
        return None

    # ListPrice de Jumbo NO es el precio de lista: viene como un valor interno
    # de referencia (4150 -> 342975, o sea x82). No sirve para calcular el
    # descuento, asi que se descarta. Solo se usa `Price`, que es el precio
    # real de venta.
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
    }


def recorrer(fqs, etiqueta, vistos, f):
    """Recorre una busqueda hasta el tope que permite VTEX."""
    n = total(fqs)
    if not n:
        return 0
    if n > TOPE_FROM:
        log(f"    [AVISO] {etiqueta}: {n} supera el tope de {TOPE_FROM}")
    agregados = 0
    tope = min(n, TOPE_FROM + PAGINA)
    for desde in range(0, tope, PAGINA):
        datos = _traer(fqs, desde, desde + PAGINA - 1)
        if not datos:
            break
        with lock:
            for prod in datos:
                p = slim(prod)
                if not p or p["ean"] in vistos:
                    continue
                vistos.add(p["ean"])
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
                agregados += 1
            f.flush()
        if len(datos) < PAGINA:
            break
    return agregados


def partir_por_precio(cid, nombre, vistos, f):
    """Divide una categoria grande en rangos de precio.

    OJO: VTEX solo aplica UN `fq=P:`. Si se manda `P:[1 TO X]` y ademas
    `P:[a TO b]`, el segundo se IGNORA y el total no baja. Por eso aca NO se
    usa la constante DISPONIBLE: cada rango arranca en 1 y esa condicion
    ("precio > 0" = "tiene oferta activa") va implicita en el rango.
    """
    cortes = [1, 300, 500, 700, 900, 1200, 1500, 1800, 2200, 2600, 3000,
              3500, 4000, 5000, 6000, 8000, 10000, 13000, 17000, 22000,
              30000, 40000, 60000, 100000, 99999999]
    total_cat = 0

    def tramo(lo, hi, profundidad=0):
        fqs = [f"C:{cid}", f"P:[{lo} TO {hi}]"]
        n = total(fqs)
        if not n:
            return 0
        if n <= TOPE_FROM:
            return recorrer(fqs, f"{nombre} ${lo}-{hi}", vistos, f)
        if profundidad >= 5 or hi - lo <= 1:
            log(f"    [AVISO] {nombre} ${lo}-{hi}: {n} no se puede partir mas")
            return recorrer(fqs, f"{nombre} ${lo}-{hi}", vistos, f)
        medio = lo + (hi - lo) // 2
        return tramo(lo, medio, profundidad + 1) + tramo(medio, hi, profundidad + 1)

    for lo, hi in zip(cortes, cortes[1:]):
        total_cat += tramo(lo, hi)
    return total_cat




def main():
    t0 = time.time()
    with urllib.request.urlopen(urllib.request.Request(TREE, headers=H), timeout=40) as r:
        arbol = json.loads(r.read())

    log(f"Catalogo total: {total([])} | con stock: {total([DISPONIBLE])}")
    vistos = set()
    total_agregado = 0

    with OUT.open("w", encoding="utf-8") as f:
        for cat in arbol:
            cid, nombre = cat["id"], cat["name"]
            fqs = [f"C:{cid}", DISPONIBLE]
            n = total(fqs)
            if not n:
                continue
            if n <= TOPE_FROM:
                add = recorrer(fqs, nombre, vistos, f)
            else:
                log(f"  {nombre}: {n} -> partiendo por precio")
                add = partir_por_precio(cid, nombre, vistos, f)
            total_agregado += add
            log(f"  {nombre[:30]:30} {n:>6} con stock | +{add} (acum {total_agregado})")

    log(f"FINAL: {total_agregado} productos en {OUT.name} en {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
