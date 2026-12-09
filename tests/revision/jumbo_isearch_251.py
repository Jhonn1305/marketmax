# -*- coding: utf-8 -*-
r"""¿La web de Jumbo muestra 251? Probar la API que usa el frontend (ISearch)."""
import json
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402

IS = "https://www.jumbo.com.ar/api/io/_v/api/intelligent-search/product_search/"

print("=== ISearch: lo que ve el frontend de Jumbo ===")
for nombre, valor, nivel in [
    ("Frutas y Verduras", 3, "category-1"),
    ("Verduras", 49, "category-2"),
    ("Frutas", 48, "category-2"),
]:
    for hide in ["true", "false"]:
        url = (IS + f"?query=&count=1&page=1&sc=32&hideUnavailableItems={hide}"
               "&selectedFacets=" + urllib.parse.quote(
                   json.dumps([{"key": nivel, "value": str(valor)}])))
        req = urllib.request.Request(url, headers=Jumbo.H)
        try:
            d = json.loads(urllib.request.urlopen(req, timeout=30).read())
            print(f"   {nombre:20} hide={hide:5} -> recordsFiltered="
                  f"{d.get('recordsFiltered')}")
        except Exception as e:
            print(f"   {nombre:20} hide={hide:5} -> ERR {e}")

print()
print("=== ¿Y el 'total' con fq de la categoria + hideUnavailable? ===")


def total(fqs, extra=""):
    q = ["_from=0", "_to=0", "sc=32"]
    q += ["fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs]
    url = Jumbo.S + "?" + "&".join(q) + extra
    req = urllib.request.Request("https://www.jumbo.com.ar" + url, headers=Jumbo.H)
    try:
        r = urllib.request.urlopen(req, timeout=30)
        r.read()
        res = r.headers.get("resources")
        return int(res.split("/")[-1]) if res and "/" in res else None
    except Exception as e:
        return f"ERR {e}"


print(f"   C:3 sin filtro          -> {total(['C:3'])}")
print(f"   C:3 con precio > 0      -> {total(['C:3', 'P:[1 TO 99999999]'])}")
print(f"   C:3 + disponible        -> {total(['C:3'], '&isAvailable=true')}")
