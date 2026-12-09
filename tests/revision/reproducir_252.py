# -*- coding: utf-8 -*-
r"""Reproducir los 252 de la web de Jumbo: C:3, solo disponibles, 20 por pagina.

La web muestra 13 paginas (12x20 + 12). Eso es lo que hay CON STOCK en la
categoria, contando las 5 subcategorias: Especias, Frutas, Huevos, Legumbres,
Verduras.
"""
import json
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402

IS = "https://www.jumbo.com.ar/api/io/_v/api/intelligent-search/product_search/"
II = "https://www.jumbo.com.ar/api/io/_v/api/intelligent-search/"

print("=== A) ISearch con facet de categoria bien formado ===")
# El nombre del arbol son categorias por nivel; se usa la ruta completa.
for ruta, nivel in [("Frutas y Verduras", 1)]:
    for hide in ["true", "false"]:
        url = (IS + f"?query=&count=20&page=1&sc=32&hideUnavailableItems={hide}"
               "&selectedFacets=" + urllib.parse.quote(
                   json.dumps([{"key": f"category-{nivel}", "value": ruta}])))
        req = urllib.request.Request(url, headers=Jumbo.H)
        try:
            d = json.loads(urllib.request.urlopen(req, timeout=30).read())
            print(f"   ruta={ruta!r} hide={hide:5} -> "
                  f"recordsFiltered={d.get('recordsFiltered')} "
                  f"vinieron={len(d.get('products', []))}")
        except Exception as e:
            print(f"   ruta={ruta!r} hide={hide:5} -> ERR {e}")

print()
print("=== B) catalog_system: descargar TODO C:3 (tope 2550) y filtrar disponibles ===")
from http_rapido import pedir_varios  # noqa: E402

vistos = {}
for desde in range(0, 2600, 50):
    c = pedir_varios(Jumbo.HOST, Jumbo.H,
                     [Jumbo._url(["C:3"], desde, desde + 49)], hilos=1, timeout=45)
    cuerpo = c[0] if c else None
    if not cuerpo:
        break
    docs = json.loads(cuerpo)
    if not docs:
        break
    for d in docs:
        vistos[str(d["productId"])] = d
    if len(docs) < 50:
        break

print(f"   C:3 descargado: {len(vistos)}")


def disponible(d):
    """IsAvailable del seller 1, igual que usa el scraper."""
    for it in d.get("items", []):
        for s in it.get("sellers", []):
            if str(s.get("sellerId")) == "1":
                if (s.get("commertialOffer") or {}).get("IsAvailable") is True:
                    return True
    return False


disp = {k: v for k, v in vistos.items() if disponible(v)}
print(f"   con stock (IsAvailable): {len(disp)}")

print()
print("=== C) conteo por subcategoria (solo con stock) ===")
from collections import Counter  # noqa: E402

SUB = ["Especias y Hierbas Aromáticas", "Frutas", "Huevos",
       "Legumbres, Granos y Semillas", "Verduras"]
conteo = Counter()
for d in disp.values():
    sub = set()
    for c in d.get("categories") or []:
        partes = [p for p in str(c).split("/") if p]
        if len(partes) >= 2 and partes[0] == "Frutas y Verduras":
            sub.add(partes[1])
    for s in sub:
        conteo[s] += 1
total = 0
for s, k in conteo.most_common():
    marca = "" if s in SUB else "  <-- NO listada por el usuario"
    print(f"   {k:5}  {s}{marca}")
    if s in SUB:
        total += k
print(f"   -----")
print(f"   {total} en las 5 subcategorias listadas")
print(f"   {len(disp)} en toda la categoria C:3")
