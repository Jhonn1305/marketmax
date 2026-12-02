"""Sonda VEA: cuantas peticiones hace el barrido ACTUAL y cuanto cuesta.

El codigo actual (VEA.py) llama `cs(fqs)` SIN paginar solo para leer el header
`resources` y saber el total. Esa sonda se hace en serie, una por paso de
precio, y es lo que domina el tiempo. Aca se mide:
  1. Cuanto tarda una sonda de total (pocos items).
  2. Cuantas categorias de nivel 1 hay y cuantos pasos de precio se prueban.
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "1")
REGION = CFG.get("vea_regionId", "")
SEG = CFG.get("vea_segment_cookie", "")

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
TREE = "https://www.vea.com.ar/api/catalog_system/pub/category/tree/3"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if SEG:
    H["Cookie"] = f"vtex_segment={SEG}"


def total(fqs):
    params = ["_from=0", "_to=4", f"sc={SC}"]
    if REGION:
        params.append("regionId=" + urllib.parse.quote(REGION, safe=""))
    params += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    url = CS + "?" + "&".join(params)
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=60) as r:
            return int(r.headers.get("resources", "/0/0").split("/")[-1]), time.time() - t0
    except Exception as e:
        return -1, time.time() - t0


if __name__ == "__main__":
    with urllib.request.urlopen(urllib.request.Request(TREE, headers=H), timeout=60) as r:
        tree = json.loads(r.read())
    print(f"categorias nivel 1: {len(tree)}")

    t0 = time.time()
    n, dt = total([])
    print(f"total global = {n} en {dt:.2f}s")

    print("--- sondas por categoria (en serie, como hace VEA.py) ---")
    suma = 0
    for node in tree:
        n, dt = total([f"C:/{node['id']}/"])
        suma += max(n, 0)
        print(f"  {node['name'][:34]:34} {n:>7} ({dt:4.2f}s)")
    print(f"suma por categoria: {suma} en {time.time() - t0:.1f}s")
