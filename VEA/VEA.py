import json, time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor, as_completed

# --- CONFIGURACIÓN REGIONAL ---
def _project_root(start: Path) -> Path:
    """Busca el directorio que contiene config.json (sirve desde la raíz o desde VEA/)."""
    for d in (start, *start.parents):
        if (d / "config.json").exists():
            return d
    return start

BASE_DIR = _project_root(Path(__file__).resolve().parent)
CFG_PATH = BASE_DIR / "config.json"
CFG = json.loads(CFG_PATH.read_text(encoding="utf-8")) if CFG_PATH.exists() else {}

REGION_ID = CFG.get("vea_regionId", "")
SALES_CHANNEL = CFG.get("vea_salesChannel", "1")
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

CS   = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
IS   = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/"
TREE = "https://www.vea.com.ar/api/catalog_system/pub/category/tree/3"

H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if SEGMENT_COOKIE:
    H["Cookie"] = f"vtex_segment={SEGMENT_COOKIE}"

OUT  = Path(__file__).resolve().parent / "vea_catalogo_v4.jsonl"
SAFE_A, SAFE_C = 2400, 4900
MAX_PAGES_A, MAX_DEPTH = 48, 4
MAX_WORKERS = 32

PRICE_STEPS = [
    (0.01, 500), (500, 1000), (1000, 2000), (2000, 5000),
    (5000, 10000), (10000, 50000), (50000, 100000),
    (100000, 500000), (500000, 1000000), (1000000, 5000000),
    (5000000, 20000000), (20000000, 100000000),
]

def log(m):
    print(f"[{datetime.now():%H:%M:%S}] {m}", flush=True)

# ---------- A: catalog_system ----------
def cs(fqs, from_=0, to_=0):
    params = [f"_from={from_}", f"_to={to_}"]
    if SALES_CHANNEL: params.append(f"sc={SALES_CHANNEL}")
    if REGION_ID: params.append(f"regionId={quote(REGION_ID, safe='')}")
    params += ["fq=" + quote(f, safe='') for f in fqs]
    url = CS + "?" + "&".join(params)

    for a in range(3):
        try:
            with urlopen(Request(url, headers=H), timeout=20) as r:
                body = r.read()
                res = r.headers.get("resources", "0/0")
                return json.loads(body), int(res.split("/")[-1]) if "/" in res else 0
        except HTTPError as e:
            if e.code in (500, 502, 503, 504):
                time.sleep([5, 15, 30][a]); continue
            if e.code == 429:
                time.sleep(int(e.headers.get("Retry-After", 60))); continue
            return None, 0
        except Exception:
            time.sleep(5)
    return None, 0

def _offer(item, off):
    """Normaliza la oferta del seller 1: precio, item_id y lista salen del mismo offer."""
    price = off.get("Price")
    if price is None or price <= 0:
        return None
    list_price = off.get("ListPrice")
    return {
        "available": off.get("IsAvailable") is True,
        "price": float(price),
        "item_id": item.get("itemId"),
        # ListPrice viene con 2 decimales corridos (243719 -> 2437.19)
        "list_price": round(float(list_price) / 100, 2) if list_price else None,
    }

def slim(p):
    ean = None
    best = None

    for item in p.get("items") or []:
        if ean is None and item.get("ean"):
            ean = item["ean"]

        for s in item.get("sellers") or []:
            if str(s.get("sellerId")) != "1":
                continue
            cand = _offer(item, s.get("commertialOffer") or {})
            if cand is None:
                continue
            # Preferimos disponible; entre iguales, el más barato.
            if best is None or (cand["available"], -cand["price"]) > (best["available"], -best["price"]):
                best = cand

    return {
        "id": p["productId"],
        "item_id": best["item_id"] if best else None,
        "name": p.get("productName"),
        "brand": p.get("brand"),
        "link": p.get("link"),
        "cats": p.get("categories", []),
        "price": best["price"] if best else None,
        "list_price": best["list_price"] if best else None,
        "ean": ean,
        "available": best["available"] if best else False,
    }

def paginate_a(fqs, seen, f, total=0):
    n_pages = min(MAX_PAGES_A, (total + 49) // 50) if total else MAX_PAGES_A
    added = 0
    done = 0
    t0 = time.time()
    def fetch(page):
        data, _ = cs(fqs, page * 50, page * 50 + 49)
        return data
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        for data in ex.map(fetch, range(n_pages)):
            done += 1
            if not data:
                continue
            for prod in data:
                pid = prod["productId"]
                if pid in seen:
                    continue
                seen[pid] = slim(prod); added += 1
                f.write(json.dumps(seen[pid], ensure_ascii=False) + "\n")
            f.flush()
            if done % 8 == 0 or done == n_pages:
                rate = done / (time.time() - t0) if time.time() > t0 else 0
                eta = (n_pages - done) / rate if rate > 0 else 0
                log(f"    pág {done}/{n_pages} | {rate:.1f} pág/s | ETA {int(eta)}s")
    return added

def segment_a(cat_fq, seen, f, label, ranges, depth=0):
    for lo, hi in ranges:
        fqs = [cat_fq, f"P:[{lo} TO {hi}]"] if cat_fq else [f"P:[{lo} TO {hi}]"]
        _, t = cs(fqs)
        if t == 0: continue
        log(f"{'  '*depth}A {label} [{lo:.0f}-{hi:.0f}] = {t}")
        if t > SAFE_A and depth < MAX_DEPTH:
            step = (hi - lo) / 10
            segment_a(cat_fq, seen, f, label,
                      [(lo + i*step, lo + (i+1)*step) for i in range(10)], depth+1)
        else:
            n = paginate_a(fqs, seen, f, t)
            log(f"{'  '*depth}  +{n} (acum {len(seen)})")
        time.sleep(0.25)

def fase_a():
    log(f"A) catalog_system (Canal: {SALES_CHANNEL})")
    with urlopen(Request(TREE, headers=H), timeout=20) as r:
        tree = json.loads(r.read())
    top = [n for n in tree if n.get("id")]
    seen = {}
    with OUT.open("w", encoding="utf-8") as f:
        for i, node in enumerate(top, 1):
            cat_fq = f"C:/{node['id']}/"
            _, t = cs([cat_fq])
            log(f"[{i}/{len(top)}] {node['name']}: {t} SKUs")
            if t == 0: continue
            if t <= SAFE_A:
                paginate_a([cat_fq], seen, f, t)
            else:
                segment_a(cat_fq, seen, f, node['name'], PRICE_STEPS)
    log(f"A FIN: {len(seen)} con precio >0")
    return seen

# ---------- C: ISearch ----------
def call_c(price_path, page=1, count=100):
    url = IS
    if price_path: url += f"price/{price_path}"
    q = {"query": "", "count": count, "page": page, "hideUnavailableItems": "true"}
    if SALES_CHANNEL: q["sc"] = SALES_CHANNEL
    if REGION_ID: q["regionId"] = REGION_ID
    url += "?" + urlencode(q)

    for a in range(2):
        try:
            with urlopen(Request(url, headers=H), timeout=15) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(3)
    return None

def paginate_c(pp, total, seen):
    n_pages = min(50, (total + 99) // 100)
    added = 0
    done = 0
    t0 = time.time()
    def fetch(page):
        return call_c(pp, page, 100)
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        for d in ex.map(fetch, range(1, n_pages + 1)):
            done += 1
            if not d:
                continue
            for p in d.get("products", []):
                pid = p["productId"]
                if pid not in seen:
                    seen.add(pid)
                    added += 1
            if done % 10 == 0 or done == n_pages:
                rate = done / (time.time() - t0) if time.time() > t0 else 0
                eta = (n_pages - done) / rate if rate > 0 else 0
                log(f"    C pág {done}/{n_pages} | ETA {int(eta)}s")
    return added

def segment_c(price_ranges, seen, depth=0):
    for lo, hi in price_ranges:
        pp = f"{lo}:{hi}"
        d = call_c(pp, 1, 1)
        if not d:
            continue
        total = d.get("recordsFiltered", 0)
        if total == 0:
            continue
        log(f"C [{lo:.0f}-{hi:.0f}] = {total}")
        if total > SAFE_C and depth < MAX_DEPTH:
            step = (hi - lo) / 10
            segment_c([(lo + i*step, lo + (i+1)*step) for i in range(10)], seen, depth+1)
        else:
            n = paginate_c(pp, total, seen)
            log(f"C [{lo:.0f}-{hi:.0f}] +{n} (acum {len(seen)})")

def fase_c():
    log("C) ISearch disponibles...")
    seen = set()
    segment_c(PRICE_STEPS, seen)
    log(f"C FIN: {len(seen)} ids disponibles")
    return seen

def merge(seen_a, avail_ids):
    tmp = OUT.with_suffix(".jsonl.tmp")
    n = av = 0
    with tmp.open("w", encoding="utf-8") as fo:
        for pid, prod in seen_a.items():
            if pid in avail_ids:
                prod["available"] = True
            if prod["available"]: av += 1
            fo.write(json.dumps(prod, ensure_ascii=False) + "\n")
            n += 1
    tmp.replace(OUT)
    log(f"FINAL: {n} productos, {av} disponibles")

if __name__ == "__main__":
    t0 = time.time()
    seen_a = fase_a()
    avail = fase_c()
    merge(seen_a, avail)
    log(f"Tiempo total: {time.time()-t0:.1f}s")
