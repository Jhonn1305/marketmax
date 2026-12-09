# -*- coding: utf-8 -*-
r"""Alcance del bug: ¿cuantos productos de Frutas y Verduras se pierden?"""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
IS = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/"


def cab(fqs):
    q = ["_from=0", "_to=0", "sc=" + CANAL]
    q += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    r = urllib.request.urlopen(req, timeout=30)
    r.read()
    return {k.lower(): v for k, v in r.headers.items() if "total" in k.lower()}


print("=== headers de total ===")
print(" C:3  ", cab(["C:3"]))
print(" C:1  ", cab(["C:1"]))
print(" C:7  ", cab(["C:7"]))

print()
print("=== ISearch: cuantos en cada hoja de Frutas y Verduras ===")
for nombre, cid in [("Frutas y Verduras", 3), ("Frutas", 48), ("Verduras", 49),
                    ("Hortalizas Pesadas", 223), ("Hortalizas Livianas", 222),
                    ("Frutas Sueltas", 221), ("Verd. Empaquetadas", 224),
                    ("Verd. Hoja", 225)]:
    for nivel in ["category-1", "category-2", "category-3"]:
        url = (IS + "?query=&count=1&page=1&sc=" + CANAL +
               "&hideUnavailableItems=false&selectedFacets=" +
               urllib.parse.quote(json.dumps([{"key": nivel, "value": str(cid)}])))
        req = urllib.request.Request(url, headers={
            "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
        try:
            d = json.loads(urllib.request.urlopen(req, timeout=30).read())
            n = d.get("recordsFiltered")
            if n:
                print(f" {nombre:22} {nivel:12} -> {n}")
                break
        except Exception:
            continue
    else:
        print(f" {nombre:22} -> no encontrada en ningun nivel")
