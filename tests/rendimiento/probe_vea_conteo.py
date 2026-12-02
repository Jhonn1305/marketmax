"""Cuenta peticiones REALES del barrido actual de VEA (simulado en seco).

VEA.py:
  - por cada categoria: 1 sonda de total
  - si total > SAFE_A(2400): prueba los 12 pasos de PRICE_STEPS; cada paso:
       1 sonda de total, y si > 2400 -> parte en 10 recursivamente (hasta 4
       niveles) -> muchas sondas
  - cada hoja: ceil(total/50) paginas
  - ademas fase_c: ISearch con count=100, dividiendo por precio, y
    pagina min(50, ...) por rango.
Esto intenta estimar cuantas peticiones hace hoy y cuantas haria con
N categorias en paralelo sin el sleep.
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

BASE_DIR = Path(__file__).resolve().parent.parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SC = CFG["vea_salesChannel"]
REGION = CFG["vea_regionId"]
SEG = CFG["vea_segment_cookie"]
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
TREE = "https://www.vea.com.ar/api/catalog_system/pub/category/tree/3"
H = {"User-Agent": "Mozilla/5.0", "Cookie": f"vtex_segment={SEG}"}

PRICE_STEPS = [
    (0.01, 500), (500, 1000), (1000, 2000), (2000, 5000),
    (5000, 10000), (10000, 50000), (50000, 100000),
    (100000, 500000), (500000, 1000000), (1000000, 5000000),
    (5000000, 20000000), (20000000, 100000000),
]
SAFE_A = 2400


def total(fqs):
    params = ["_from=0", "_to=0", f"sc={SC}", "regionId=" + urllib.parse.quote(REGION, safe="")]
    params += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    url = CS + "?" + "&".join(params)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=60) as r:
            return int(r.headers.get("resources", "/0/0").split("/")[-1])
    except Exception:
        return 0


def contar_cat(cat_fq, label, depth=0, acc=None):
    """Simula segment_a: devuelve (sondas, paginas)."""
    if acc is None:
        acc = [0, 0]
    for lo, hi in PRICE_STEPS:
        fqs = [cat_fq, f"P:[{lo} TO {hi}]"] if cat_fq else [f"P:[{lo} TO {hi}]"]
        t = total(fqs)
        acc[0] += 1
        if t == 0:
            continue
        if t > SAFE_A and depth < 4:
            step = (hi - lo) / 10
            for i in range(10):
                sub = [(lo + i * step, lo + (i + 1) * step)]
                for s_lo, s_hi in sub:
                    fq2 = [cat_fq, f"P:[{s_lo} TO {s_hi}]"] if cat_fq else [f"P:[{s_lo} TO {s_hi}]"]
                    t2 = total(fq2)
                    acc[0] += 1
                    if t2 == 0:
                        continue
                    if t2 > SAFE_A and depth + 1 < 4:
                        step2 = (s_hi - s_lo) / 10
                        for j in range(10):
                            lo3 = s_lo + j * step2
                            fq3 = [cat_fq, f"P:[{lo3} TO {lo3 + step2}]"] if cat_fq else [f"P:[{lo3} TO {lo3 + step2}]"]
                            t3 = total(fq3)
                            acc[0] += 1
                            if t3:
                                acc[1] += min(48, -(-t3 // 50))
                    else:
                        acc[1] += min(48, -(-t2 // 50))
        else:
            acc[1] += min(48, -(-t // 50))
    return acc


if __name__ == "__main__":
    with urllib.request.urlopen(urllib.request.Request(TREE, headers=H), timeout=60) as r:
        tree = json.loads(r.read())
    tot_s = tot_p = 0
    for node in tree:
        if not node.get("id"):
            continue
        cat_fq = f"C:/{node['id']}/"
        t = total([cat_fq])
        if t == 0:
            continue
        if t <= SAFE_A:
            s, p = 1, min(48, -(-t // 50))
        else:
            s, p = contar_cat(cat_fq, node["name"])
        tot_s += s
        tot_p += p
        print(f"  {node['name'][:30]:30} total={t:>7} sondas={s:>4} pags={p:>5}")
    print(f"\nTOTAL: {tot_s} sondas + {tot_p} paginas = {tot_s + tot_p} peticiones (fase A)")
    print("Con 32 hilos a ~2s/tanda: ", end="")
    print(f"{(tot_s + tot_p) / 32 * 2.0:.0f}s aprox")
