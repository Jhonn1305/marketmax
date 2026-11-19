"""Prueba si catalog_system (fase A) devuelve productos sin stock.

Si el producto 41367 aparece o no en la búsqueda por categoría, sabremos si
la fase A lo captura cuando no tiene stock.
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

CFG = json.loads(Path(r"D:\Escritorio\MARKETMAX\config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")
REG = CFG.get("vea_regionId", "")
SEG = CFG.get("vea_segment_cookie", "")

H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if SEG:
    H["Cookie"] = f"vtex_segment={SEG}"

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
TREE = "https://www.vea.com.ar/api/catalog_system/pub/category/tree/3"

PIDS = {"41367": "Spaghetti", "41379": "Tallarin", "41370": "Mostachol"}


def cs(fqs, from_=0, to_=49):
    params = [f"_from={from_}", f"_to={to_}", f"sc={SC}"]
    if REG:
        params.append("regionId=" + urllib.parse.quote(REG, safe=""))
    params += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    url = CS + "?" + "&".join(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=25) as r:
        body = r.read()
        total = int(r.headers.get("resources", "0/0").split("/")[-1] or 0)
    return json.loads(body), total


# Con qué filtro aparecen los fideos La Providencia
print("=== ¿Qué filtro los encuentra? ===\n")
pruebas = [
    ("productId", "fq=productId"),
    ("categoría Almacén", "C:/10/"),
    ("EAN", None),
]

# 1. por categoría de fideos
with urllib.request.urlopen(urllib.request.Request(TREE, headers=H), timeout=25) as r:
    tree = json.loads(r.read())

def buscar_nodo(nodos, nombre):
    for n in nodos:
        if nombre.lower() in (n.get("name") or "").lower():
            return n
        for ch in n.get("children") or []:
            r = buscar_nodo([ch], nombre)
            if r:
                return r
    return None

almacen = buscar_nodo(tree, "Almacen") or buscar_nodo(tree, "Almacén")
print("ramas de Almacén:")
for ch in (almacen or {}).get("children") or []:
    print("  ", ch.get("id"), ch.get("name"))
