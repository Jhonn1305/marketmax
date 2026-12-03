"""Sonda 25: ¿el carrito aguanta los 20.608 productos seguidos?

Ya sabemos:
  - tope duro de 300 productos por carrito (`cartMaxProductCountReached`)
  - 1.39 s por carrito nuevo de 50  ->  36 productos/s con 1 hilo
  - 6 carritos en paralelo  ->  105 productos/s

Pero eso fueron 6 carritos. El scraper necesita ~412 carritos seguidos, cada
uno con hasta 50 productos, con varias unidades (para ver si hay stock).

Esta sonda hace la corrida completa pero chica, escalando:
   R1)  40 carritos x 50 =   2.000 productos, 1 hilo
   R2) 120 carritos x 50 =   6.000 productos, 4 hilos
   R3) 160 carritos x 50 =   8.000 productos, 6 hilos

y para cada uno reporta: HTTP, cuantos productos vinieron, cuantas tandas
fallaron, latencia y si aparecio bloqueo.

IMPORTANTE: pide 2 unidades de cada producto para forzar el stock y ademas
poder leer el precio unitario (value/cantidad). Ojo: el tope de 300 es de
productos, no de unidades: 50 productos x 2 unidades = 100 unidades, entra
holgado.
"""
import json
import random
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"
CAT = "/api/catalog_system/pub/products/search?ft=%s&_from=%d&_to=%d&sc=1"

BLOQUEO = threading.Event()


def pedir(ruta, metodo="GET", cuerpo=None, timeout=60):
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
        return e.code, e.read().decode("utf-8", "replace")[:200], time.time() - t0
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"[:120], time.time() - t0


def material(total, palabras=("leche", "galleta", "cafe", "yerba", "aceite",
                              "arroz", "fideo", "azucar", "harina", "agua")):
    skus = []
    for p in palabras:
        d = 0
        while len(skus) < total and d < 400:
            st, b, _ = pedir(CAT % (p, d, d + 49))
            if st not in (200, 206):
                break
            for pr in json.loads(b):
                for it in (pr.get("items") or []):
                    if it.get("itemId"):
                        skus.append(str(it["itemId"]))
            d += 50
        if len(skus) >= total:
            break
    return list(dict.fromkeys(skus))[:total]


def una_ronda(skus, hilos, etiqueta):
    """Reparte `skus` en carritos de 50 y los procesa con N hilos."""
    print("\n" + "=" * 78)
    print(f"{etiqueta}:  {len(skus)} productos, {hilos} hilo(s)")
    print("=" * 78)
    lotes = [skus[i:i + 50] for i in range(0, len(skus), 50)]
    print(f"  {len(lotes)} carritos de <=50 productos, pidiendo 2 unidades de cada uno")

    resultados = []
    lock = threading.Lock()
    cola = list(enumerate(lotes))

    def trabajador():
        while cola and not BLOQUEO.is_set():
            with lock:
                if not cola:
                    return
                idx, lote = cola.pop(0)
            t0 = time.time()
            st, b, _ = pedir("/api/checkout/pub/orderForm?sc=1")
            if st != 200:
                with lock:
                    resultados.append({"idx": idx, "st": st, "n": 0,
                                       "error": "crear", "seg": time.time() - t0,
                                       "skus": []})
                if st in (403, 429):
                    BLOQUEO.set()
                continue
            o = json.loads(b).get("orderFormId")
            cuerpo = json.dumps({"orderItems": [
                {"id": s, "quantity": 2, "seller": "1"} for s in lote]})
            st2, b2, _ = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1",
                               "POST", cuerpo)
            seg = time.time() - t0
            if st2 == 200:
                d = json.loads(b2)
                dent = {str(i.get("id")) for i in d.get("items") or []}
                sin = [s for s in lote if s not in dent]
                with lock:
                    resultados.append({"idx": idx, "st": 200, "n": len(dent),
                                       "seg": seg, "skus": sin,
                                       "msgs": sorted({str(m.get("code"))
                                                       for m in (d.get("messages") or [])})})
            else:
                with lock:
                    resultados.append({"idx": idx, "st": st2, "n": 0,
                                       "error": str(b2)[:100], "seg": seg,
                                       "skus": lote})
                if st2 in (403, 429):
                    BLOQUEO.set()

    t0 = time.time()
    h = [threading.Thread(target=trabajador) for _ in range(hilos)]
    [x.start() for x in h]
    [x.join() for x in h]
    total_seg = time.time() - t0

    ok = [r for r in resultados if r["st"] == 200]
    mal = [r for r in resultados if r["st"] != 200]
    pedidos = sum(len(r["skus"]) if r["st"] != 200 else 50 for r in resultados)
    traidos = sum(r["n"] for r in ok)
    segs = sorted(r["seg"] for r in resultados)
    msgs = {}
    for r in ok:
        for m in r.get("msgs") or []:
            msgs[m] = msgs.get(m, 0) + 1

    print(f"  carritos OK      : {len(ok)}/{len(resultados)}")
    print(f"  productos traidos: {traidos}/{pedidos}  ({traidos/max(pedidos,1)*100:.1f}%)")
    print(f"  tiempo           : {total_seg:.1f} s  ->  {traidos/total_seg:.1f} productos/s")
    if segs:
        print(f"  por carrito      : mediana {statistics.median(segs):.2f} s | max {segs[-1]:.2f} s")
    if mal:
        print(f"  FALLAS           : {len(mal)}  estados "
              f"{sorted({r['st'] for r in mal})}  ej {mal[0].get('error')}")
    if msgs:
        print(f"  mensajes vistos  : {msgs}")
    return {"ok": len(ok), "traidos": traidos, "pedidos": pedidos,
            "seg": total_seg, "fallas": len(mal)}


if __name__ == "__main__":
    escala = sys.argv[1] if len(sys.argv) > 1 else "todos"
    plan = {"r1": (2000, 1), "r2": (6000, 4), "r3": (8000, 6)}
    for k, (total, hilos) in plan.items():
        if escala not in ("todos", k):
            continue
        m = material(total)
        random.seed(11)
        random.shuffle(m)
        print(f"\n## material para {k}: {len(m)} SKUs")
        una_ronda(m, hilos, f"RONDA {k.upper()}")
        if BLOQUEO.is_set():
            print("\n### BLOQUEO DETECTADO: se corta aca")
            break
    print("\nFIN")
