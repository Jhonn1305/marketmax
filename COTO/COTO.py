"""COTO.py — Catálogo COTO Digital via Oracle Endeca Assembler con Concurrencia."""
from os import name
import json, re, sys, time
import threading
import concurrent.futures
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# --- CONFIGURACIÓN REGIONAL ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG_PATH = BASE_DIR / "config.json"
CFG = json.loads(CFG_PATH.read_text(encoding="utf-8")) if CFG_PATH.exists() else {}

COTO_STORE_ID = CFG.get("coto_storeId", "200")

BASE = "https://www.cotodigital3.com.ar/sitios/cdigi/browse"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
NRPP = 100 # <-- CAMBIO A: Pedimos 100 productos por página (antes 20)
MAX_OFFSET = 100000
MAX_WORKERS = 5 # Cuántas páginas descargamos al mismo tiempo
OUT = Path(__file__).resolve().parent / "coto_catalogo_v1.jsonl"

# Candado para que los hilos no escriban al mismo tiempo en el archivo
file_lock = threading.Lock()

def log(m):
    # Usamos el lock también para que los logs no se mezclen en la consola
    with file_lock:
        print(f"[{datetime.now():%H:%M:%S}] {m}", flush=True)

def normalize_nav(arg):
    m = re.search(r"N-[a-z0-9]+", arg)
    return m.group(0) if m else arg

def fetch_json(url):
    for a in range(3):
        try:
            with urlopen(Request(url, headers=H), timeout=25) as r:
                return json.loads(r.read())
        except HTTPError as e:
            if e.code in (500, 502, 503, 504, 429): # Agregamos 429 por si nos limita
                time.sleep([5, 15, 30][a]); continue
            return None
        except Exception:
            time.sleep(3)
    return None

def extract_records(data):
    out = []
    def walk(obj):
        if isinstance(obj, dict):
            if "product.eanPrincipal" in obj:
                out.append(obj)
            for v in obj.values(): walk(v)
        elif isinstance(obj, list):
            for v in obj: walk(v)
    walk(data)
    return out

def extract_child_navs(data):
    navs = set()
    def walk(obj):
        if isinstance(obj, dict):
            ns = obj.get("navigationState")
            if isinstance(ns, str):
                m = re.search(r"N-[a-z0-9]+", ns)
                if m: navs.add(m.group(0))
            for v in obj.values(): walk(v)
        elif isinstance(obj, list):
            for v in obj: walk(v)
    walk(data)
    return sorted(navs)

def _first(v):
    return v[0] if isinstance(v, list) and v else v

def _float(v):
    x = _first(v)
    try: return float(x) if x is not None else None
    except (TypeError, ValueError): return None

def _available(attrs):
    key = f"product.sDisp_{COTO_STORE_ID}"
    v = attrs.get(key)
    if isinstance(v, list):
        return "1004" in v
    return False

def _cats(attrs):
    anc = attrs.get("allAncestors.displayName")
    if isinstance(anc, list) and anc:
        path = [x for x in anc if x != "CotoDigital"]
        return [path] if path else []
    return []

# --- DESCUENTOS ---
# COTO publica las ofertas en dos campos del registro de Endeca:
#   product.dtoDescuentos : lista con el texto de la oferta ("25%Dto", "3x2",
#                           "70% 2da", "1 Pago 20%") y el precio final ya
#                           calculado en precioDesc / precioDescuento.
#   sku.dtoPrice          : {"precioLista": 10846.99, "precio": 2711.75}
#
# OJO CON LAS UNIDADES: no vienen iguales.
#   sku.activePrice y sku.dtoPrice.precioLista -> con 4 decimales de mas
#                                                 (4669.000000 = $4669)
#   precioDesc / precioDescuento               -> pesos normales
#
# Si el descuento es un porcentaje directo, ese % se aplica al precio de UNA
# unidad. Los demas formatos son CONDICIONALES: dependen de cuantas unidades
# se lleven, y ahi precioDesc trae el valor por unidad con la promo, que NO es
# lo que se paga por la compra minima. Esos quedan como texto (`discount`) y el
# carrito calcula el descuento real segun la cantidad elegida.
DTO_DIRECTO = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*%\s*(?:Dto|dto|DTO)?\s*$")

def _pesos(v):
    """Normaliza un precio de COTO a pesos argentinos."""
    x = _float(v)
    if x is None: return None
    # Los precios de lista llegan escalados: 4669 en el sitio es 46690000 aca.
    # Un producto de supermercado no cuesta mas de $50.000.000.
    if abs(x) > 50_000_000: return round(x / 100, 2)
    return round(x, 2)

def _desc(attrs):
    """Devuelve (texto_oferta, precio_final_o_None)."""
    raw = _first(attrs.get("product.dtoDescuentos"))
    if not raw: return None, None
    try:
        items = json.loads(raw) if isinstance(raw, str) else raw
    except (TypeError, ValueError):
        return None, None
    if not items: return None, None

    texto = None
    final = None
    for it in items:
        if not isinstance(it, dict): continue
        t = (it.get("textoDescuento") or "").strip()
        d = _pesos(it.get("precioDesc"))
        if not t:
            # Oferta sin etiqueta (baja de precio): solo sirve el importe.
            if d and final is None: final = d
            continue
        if texto is None: texto = t
        # Con varios descuentos gana el mas barato de los directos.
        if DTO_DIRECTO.match(t) and d and (final is None or d < final):
            final = d
    return texto, final

def slim(attrs):
    rid = _first(attrs.get("record.id"))
    name = _first(attrs.get("product.displayName"))
    
    qty = 1
    if name:
        match = re.search(r'(\d+)\s*(?:unidades?|un|u|pack|pcs?|piezas?)\b', name, re.IGNORECASE)
        if match: qty = int(match.group(1))

    lista = _pesos(attrs.get("sku.activePrice"))
    texto, final = _desc(attrs)
    # El descuento solo cambia el precio si es un % directo. Para 3x2 y demas
    # el precio que se muestra y se compara sigue siendo el de una unidad.
    directo = bool(texto and DTO_DIRECTO.match(texto))
    price = final if (directo and final) else lista

    return {
        "id": _first(attrs.get("product.repositoryId")),
        "record_id": rid,
        "name":  name,
        "brand": _first(attrs.get("product.brand")),
        "cats":  _cats(attrs),
        "ean":   _first(attrs.get("product.eanPrincipal")),
        "price": price,
        "list_price": lista,
        "discount": texto,
        "available": _available(attrs),
        "unit_multiplier": qty
    }
def _url(nav_id=None, term=None, offset=0):
    if term is not None:
        return f"{BASE}?Ntt={quote(term)}&format=json&Nrpp={NRPP}&No={offset}"
    # Sin nav_id se pide el catalogo completo. Antes se usaba la "raiz"
    # N-m17c6b, pero COTO la reasigno a "Comidas Congeladas": devolvia 86
    # productos y el resto del catalogo desaparecia (23/11/2026).
    if nav_id:
        return f"{BASE}/catalogo-almacen/_/{nav_id}?format=json&Nrpp={NRPP}&No={offset}"
    return f"{BASE}/catalogo-almacen?format=json&Nrpp={NRPP}&No={offset}"

# --- TRABAJADOR PARALELO PARA PAGINACIÓN ---

def fetch_page_task(nav_id, offset, seen_eans, f):
    """Descarga una página y la guarda. Devuelve (added, has_more)"""
    data = fetch_json(_url(nav_id=nav_id, offset=offset))
    if data is None:
        return 0, False
        
    records = extract_records(data)
    if not records:
        return 0, False
        
    added = 0
    with file_lock:
        for attrs in records:
            p = slim(attrs)
            if not p["ean"] or not p["id"] or p["ean"] in seen_eans:
                continue
            seen_eans.add(p["ean"])
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
            added += 1
        f.flush()
        
    return added, len(records) == NRPP

def paginate_concurrent(nav_id, seen_eans, f):
    """Descarga múltiples páginas a la vez para una misma categoría."""
    added = 0
    offset = 0
    keep_going = True
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        while keep_going:
            futures = []
            # Lanzamos 5 páginas al mismo tiempo
            for i in range(MAX_WORKERS):
                curr_offset = offset + (i * NRPP)
                if curr_offset < MAX_OFFSET:
                    futures.append(executor.submit(fetch_page_task, nav_id, curr_offset, seen_eans, f))
            
            if not futures:
                break
                
            # Esperamos a que terminen las 5
            results = [fut.result() for fut in futures]
            
            # Si alguna página trajo menos de 100, significa que llegamos al final de esta categoría
            any_has_more = False
            for page_added, has_more in results:
                added += page_added
                if has_more:
                    any_has_more = True
                    
            log(f"  {nav_id or 'catalogo'} - Bloque No={offset}: +{added} (avanzando...)")
            
            if not any_has_more:
                keep_going = False
            else:
                offset += MAX_WORKERS * NRPP
                time.sleep(0.1) # Pausa súper corta entre bloques
                
    return added

# --- BFS CONCURRENTE ---

def walk(seeds, max_navs=5000):
    seen_eans = set()
    visited = set()
    queue = [normalize_nav(s) for s in seeds]
    total = 0

    with OUT.open("w", encoding="utf-8") as f:
        i = 0
        while queue and i < max_navs:
            # Sacamos hasta 3 categorías de la cola para procesarlas casi en paralelo
            batch = []
            while queue and len(batch) < 3:
                nav_id = queue.pop(0)
                if nav_id not in visited:
                    visited.add(nav_id)
                    batch.append(nav_id)
            
            if not batch: break
            i += len(batch)
            
            log(f"Procesando lote: {batch} (cola {len(queue)}, visitados {len(visited)})")
            
            # Para cada categoría del lote, llamamos a la paginación concurrente
            # (Esto internamente usa 5 hilos para bajar las páginas de esa categoría)
            for nav_id in batch:
                # Descargamos la página 0 para descubrir los hijos
                data = fetch_json(_url(nav_id=nav_id, offset=0))
                if data:
                    for c in extract_child_navs(data):
                        if c not in visited and c not in queue:
                            queue.append(c)
                
                # Paginamos los productos de esta categoría
                added_here = paginate_concurrent(nav_id, seen_eans, f)
                total += added_here
                log(f"  {nav_id}: +{added_here} (acum {total})")
                
            time.sleep(0.1)

    log(f"FINAL walk: {total} productos, {len(visited)} nav_ids visitados")
    return total

def main(nav_args):
    # Sin argumentos se pide el catalogo entero (pagina desde la raiz real).
    # Con argumentos, se recorren esas categorias puntuales.
    nav_ids = [normalize_nav(a) for a in nav_args] if nav_args else [None]
    seen_eans, total = set(), 0
    with OUT.open("w", encoding="utf-8") as f:
        for nav_id in nav_ids:
            log(f"=== {nav_id or 'catalogo completo'} ===")
            total += paginate_concurrent(nav_id, seen_eans, f)
    log(f"FINAL: {total} productos en {OUT}")

if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        main([])
    elif args[0] == "--walk":
        walk(args[1:] if len(args) > 1 else ["N-m17c6b"])
    else:
        main(args)