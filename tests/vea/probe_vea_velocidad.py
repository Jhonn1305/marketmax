"""probe_vea_velocidad.py — encuentra el maximo de page_size y concurrencia para VEA.py.

Usa busqueda exponencial (x2) para el techo y binaria para el maximo exacto.
CUIDADO: la fase de concurrencia puede gatillar Akamai; arranca y frena si ves HTTP 429/403.
"""
import json
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if CFG.get("vea_segment_cookie"):
    H["Cookie"] = f"vtex_segment={CFG['vea_segment_cookie']}"

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

def fetch(_from, _to):
    url = f"{CS}/?fq=C:/1/&sc={SC}&_from={_from}&_to={_to}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=20) as r:
            return len(json.loads(r.read()))
    except urllib.error.HTTPError as e:
        return f"HTTP{e.code}"
    except Exception as e:
        return type(e).__name__

def ok(r):
    return isinstance(r, int) and r > 0

def binario(fn, lo, hi):
    while hi - lo > 1:
        mid = (lo + hi) // 2
        r = fn(mid)
        print(f"  bin {mid}: {r}")
        if ok(r):
            lo = mid
        else:
            hi = mid
    return lo

# --- 1. PAGE SIZE: exponencial -> binaria ---
print("=== PAGE SIZE (SKUs por request) ===")
good, bad = 50, None
size = 100
while size <= 2500:
    r = fetch(0, size - 1)
    print(f"  _to={size - 1}: {r}")
    if ok(r):
        good = size
        size *= 2
    else:
        bad = size
        break
if bad is None:
    print(f"  -> MAX: {good} (sin techo; el limite duro es _from=2500)")
else:
    print(f"  -> MAX PAGE SIZE: {binario(lambda s: fetch(0, s - 1), good, bad)}")

# --- 2. CONCURRENCIA: exponencial ---
print("\n=== CONCURRENCIA (workers en paralelo) ===")
def uno(i):
    return fetch(i * 50, i * 50 + 49)

for k in [16, 32, 64]:
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=k) as ex:
        rs = list(ex.map(uno, range(k)))
    dt = time.time() - t0
    print(f"  {k} workers: {rs} en {dt:.2f}s")
    time.sleep(2)  # pausa para no gatillar Akamai
