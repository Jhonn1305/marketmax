"""COTO.py — Catálogo COTO Digital via Oracle Endeca Assembler.

Rendimiento (medido 1/12/2026, ver tests/rendimiento/):
  - El host viejo `www.cotodigital3.com.ar` responde 301 y el real es
    `www.coto.com.ar`. Cada pedido contra el viejo paga redirect + TLS nuevo.
  - `Nrpp` acepta hasta 1000 por página (el código usaba 100: 10x de más
    pedidos). Con 2000+ devuelve igual 1000, así que 1000 es el techo.
  - El catálogo son 39 páginas de 1000 = 38.7k registros. Antes eran 387.
  - 8 hilos en paralelo dan ~18 MB/s contra ~0.8 MB/s en serie.
  Resultado: de ~118s a ~5s.
"""
import json, re, sys, time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "utils"))
from http_rapido import Sesion  # noqa: E402
from checkpoint import Checkpoint  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# --- CONFIGURACIÓN REGIONAL ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG_PATH = BASE_DIR / "config.json"
CFG = json.loads(CFG_PATH.read_text(encoding="utf-8")) if CFG_PATH.exists() else {}

COTO_STORE_ID = CFG.get("coto_storeId", "200")

# El host canonico. cotodigital3 solo redirige (301) y cuesta un viaje extra.
HOST = "www.coto.com.ar"
BASE = "/sitios/cdigi/browse"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json",
     "Accept-Encoding": "identity"}
NRPP = 1000              # maximo real que devuelve Endeca (pedir mas no cambia nada)
MAX_PAGINAS = 60         # tope de seguridad; el catalogo real son 39
# 16 hilos: medido el 1/12/2026 a la tarde, cuando COTO empezo a responder
# irregular (una misma pagina tarda 1s o 45s, al azar). Con 16 hilos el catalogo
# completo tarda ~59s; con 8, unos 75s; con 4, 103s. Con 24 vuelve a empeorar
# (80s) porque hay mas paginas lentas en simultaneo.
# OJO: esto NO fue siempre asi. A la manana el mismo barrido tardaba 8s. Si
# algun dia vuelve a andar rapido, probar de nuevo antes de cambiar el numero.
MAX_WORKERS = 16
OUT = Path(__file__).resolve().parent / "coto_catalogo_v1.jsonl"


def log(m):
    print(f"[{datetime.now():%H:%M:%S}] {m}", flush=True)


def normalize_nav(arg):
    m = re.search(r"N-[a-z0-9]+", arg)
    return m.group(0) if m else arg

def fetch_json(ruta):
    """Descarga y parsea una ruta. Abre su propia conexion (una por hilo)."""
    ses = Sesion(HOST, headers=H, timeout=90, verboso=False)
    try:
        return ses.json(ruta)
    finally:
        ses.cerrar()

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
    """Ruta (sin host) para una pagina de COTO."""
    if term is not None:
        return f"{BASE}?Ntt={quote(term)}&format=json&Nrpp={NRPP}&No={offset}"
    # Sin nav_id se pide el catalogo completo. Antes se usaba la "raiz"
    # N-m17c6b, pero COTO la reasigno a "Comidas Congeladas": devolvia 86
    # productos y el resto del catalogo desaparecia (23/11/2026).
    if nav_id:
        return f"{BASE}/catalogo-almacen/_/{nav_id}?format=json&Nrpp={NRPP}&No={offset}"
    return f"{BASE}/catalogo-almacen?format=json&Nrpp={NRPP}&No={offset}"


def _traer_paginas(rutas, hilos=MAX_WORKERS):
    """Descarga varias rutas en paralelo, una conexion TLS por hilo.

    Antes cada pedido abria su conexion y se esperaba una tanda entera de 5
    para lanzar la siguiente: media docena de handshakes TLS por segundo como
    techo. Ahora los hilos toman rutas de una cola comun, asi que un pedido
    lento no frena a los demas.
    """
    from http_rapido import pedir_varios
    return pedir_varios(HOST, H, rutas, hilos=hilos, timeout=90)


def _bloques(nav_id, term=None):
    """Devuelve las rutas de todas las paginas del catalogo (o de una categoria).

    Antes esto pedia la pagina 1, despues la 2, etc. para saber donde termina:
    40 pedidos en serie solo para descubrir el final. Como el catalogo son ~39
    paginas de 1000 y una pagina de mas solo cuesta un pedido barato, se piden
    todas de una y se corta al ver la primera vacia al escribir.
    """
    return [_url(nav_id=nav_id, term=term, offset=i * NRPP) for i in range(MAX_PAGINAS)]


def main(nav_args):
    """Recorre el catalogo (o las categorias indicadas) y escribe el JSONL.

    Estrategia: primero se piden las paginas EN PARALELO, despues se parsean y
    escriben en orden.

    Si algo falla a la mitad, NO se toca el JSONL bueno: lo descargado queda en
    un `.parcial` y el estado en `.estado.json`. La proxima corrida pide solo
    las paginas que faltan (ver utils/checkpoint.py).
    """
    t0 = time.time()
    nav_ids = [normalize_nav(a) for a in nav_args] if nav_args else [None]
    seen_eans = set()
    total = 0

    ck = Checkpoint(OUT, "COTO")
    # El parcial se rearma entero en cada corrida: contiene lo que hubiera de
    # la anterior (si se reanuda) y se le agrega lo nuevo.
    if not ck.reanudando and ck.tmp_jsonl.exists():
        ck.tmp_jsonl.unlink()

    for nav_id in nav_ids:
        etiqueta = nav_id or "catalogo completo"
        log(f"=== {etiqueta} ===")

        rutas = _bloques(nav_id)
        pendientes = set(ck.planificar(rutas))
        if not pendientes:
            log("  nada pendiente: ya estaba todo")
            continue

        # Si se reanuda, hay que recuperar lo ya escrito en el parcial.
        if ck.reanudando and ck.tmp_jsonl.exists():
            with ck.tmp_jsonl.open(encoding="utf-8") as f:
                for linea in f:
                    try:
                        o = json.loads(linea)
                    except ValueError:
                        continue
                    seen_eans.add(o.get("ean"))
                    total += 1
            log(f"  reanudando con {total} productos ya guardados")

        a_pedir = [r for r in rutas if r in pendientes]
        log(f"  {len(a_pedir)} paginas a pedir (de {len(rutas)})")
        cuerpos = _traer_paginas(a_pedir)
        log(f"  descargadas en {time.time() - t0:.1f}s")

        for k, (ruta, cuerpo) in enumerate(zip(a_pedir, cuerpos), 1):
            if not cuerpo:
                ck.error(ruta, "pagina vacia o sin respuesta")
                log(f"  [AVISO] pagina {k} no vino; se reintenta la proxima corrida")
                continue
            try:
                data = json.loads(cuerpo)
            except (TypeError, ValueError):
                ck.error(ruta, "JSON invalido")
                log(f"  [AVISO] pagina {k} vino rota; se reintenta la proxima corrida")
                continue
            registros = extract_records(data)
            if not registros:
                # Pagina vacia = se acabo el catalogo. No es un error.
                ck.completar(ruta)
                continue
            filas = []
            for attrs in registros:
                p = slim(attrs)
                if not p["ean"] or not p["id"] or p["ean"] in seen_eans:
                    continue
                seen_eans.add(p["ean"])
                filas.append(p)
                total += 1
            ck.escribir_lineas(filas)
            ck.completar(ruta)

    # Solo se consolida si TODAS las paginas del plan llegaron.
    faltan = [r for r in ck.estado.get("pendientes", [])]
    if faltan:
        return ck.terminar_incompleto(
            f"quedaron {len(faltan)} paginas sin descargar de {len(ck.estado.get('completadas', [])) + len(faltan)}")

    log(f"FINAL: {total} productos en {OUT} ({time.time() - t0:.1f}s)")
    ck.terminar_ok()
    return 0 if not faltan else 1



if __name__ == "__main__":
    args = sys.argv[1:]
    sys.exit(main(args if args else []))
