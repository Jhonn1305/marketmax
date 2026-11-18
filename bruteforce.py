"""bruteforce.py — exponencial (x2) + binaria para cualquier metrica.

HTTP400 = LIMITE PRACTICO (techo donde ya no hay mas paginas/datos), no el maximo
permitido por el servidor. Al encontrarlo, la binaria busca el valor exacto OK.
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE_DIR = Path(__file__).resolve().parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if CFG.get("vea_segment_cookie"):
    H["Cookie"] = f"vtex_segment={CFG['vea_segment_cookie']}"
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

def fetch(_from=0, _to=49):
    url = f"{CS}/?fq=C:/1/&sc={SC}&_from={_from}&_to={_to}"
    try:
        with urlopen(Request(url, headers=H), timeout=20) as r:
            return len(json.loads(r.read()))
    except HTTPError as e:
        return f"HTTP{e.code}"
    except Exception as e:
        return type(e).__name__

def ok(r):
    return isinstance(r, int) and r > 0

def find_max(fn, start=1, limit=256, pause=2):
    """Maximo N donde fn(N) es OK. Exponencial (x2) hasta el LIMITE PRACTICO, luego binaria."""
    if not fn(start):
        print(f"  {start}: FALLA (ni el minimo)")
        return 0
    lo = start
    hi = start * 2
    while hi <= limit and fn(hi):
        print(f"  {hi}: OK")
        lo = hi
        hi *= 2
        time.sleep(pause)
    if hi > limit:
        print(f"  tope de seguridad {limit} alcanzado")
        return lo
    print(f"  {hi}: FALLA -> limite PRACTICO entre {lo} y {hi}")
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if fn(mid):
            print(f"  bin {mid}: OK")
            lo = mid
        else:
            print(f"  bin {mid}: FALLA")
            hi = mid
        time.sleep(pause)
    print(f"  -> MAX PRACTICO: {lo}")
    return lo

def test_concurrency(k):
    # k requests en paralelo al MISMO offset (concurrencia pura, no paginas)
    with ThreadPoolExecutor(max_workers=k) as ex:
        rs = list(ex.map(lambda _: fetch(0, 49), range(k)))
    return all(ok(r) for r in rs)

if __name__ == "__main__":
    print("=== MAX WORKERS (concurrencia pura) ===")
    find_max(test_concurrency)
