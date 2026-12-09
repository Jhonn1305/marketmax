# -*- coding: utf-8 -*-
r"""¿Que api usa la pagina real de Jumbo? Buscar el numero 252 en el sitio."""
import json
import re
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402

URL = "https://www.jumbo.com.ar/frutas-y-verduras"

print("=== cargar la pagina de la categoria ===")
req = urllib.request.Request(URL, headers=Jumbo.H)
try:
    html = urllib.request.urlopen(req, timeout=45).read().decode("utf-8", "replace")
except Exception as e:
    print(f"   ERR {e}")
    raise SystemExit

print(f"   {len(html):,} bytes")
for patron in [r'"recordsFiltered"\s*:\s*(\d+)', r'"totalCount"\s*:\s*(\d+)',
               r'"count"\s*:\s*(\d+)', r"products',?\s*(\d+)"]:
    m = re.findall(patron, html)
    if m:
        print(f"   {patron} -> {m[:6]}")

print()
print("=== probar los endpoints que suele usar el frontend ===")
CANDIDATOS = [
    ("ISearch product_search", "/api/io/_v/api/intelligent-search/product_search/?query=&count=20&page=1&sc=32&hideUnavailableItems=true&selectedFacets="
     + urllib.parse.quote(json.dumps([{"key": "category-1", "value": "3"}]))),
    ("ISearch facet", "/api/io/_v/api/intelligent-search/facets/?query=&sc=32&selectedFacets="
     + urllib.parse.quote(json.dumps([{"key": "category-1", "value": "3"}]))),
    ("catalog_system C:3", "/api/catalog_system/pub/products/search?fq=C:3&sc=32&_from=0&_to=19"),
]
for nombre, ruta in CANDIDATOS:
    req = urllib.request.Request("https://www.jumbo.com.ar" + ruta, headers=Jumbo.H)
    try:
        r = urllib.request.urlopen(req, timeout=45)
        cuerpo = r.read()
        res = r.headers.get("resources")
        print(f"   {nombre:26} -> {len(cuerpo):,} bytes | resources={res}")
        try:
            d = json.loads(cuerpo)
            if isinstance(d, dict):
                for k in ("recordsFiltered", "totalProducts"):
                    if k in d:
                        print(f"      {k} = {d[k]}")
                # facet de categorias
                for f in (d.get("facets") or [])[:3]:
                    if f.get("key", "").startswith("category"):
                        print(f"      facet {f.get('key')}: {f.get('quantity')}")
        except ValueError:
            pass
    except Exception as e:
        print(f"   {nombre:26} -> ERR {e}")
