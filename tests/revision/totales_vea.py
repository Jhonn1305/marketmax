# -*- coding: utf-8 -*-
r"""Totales reales de Frutas y Verduras en VEA, vía ISearch y vía paginación."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
IS = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/"


def pedir(url):
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Accept": "application/json",
    })
    return json.loads(urllib.request.urlopen(req, timeout=30).read())


def buscar(etiqueta, fqs):
    """Pagina de a 1 hasta no encontrar más."""
    ids = set()
    desde = 0
    while desde < 1200:
        q = [f"_from={desde}", f"_to={desde + 49}", f"sc={CANAL}"]
        q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
        url = CS + "?" + "&".join(q)
        try:
            docs = pedir(url)
        except Exception as e:
            print(f"{etiqueta}: ERROR {e}")
            return
        if not docs:
            break
        for d in docs:
            ids.add(d.get("productId"))
        if len(docs) < 50:
            break
        desde += 50
    print(f"{etiqueta:34} -> {len(ids)} productos únicos")


print("=== catalog_system paginando ===")
for nombre, cid in [("Frutas y Verduras", 3), ("Frutas", 48), ("Verduras", 49),
                    ("Hortalizas Pesadas", 223), ("Hortalizas Livianas", 222),
                    ("Verduras Frescas de Hoja", 225), ("Frutas Sueltas", 221),
                    ("Verduras Empaquetadas", 224)]:
    buscar(f"{nombre} (C:{cid})", [f"C:{cid}"])

print()
print("=== ISearch (misma vía que usa el scraper en fase C) ===")
for nombre, cid in [("Frutas y Verduras", 3), ("Verduras", 49)]:
    url = (IS + "?query=&count=1&page=1&sc=" + CANAL +
           "&selectedFacets=" + urllib.parse.quote(
               json.dumps([{"key": "category-1", "value": str(cid)}])))
    for ocu in ["true", "false"]:
        u = url + "&hideUnavailableItems=" + ocu
        try:
            d = pedir(u)
            print(f"{nombre:20} hideUnavailable={ocu:5} total={d.get('recordsFiltered')} "
                  f"vinieron={len(d.get('products', []))}")
        except Exception as e:
            print(f"{nombre:20} hideUnavailable={ocu:5} ERROR {e}")
