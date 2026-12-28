"""Fravega en sombra: scraping GraphQL aislado, sin tocar la DB publica.

No usa sesion/cookies. Genera un candidato `datos` para `gate_sombra.py` en
`sombra/fravega/datos.json.gz`. Los productos sin GTIN quedan con EAN sintetico
`SIN-EAN-<code>` para que el gate los mida y NO los de por buenos.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
ENDPOINT = "https://www.fravega.com/api/v2"
PLANTILLA = BASE / "FRAVEGA" / "getitems-presentation.json"
DEFAULT_OUT = BASE / "sombra" / "fravega" / "datos.json.gz"
DEFAULT_JSONL = BASE / "FRAVEGA" / "fravega_catalogo_v1.jsonl"
SIZE = 100
MAX_WINDOW = 1000
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

QUERY = """query GetItemsFravega($filters: Filters, $presentationFilters: PresentationFilters, $pagination: Pagination, $sorting: SortOption) {
  items(filters: $filters, presentationFilters: $presentationFilters, pagination: $pagination, sorting: $sorting) {
    total
    results {
      code
      images
      categorization { name slug }
      item {
        id title slug active
        gtin { ... on EAN { number } }
        brand { name slug }
      }
      seller { commercialName }
      pricing { salePrice listPrice discount }
      stock { availability labels }
    }
  }
}"""

PRESENTATION = json.loads(PLANTILLA.read_text(encoding="utf-8"))["presentationFilters"]

# Franjas observadas el 27/12. Se parten a la mitad si superan MAX_WINDOW.
BANDS = [
    (0, 10000), (10000, 20000), (20000, 50000), (50000, 100000),
    (100000, 200000), (200000, 500000), (500000, 1000000),
    (1000000, 2000000), (2000000, 5000000), (5000000, 10000000),
    (10000000, 50000000), (50000000, 100000000),
    (100000000, 1000000000000),
]


def _post(filters: dict, page: int, size: int = SIZE) -> dict:
    body = {
        "query": QUERY,
        "variables": {
            "filters": filters,
            "presentationFilters": PRESENTATION,
            "pagination": {"size": size, "from": page},
            "sorting": "TOTAL_SALES_IN_LAST_30_DAYS",
        },
    }
    data = json.dumps(body).encode("utf-8")
    headers = {
        "Content-Type": "application/json", "User-Agent": UA,
        "Origin": "https://www.fravega.com", "Referer": "https://www.fravega.com/l/",
    }
    endpoint = os.environ.get("FRAVEGA_PROXY_URL", "").strip() or ENDPOINT
    for intento in range(4):
        try:
            req = urllib.request.Request(endpoint, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(r.read().decode("utf-8", "replace"))
            if d.get("errors"):
                raise RuntimeError(str(d["errors"])[:400])
            return d
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and intento < 3:
                time.sleep((2 ** intento) + random.random())
                continue
            raise
        except (urllib.error.URLError, TimeoutError, RuntimeError, ValueError):
            if intento < 3:
                time.sleep((2 ** intento) + random.random())
                continue
            raise
    raise RuntimeError("sin respuesta GraphQL")


def _pagina(lo: float, hi: float, page: int) -> tuple[int, list[dict]]:
    d = _post({"price": {"min": lo, "max": hi}}, page)
    items = (d.get("data") or {}).get("items") or {}
    return int(items.get("total") or 0), list(items.get("results") or [])


def _procesar_banda(lo: float, hi: float, codes: dict, truncados: list) -> None:
    total, results = _pagina(lo, hi, 0)
    if total <= 0:
        return
    if total > MAX_WINDOW and hi > lo:
        mid = (lo + hi) / 2.0
        if lo < mid < hi:
            _procesar_banda(lo, mid, codes, truncados)
            _procesar_banda(mid, hi, codes, truncados)
            return
    if total > MAX_WINDOW:
        truncados.append({"min": lo, "max": hi, "total": total})
    for r in results:
        if r.get("code"):
            codes[str(r["code"])] = r
    for page in range(1, 10):
        _, rs = _pagina(lo, hi, page)
        if not rs:
            break
        for r in rs:
            if r.get("code"):
                codes[str(r["code"])] = r


def _candidato(codes: dict) -> dict:
    fecha = datetime.now().astimezone().date().isoformat()
    generado = datetime.now(timezone.utc).isoformat(timespec="seconds")
    elegidos: dict[str, dict] = {}
    stats = {"ofertas_raw": len(codes), "sin_ean": 0, "ean_validos": 0,
             "ean_duplicados": 0, "sin_precio": 0}
    for code, r in codes.items():
        item = r.get("item") or {}
        pricing = r.get("pricing") or {}
        stock = r.get("stock") or {}
        ean = str(((item.get("gtin") or {}).get("number")) or "").strip()
        ean_ok = bool(re.fullmatch(r"\d{8,14}", ean))
        if ean_ok:
            stats["ean_validos"] += 1
            clave = ean
        else:
            stats["sin_ean"] += 1
            clave = "SIN-EAN-" + str(code)
        price = pricing.get("salePrice")
        if not isinstance(price, (int, float)) or price <= 0:
            stats["sin_precio"] += 1
        disponible = bool(stock.get("availability")) and isinstance(price, (int, float)) and price > 0
        if clave in elegidos:
            stats["ean_duplicados"] += 1
            prev = elegidos[clave]["oferta"]
            if disponible and (not prev.get("available") or price < (prev.get("price") or 1e100)):
                elegidos[clave] = {"registro": r, "oferta": {"price": price, "available": disponible}}
            continue
        elegidos[clave] = {"registro": r, "oferta": {"price": price, "available": disponible}}

    productos = []
    precios = {}
    for clave, e in elegidos.items():
        r = e["registro"]
        item = r.get("item") or {}
        pricing = r.get("pricing") or {}
        stock = r.get("stock") or {}
        slug = str(item.get("slug") or "")
        code = str(r.get("code") or "")
        titulo = str(item.get("title") or "").strip()
        marca = str((item.get("brand") or {}).get("name") or "").strip()
        imagenes = r.get("images") or item.get("images") or []
        imagen = ("https://images.fravega.com/f300/" + str(imagenes[0])) if imagenes else None
        link = f"https://www.fravega.com/p/{slug}-{code}/" if slug else ""
        cadenas = []
        for chain in r.get("categorization") or []:
            if isinstance(chain, list):
                nombres = [str(c.get("name")) for c in chain
                           if isinstance(c, dict) and c.get("name")]
                if nombres:
                    cadenas.append("/" + "/".join(nombres) + "/")
        price = pricing.get("salePrice")
        disponible = bool(stock.get("availability")) and isinstance(price, (int, float)) and price > 0
        productos.append({
            "ean": clave, "name": titulo or ("Fravega " + code), "brand": marca,
            "cats": json.dumps(cadenas, ensure_ascii=False), "image_url": imagen,
            "updated_at": fecha, "quarantine": 0,
        })
        precios[clave] = {"fravega": {
            "price": price, "list_price": pricing.get("listPrice"),
            "discount": pricing.get("discount"), "available": disponible,
            "link": link, "sku": code, "image_url": imagen,
            "name": titulo, "brand": marca,
            "seller": (r.get("seller") or {}).get("commercialName"),
            "stock_labels": (stock.get("labels") or []),
        }}
    stats["productos"] = len(productos)
    return {
        "schema": 1, "source": "fravega-graphql-shadow", "fecha_datos": fecha,
        "generado": generado,
        "supers": [{"id": "fravega", "nombre": "Fravega", "color": "#b71c1c", "orden": 60}],
        "actualizacion": {"fravega": {"fecha": fecha, "puntos": len(productos), "al_dia": True}},
        "productos": productos, "precios": precios, "_fravega_meta": stats,
    }


def escribir_jsonl(cand: dict, ruta: Path) -> int:
    """Exporta solo EAN validos al JSONL que consume `db/load.py`."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with ruta.open("w", encoding="utf-8") as fh:
        for p in cand.get("productos") or []:
            ean = str(p.get("ean") or "")
            if (not ean.isdigit() or len(ean) not in (8, 12, 13, 14)
                    or 978 <= int(ean[:3]) <= 979):
                continue
            of = ((cand.get("precios") or {}).get(ean) or {}).get("fravega") or {}
            cats = p.get("cats") or "[]"
            try:
                cats = json.loads(cats) if isinstance(cats, str) else cats
            except Exception:
                cats = []
            row = {
                "ean": ean,
                "name": p.get("name"),
                "brand": p.get("brand"),
                "cats": cats,
                "price": of.get("price"),
                "available": bool(of.get("available")),
                "link": of.get("link"),
                "discount": of.get("discount"),
                "unit_multiplier": 1,
                "sku": of.get("sku"),
                "scraped_at": cand.get("fecha_datos"),
                "image_url": p.get("image_url"),
            }
            fh.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
            n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(DEFAULT_OUT))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--rango", help="precio minimo,maximo (para prueba)")
    ap.add_argument("--jsonl", help="salida normalizada (default FRAVEGA/fravega_catalogo_v1.jsonl)")
    a = ap.parse_args()
    bands = BANDS
    if a.rango:
        lo, hi = [float(x) for x in a.rango.split(",")]
        bands = [(lo, hi)]
    codes: dict = {}
    truncados: list = []
    lock = threading.Lock()
    t0 = time.time()

    def job(band):
        local: dict = {}
        tr: list = []
        _procesar_banda(band[0], band[1], local, tr)
        with lock:
            codes.update(local)
            truncados.extend(tr)
        print(f"[fravega] {band[0]:g}-{band[1]:g}: {len(local)} codigos", flush=True)

    with ThreadPoolExecutor(max_workers=max(1, a.workers)) as ex:
        futs = [ex.submit(job, b) for b in bands]
        for f in as_completed(futs):
            f.result()
    cand = _candidato(codes)
    cand["_fravega_meta"]["segundos"] = round(time.time() - t0, 1)
    cand["_fravega_meta"]["rangos_truncados"] = truncados
    salida = Path(a.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    crudo = json.dumps(cand, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if salida.suffix == ".gz":
        salida.write_bytes(gzip.compress(crudo, compresslevel=6, mtime=0))
    else:
        salida.write_bytes(crudo)
    ruta_jsonl = Path(a.jsonl) if a.jsonl else (None if a.rango else DEFAULT_JSONL)
    if ruta_jsonl:
        cand["_fravega_meta"]["jsonl"] = str(ruta_jsonl)
        cand["_fravega_meta"]["jsonl_productos"] = escribir_jsonl(cand, ruta_jsonl)
    print(json.dumps({"ok": True, "salida": str(salida),
                      "bytes": salida.stat().st_size, **cand["_fravega_meta"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
