"""COTO.py — catálogo COTO Digital mediante la API pública Constructor.io.

La tienda nueva de Coto ya no usa Endeca (`/sitios/cdigi/browse`): ese endpoint
responde 503. El catálogo se arma recorriendo las categorías de alimentos y
artículos del hogar que publica el frontend en Constructor, con la misma
salida JSONL que espera `db/load.py`.
"""
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "utils"))
from http_rapido import Sesion, pedir_varios  # noqa: E402
from checkpoint import Checkpoint  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent.parent
CFG_PATH = BASE_DIR / "config.json"
CFG = json.loads(CFG_PATH.read_text(encoding="utf-8")) if CFG_PATH.exists() else {}
COTO_STORE_ID = str(CFG.get("coto_storeId", "200")).zfill(3)

HOST = "ac.cnstrc.com"
BASE = "https://ac.cnstrc.com"
# Clave pública que el frontend de coto.com.ar manda en claro. No es una
# credencial de cuenta; se puede cambiar por variable de entorno si rota.
CONSTRUCTOR_KEY = os.environ.get("COTO_CONSTRUCTOR_KEY", "key_r6xzz4IAoTWcipni")
H = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Origin": "https://www.coto.com.ar",
    "Referer": "https://www.coto.com.ar/",
}
PAGE_SIZE = 100
MAX_RESULTS = 10_000          # Constructor corta una consulta en 10.000 resultados.
MIN_PAGES = 1
MAX_WORKERS = 12

OUT = Path(__file__).resolve().parent / "coto_catalogo_v1.jsonl"
DTO_DIRECTO = re.compile(r"^\s*(\d+(?:[.,]\d+)?)\s*%\s*(?:Dto|dto|DTO)?\s*$")


def log(m):
    print(f"[{datetime.now():%H:%M:%S}] {m}", flush=True)


def _get_json(ruta):
    req = urllib.request.Request(BASE + ruta, headers=H)
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.loads(r.read().decode("utf-8"))


def _grupo(group_id):
    ruta = ("/browse/groups?key=" + urllib.parse.quote(CONSTRUCTOR_KEY, safe="") +
            "&filters%5Bgroup_id%5D=" + urllib.parse.quote(group_id, safe=""))
    datos = _get_json(ruta)
    return datos["response"]["groups"][0]


def _hojas(grupo, depth=0):
    """Devuelve grupos cuya consulta entra en el tope de 10.000 de Constructor."""
    if int(grupo.get("count") or 0) <= MAX_RESULTS or depth >= 4:
        return [grupo]
    completo = _grupo(grupo["group_id"])
    hijos = completo.get("children") or []
    if not hijos:
        return [grupo]
    salida = []
    for h in hijos:
        salida.extend(_hojas(h, depth + 1))
    return salida


def categorias():
    """Todas las categorías de Coto, ya divididas en consultas paginables."""
    raiz = _grupo("categoria")
    salida = []
    for top in raiz.get("children") or []:
        if int(top.get("count") or 0) > MAX_RESULTS:
            salida.extend(_hojas(top))
        else:
            salida.append(top)
    return salida


def extract_records(data):
    """Los productos vienen en response.results (una lista de hits)."""
    if not isinstance(data, dict):
        return []
    resp = data.get("response")
    if not isinstance(resp, dict):
        return []
    return [x for x in (resp.get("results") or []) if isinstance(x, dict)]


def _money(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return round(float(v), 2)
    s = str(v).strip().replace("$", "").replace(" ", "")
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        partes = s.split(".")
        if len(partes) > 2:
            s = "".join(partes[:-1]) + "." + partes[-1]
    try:
        return round(float(s), 2)
    except (TypeError, ValueError):
        return None


def _descuento(data):
    """Devuelve (texto, precio final de un % directo), como el scraper viejo."""
    texto = None
    final = None
    for it in data.get("discounts") or []:
        if not isinstance(it, dict):
            continue
        t = str(it.get("discountText") or "").strip()
        d = _money(it.get("discountPrice"))
        if not t:
            if d is not None and final is None:
                final = d
            continue
        if texto is None:
            texto = t
        if DTO_DIRECTO.match(t) and d is not None and (final is None or d < final):
            final = d
    return texto, final


def _cats(data):
    grupos = data.get("groups") or []
    if not grupos:
        return []
    mejor = max((g for g in grupos if isinstance(g, dict)),
                key=lambda g: len(g.get("path_list") or []), default=None)
    if not mejor:
        return []
    ruta = [x.get("display_name") for x in (mejor.get("path_list") or [])
            if isinstance(x, dict) and x.get("display_name") and
            x.get("display_name") not in ("Categorias", "Categorías")]
    return [ruta] if ruta else []


def _record_id(data):
    m = re.search(r"/R-([^/?#]+)", str(data.get("url") or ""))
    if m:
        return m.group(1)
    plu = str(data.get("sku_plu") or "").strip()
    if plu:
        p = plu.zfill(8)
        return f"{p}-{p}-{COTO_STORE_ID}"
    return str(data.get("id") or "")


def _qty(name):
    m = re.search(r"(\d+)\s*(?:unidades?|un|u|pack|pcs?|piezas?)\b", name or "", re.I)
    return int(m.group(1)) if m else 1


def slim(hit):
    """Pasa un resultado de Constructor al formato interno de Coto."""
    if not isinstance(hit, dict):
        return None
    data = hit.get("data")
    if not isinstance(data, dict):
        return None
    name = " ".join(str(hit.get("value") or data.get("sku_display_name") or
                          data.get("sku_description") or "").split())
    if not name:
        return None
    ean = str(data.get("product_main_ean") or "").strip()
    if not ean.isdigit() or not (6 <= len(ean) <= 14):
        return None
    precios = data.get("price") if isinstance(data.get("price"), list) else []
    elegido = next((p for p in precios if isinstance(p, dict) and
                    str(p.get("store") or "").zfill(3) == COTO_STORE_ID), None)
    lista = _money(elegido.get("listPrice")) if elegido else None
    if lista is None:
        lista = _money(data.get("product_list_price"))
    texto, final = _descuento(data)
    directo = bool(texto and DTO_DIRECTO.match(texto))
    precio = final if (directo and final is not None) else lista
    disponibilidad = data.get("store_availability")
    if isinstance(disponibilidad, list):
        disponible = COTO_STORE_ID in {str(x).zfill(3) for x in disponibilidad}
    else:
        disponible = bool(precio and precio > 0)
    return {
        "id": str(data.get("id") or data.get("sku_id") or _record_id(data)),
        "record_id": _record_id(data),
        "name": name,
        "brand": str(data.get("product_brand") or "").strip(),
        "cats": _cats(data),
        "ean": ean,
        "price": precio,
        "list_price": lista,
        "discount": texto,
        "available": disponible,
        "unit_multiplier": _qty(name),
        "image_url": _imagen(data),
    }


def _imagen(data):
    # Constructor entrega la foto real en campos escalares. Antes solo se
    # miraban images/media/multimedia y se perdian todas las fotos de COTO.
    for key in ("product_large_image_url", "image_url", "product_medium_image_url",
                "product_small_image_url", "image", "imageUrl", "product_image_url"):
        v = data.get(key)
        if isinstance(v, str) and v.startswith("http"):
            return v
    for key in ("images", "media", "multimedia"):
        lista = data.get(key) or []
        if not isinstance(lista, list):
            lista = [lista]
        for x in lista:
            if isinstance(x, str) and x.startswith("http"):
                return x
            if isinstance(x, dict):
                for k in ("imageUrl", "url", "src", "path"):
                    v = x.get(k)
                    if isinstance(v, str) and v.startswith("http"):
                        return v
    return None


def _traer_paginas(rutas, hilos=MAX_WORKERS):
    return pedir_varios(HOST, H, rutas, hilos=hilos, timeout=60)


def main(nav_args=None):
    t0 = time.time()
    hojas = categorias()
    if not hojas:
        log("[FALLO] Constructor no devolvió categorías de Coto")
        return 1
    log(f"  {len(hojas)} categorías; tope {MAX_RESULTS} resultados por consulta")
    rutas = []
    for g in hojas:
        cantidad = int(g.get("count") or 0)
        paginas = max(MIN_PAGES, math.ceil(cantidad / PAGE_SIZE))
        gid = g["group_id"]
        for pagina in range(1, paginas + 1):
            rutas.append(
                f"/browse/group_id/{gid}?key={urllib.parse.quote(CONSTRUCTOR_KEY, safe='')}"
                f"&num_results_per_page={PAGE_SIZE}&page={pagina}")

    # El estado viejo de Endeca puede tener tareas /sitios/cdigi que ya no
    # existen. No hay que arrastrarlas como errores a la corrida nueva.
    estado_path = OUT.with_suffix(OUT.suffix + ".estado.json")
    try:
        prev = json.loads(estado_path.read_text(encoding="utf-8"))
        viejas = list(prev.get("pendientes") or []) + list(prev.get("completadas") or [])
        if any("/sitios/cdigi" in str(t) for t in viejas):
            estado_path.unlink()
            parcial = OUT.with_suffix(OUT.suffix + ".parcial")
            if parcial.exists():
                parcial.unlink()
    except (OSError, ValueError, AttributeError):
        pass

    ck = Checkpoint(OUT, "COTO")
    pendientes = set(ck.planificar(rutas))
    if not pendientes:
        log("  nada pendiente: ya estaba todo")
    a_pedir = [r for r in rutas if r in pendientes]
    log(f"  {len(a_pedir)} páginas a pedir (de {len(rutas)})")
    seen_eans = set()
    total = 0
    for i in range(0, len(a_pedir), 100):
        bloque = a_pedir[i:i + 100]
        cuerpos = _traer_paginas(bloque)
        for ruta, cuerpo in zip(bloque, cuerpos):
            if not cuerpo:
                ck.error(ruta, "pagina vacia o sin respuesta")
                continue
            try:
                data = json.loads(cuerpo)
            except (TypeError, ValueError):
                ck.error(ruta, "JSON invalido")
                continue
            filas = []
            for hit in extract_records(data):
                p = slim(hit)
                if not p or not p["ean"] or not p["id"] or p["ean"] in seen_eans:
                    continue
                seen_eans.add(p["ean"])
                filas.append(p)
                total += 1
            ck.escribir_lineas(filas)
            ck.completar(ruta)
        log(f"  {min(i + len(bloque), len(a_pedir))}/{len(a_pedir)} páginas; {total} productos")

    faltan = list(ck.estado.get("pendientes", []))
    if faltan:
        return ck.terminar_incompleto(
            f"quedaron {len(faltan)} páginas sin descargar de "
            f"{len(ck.estado.get('completadas', [])) + len(faltan)}")
    log(f"FINAL: {total} productos en {OUT} ({time.time() - t0:.1f}s)")
    ck.terminar_ok()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or None))
