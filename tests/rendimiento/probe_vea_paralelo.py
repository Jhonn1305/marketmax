"""Sonda VEA: cuanto se gana paralelizando a nivel de CATEGORIA.

VEA.py hoy recorre las 23 categorias EN SERIE. Dentro de cada una paga 32
peticiones a la vez, pero solo despues de terminar la anterior. Con 32 hilos
confirmados sin bloqueo (probe_hilos), se pueden poner varias categorias en
paralelo.

Medir: 32 peticiones lanzadas
  a) como ahora: todas de la MISMA categoria (secuencial por categoria)
  b) mezclando 4 categorias x 8 paginas
VEA solo pagina hasta _to=49, asi que cada categoria grande necesita partirse
por precio. La comparacion es de latencia pura.
"""
import time
import urllib.parse
import urllib.request
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SC = CFG["vea_salesChannel"]
REGION = CFG["vea_regionId"]
SEG = CFG["vea_segment_cookie"]

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json",
     "Cookie": f"vtex_segment={SEG}"}

# ids de nivel 1 tomados del arbol
import urllib.request as u
with u.urlopen(u.Request("https://www.vea.com.ar/api/catalog_system/pub/category/tree/3", headers=H), timeout=60) as r:
    TREE = json.loads(r.read())
CATS = [(n["id"], n["name"]) for n in TREE if n.get("id") and n["name"] != "Luces c/toma"]

RANGOS = [(1, 100000), (100000, 300000), (300000, 700000), (700000, 99999999)]


def pedir(cat, rango, desde):
    fqs = [f"C:/{cat}/", f"P:[{rango[0]} TO {rango[1]}]"]
    params = [f"_from={desde}", f"_to={desde + 49}", f"sc={SC}",
              "regionId=" + urllib.parse.quote(REGION, safe="")]
    params += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    url = CS + "?" + "&".join(params)
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=90) as r:
            n = len(r.read())
        return n, time.time() - t0
    except Exception:
        return 0, time.time() - t0


def tanda(tareas, hilos=32):
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=hilos) as ex:
        res = list(ex.map(lambda t: pedir(*t), tareas))
    dt = time.time() - t0
    ok = sum(1 for n, _ in res if n > 0)
    return dt, ok, sum(n for n, _ in res) / 1e6


if __name__ == "__main__":
    # a) una sola categoria grande, 8 tandas de 4 paginas
    cat = 161  # Almacen suele ser id bajo; usar el primero de la lista real
    cat = CATS[0][0]
    print(f"a) 8 tandas de 4 paginas, 1 categoria ({CATS[0][1]})")
    t0 = time.time()
    for k in range(8):
        dt, ok, mb = tanda([(cat, RANGOS[0], k * 4 + i) for i in range(4)])
    print(f"   total {time.time() - t0:.2f}s")

    print("b) 32 paginas repartidas en 4 categorias a la vez")
    t0 = time.time()
    tareas = []
    for idx in range(4):
        c = CATS[idx][0]
        tareas += [(c, RANGOS[0], idx * 8 + i) for i in range(8)]
    dt, ok, mb = tanda(tareas)
    print(f"   total {dt:.2f}s ok={ok}/32 {mb:.1f} MB")

    print("c) 32 paginas de UNA sola categoria (lo que hace VEA hoy)")
    t0 = time.time()
    dt, ok, mb = tanda([(cat, RANGOS[0], i) for i in range(32)])
    print(f"   total {dt:.2f}s ok={ok}/32 {mb:.1f} MB")
