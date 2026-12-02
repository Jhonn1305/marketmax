"""Sonda VEA: tamano de pagina en catalog_system y en ISearch.

VEA ya usa 50 por pagina en catalog_system. VTEX normalmente acepta 50 como
maximo, pero hay que confirmarlo con el canal de venta real (sc de config.json).
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8")) if (BASE_DIR / "config.json").exists() else {}
REGION_ID = CFG.get("vea_regionId", "")
SC = CFG.get("vea_salesChannel", "1")
SEG = CFG.get("vea_segment_cookie", "")

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
IS = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if SEG:
    H["Cookie"] = f"vtex_segment={SEG}"

print(f"sc={SC} regionId={REGION_ID[:28]}... segment={'si' if SEG else 'NO'}")


def probar_cs(hasta):
    q = [f"_from=0", f"_to={hasta}", f"sc={SC}"]
    if REGION_ID:
        q.append("regionId=" + urllib.parse.quote(REGION_ID, safe=""))
    url = CS + "?" + "&".join(q)
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=90) as r:
            b = r.read()
            st = r.status
            res = r.headers.get("resources", "")
        dt = time.time() - t0
        d = json.loads(b)
        print(f"cs _to={hasta:<5} HTTP {st} {len(b):>9} B {dt:6.2f}s items={len(d)} res={res}")
    except Exception as e:
        print(f"cs _to={hasta:<5} ERROR {type(e).__name__} {getattr(e, 'code', '')}")


def probar_is(count):
    q = {"query": "", "count": count, "page": 1, "hideUnavailableItems": "true", "sc": SC}
    if REGION_ID:
        q["regionId"] = REGION_ID
    url = IS + "?" + urllib.parse.urlencode(q)
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=90) as r:
            b = r.read()
            st = r.status
        dt = time.time() - t0
        d = json.loads(b)
        print(f"is count={count:<5} HTTP {st} {len(b):>9} B {dt:6.2f}s productos={len(d.get('products', []))} total={d.get('recordsFiltered')}")
    except Exception as e:
        print(f"is count={count:<5} ERROR {type(e).__name__} {getattr(e, 'code', '')}")


if __name__ == "__main__":
    print("--- catalog_system ---")
    for hasta in (49, 99, 199, 499):
        probar_cs(hasta)
    print("--- ISearch ---")
    for c in (100, 100, 250):
        probar_is(c)
