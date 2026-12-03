"""Sonda 34: el carrito como scraper - ¿0.5 s por 300 productos?

Ya esta todo medido menos una cosa: la tasa sostenida cuando el tope es de 300
SKUs por carrito y no de 50. Esta sonda hace una corrida de prueba:

  X) 5.000 SKUs (el catalogo no deja paginar mas alla de 2.550, asi que se
     repiten para llenar 10 carritos) con 8 y con 12 hilos.

Mide: productos/s, carritos/s, latencias y aparicion de bloqueo.
"""
import json
import statistics
import threading
import time
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"
BLOQUEO = threading.Event()
lock = threading.Lock()


def pedir(ruta, metodo="GET", cuerpo=None, timeout=120):
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace"), time.time() - t0
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:300], time.time() - t0
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"[:200], time.time() - t0


SKUS = []
d = 0
while len(SKUS) < 2550 and d <= 2500:
    st, b, _ = pedir(f"/api/catalog_system/pub/products/search?_from={d}&_to={d+49}&sc=1")
    if st not in (200, 206):
        break
    for p in json.loads(b):
        for it in (p.get("items") or []):
            if it.get("itemId"):
                SKUS.append((str(it["itemId"]),
                             str((it.get("sellers") or [{}])[0].get("sellerId") or "1")))
    d += 50
SKUS = list(dict.fromkeys(SKUS))
print(f"material: {len(SKUS)} SKUs")


def ronda(hilos, total, lote=300, cant=8):
    print("\n" + "=" * 78)
    print(f"{total} SKUs, {lote} por carrito, {cant} unidades de cada uno, "
          f"{hilos} hilos")
    print("=" * 78)
    # material: repetimos para llenar; lo que importa es el ritmo
    m = SKUS * (total // len(SKUS) + 1)
    lotes = [m[i:i + lote] for i in range(0, total, lote)]
    res = []
    cola = list(lotes)
    t0 = time.time()

    def trab():
        while not BLOQUEO.is_set():
            with lock:
                if not cola:
                    return
                lote2 = cola.pop(0)
            t1 = time.time()
            st, b, _ = pedir("/api/checkout/pub/orderForm?sc=1")
            if st != 200:
                with lock:
                    res.append((st, 0, time.time() - t1))
                if st in (403, 429, 502, 503):
                    BLOQUEO.set()
                continue
            o = json.loads(b).get("orderFormId")
            cuerpo = json.dumps({"orderItems": [
                {"id": s, "quantity": cant, "seller": sl} for s, sl in lote2]})
            st2, b2, _ = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1",
                               "POST", cuerpo)
            seg = time.time() - t1
            n = 0
            if st2 == 200:
                n = len(json.loads(b2).get("items") or [])
            with lock:
                res.append((st2, n, seg))
                if st2 in (403, 429, 502, 503):
                    BLOQUEO.set()

    hs = [threading.Thread(target=trab) for _ in range(hilos)]
    [h.start() for h in hs]
    [h.join() for h in hs]
    dur = time.time() - t0
    ok = [r for r in res if r[0] == 200]
    segs = sorted(r[2] for r in res)
    print(f"  carritos {len(ok)}/{len(res)} OK | {dur:.1f} s | "
          f"{sum(r[1] for r in ok)/dur:.0f} productos/s | "
          f"{len(ok)/dur:.2f} carritos/s")
    print(f"  latencia mediana {statistics.median(segs)*1000:.0f} ms | "
          f"max {segs[-1]*1000:.0f} ms")
    falt = [r[0] for r in res if r[0] != 200]
    if falt:
        print(f"  estados malos: {sorted(set(falt))}")
    return dur


ronda(8, 3000)
if not BLOQUEO.is_set():
    ronda(12, 6000)
if not BLOQUEO.is_set():
    ronda(16, 9000)
print("\nFIN")
