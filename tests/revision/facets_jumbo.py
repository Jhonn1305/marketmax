# -*- coding: utf-8 -*-
r"""El facet de categorias de ISearch: ahi suele venir el conteo real de la web."""
import json
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402

FACETS = "https://www.jumbo.com.ar/api/io/_v/api/intelligent-search/facets/"


def facets(extra=""):
    url = FACETS + "?query=&sc=32&count=1" + extra
    req = urllib.request.Request(url, headers=Jumbo.H)
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=45).read())
        return d
    except Exception as e:
        print(f"   ERR {e}")
        return None


print("=== facets globales: arbol de categorias con cantidades ===")
d = facets()
if d:
    print(f"   claves: {sorted(d.keys())}")
    ct = d.get("categoriesTrees") or d.get("categories") or []
    print(f"   arboles: {len(ct)}")

    def recorrer(n, prof=0):
        nombre = n.get("name") or n.get("value")
        cant = n.get("quantity") or n.get("count")
        if nombre and ("Frutas" in str(nombre) or "Verduras" in str(nombre)
                       or prof < 2):
            print(f"   {'  ' * prof}{nombre} -> {cant}")
        for h in (n.get("children") or [])[:30]:
            recorrer(h, prof + 1)

    for t in ct:
        recorrer(t)

print()
print("=== facets con la categoria seleccionada ===")
for valor in ["3", "Frutas y Verduras"]:
    d = facets("&selectedFacets=" + urllib.parse.quote(
        json.dumps([{"key": "category-1", "value": valor}])))
    if not d:
        continue
    print(f"   selectedFacets value={valor!r}")
    ct = d.get("categoriesTrees") or []
    for t in ct:
        def rec(n, prof=0):
            nombre = n.get("name")
            cant = n.get("quantity")
            if nombre and prof <= 2:
                print(f"      {'  ' * prof}{nombre} -> {cant}")
            for h in (n.get("children") or [])[:20]:
                rec(h, prof + 1)
        rec(t)
