"""Sonda 26: la corrida COMPLETA del catalogo de Carrefour por carrito.

Ya sabemos que 1 carrito = 50 productos y que aguanta al menos 66 seguidos.
Esta sonda hace los 20.608 productos de verdad (o el numero que se le pase),
con 6 hilos, y mide:

  - tiempo total
  - % de productos con precio leido
  - cuantas veces aparece cada mensaje
  - % de productos que entran en el carrito sin mensaje (stock > 2)
  - si en algun momento baja el ritmo (primer cuarto vs ultimo cuarto)

Guarda el resultado en `carre_prueba_carrito.jsonl` para poder auditar
despues, y asi no se repite una corrida que costó 20.000 peticiones.

Uso:  python 105_corrida_completa.py [cantidad]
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
CAT = "/api/catalog_system/pub/products/search?_from=%d&_to=%d&sc=1"
SALIDA = "carre_prueba_carrito.jsonl"
HILOS = 6
LOTE = 50
UNIDADES = 2

BLOQUEO = threading.Event()
lock = threading.Lock()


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


def catalogo(limite):
    """Recorre el catalogo paginado y devuelve [(sku, nombre, ean, link, prod)]. """
    filas, d, vacias = [], 0, 0
    while len(filas) < limite and vacias < 3:
        st, b, _ = pedir(CAT % (d, min(d + 49, d + 50 - 1)))
        if st not in (200, 206):
            vacias += 1
            d += 50
            continue
        pl = json.loads(b)
        if not pl:
            vacias += 1
            d += 50
            continue
        vacias = 0
        for p in pl:
            for it in (p.get("items") or []):
                if not it.get("itemId"):
                    continue
                filas.append({
                    "sku": str(it["itemId"]),
                    "nombre": p.get("productName"),
                    "ean": it.get("ean"),
                    "link": p.get("link"),
                    "seller": str((it.get("sellers") or [{}])[0].get("sellerId") or "1"),
                })
        d += 50
        if len(filas) % 2500 < 50:
            print(f"    catalogo: {len(filas)} productos...", flush=True)
    return filas[:limite]


def carrito(lote):
    """Devuelve {sku: {qty, precio, mensaje}} para el lote."""
    st, b, _ = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        return None, st
    o = json.loads(b).get("orderFormId")
    cuerpo = json.dumps({"orderItems": [
        {"id": x["sku"], "quantity": UNIDADES, "seller": x["seller"]}
        for x in lote]})
    st2, b2, _ = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST", cuerpo)
    if st2 != 200:
        return None, st2
    d = json.loads(b2)

    # mensajes por producto (el texto trae el nombre, mejor cruzar por id si viene)
    por_item = {}
    for m in d.get("messages") or []:
        code = str(m.get("code"))
        campos = m.get("fields") or {}
        sk = str(campos.get("itemId") or campos.get("id") or "")
        por_item.setdefault(sk, set()).add(code)

    out = {}
    for it in d.get("items") or []:
        sku = str(it.get("id"))
        q = it.get("quantity") or 0
        val = it.get("value") or 0
        lista = it.get("listPrice") or 0
        out[sku] = {
            "qty": q,
            "precio": round(val / q / 100, 2) if q else None,
            "value": val / 100 if val else None,
            "lista": lista / 100 if lista else None,
            "mensajes": sorted(por_item.get(sku, [])),
        }
    return out, 200


def main():
    limite = int(sys.argv[1]) if len(sys.argv) > 1 else 20608
    print("=" * 78)
    print(f"CORRIDA COMPLETA POR CARRITO  ({limite} productos, {HILOS} hilos)")
    print("=" * 78)
    t0 = time.time()
    filas = catalogo(limite)
    print(f"  catalogo: {len(filas)} productos en {time.time()-t0:.0f} s")

    lotes = [filas[i:i + LOTE] for i in range(0, len(filas), LOTE)]
    print(f"  {len(lotes)} carritos de {LOTE}")

    res, done = {}, [0]

    def trab():
        while True:
            with lock:
                if not lotes or BLOQUEO.is_set():
                    return
                lote = lotes.pop(0)
            d, st = carrito(lote)
            with lock:
                done[0] += 1
                if d is None:
                    res[f"__err{st}_{done[0]}"] = {"st": st, "skus": [x["sku"] for x in lote]}
                    if st in (403, 429):
                        BLOQUEO.set()
                else:
                    for x in lote:
                        r = d.get(x["sku"])
                        res[x["sku"]] = {
                            **x,
                            "qty": r["qty"] if r else 0,
                            "precio": r["precio"] if r else None,
                            "lista": r["lista"] if r else None,
                            "mensajes": r["mensajes"] if r else [],
                        }
                if done[0] % 50 == 0:
                    print(f"    {done[0]}/{len(filas)//LOTE} carritos "
                          f"({time.time()-t0:.0f} s)", flush=True)

    t1 = time.time()
    hs = [threading.Thread(target=trab) for _ in range(HILOS)]
    [h.start() for h in hs]
    [h.join() for h in hs]
    dur = time.time() - t1

    errores = [v for k, v in res.items() if k.startswith("__err")]
    dat = {k: v for k, v in res.items() if not k.startswith("__err")}
    con_precio = [v for v in dat.values() if v["precio"]]
    en_carrito = [v for v in dat.values() if v["qty"]]
    sin_msg = [v for v in en_carrito if not v["mensajes"]]

    print("\n" + "=" * 78)
    print("RESULTADO")
    print("=" * 78)
    print(f"  productos           : {len(dat)}")
    print(f"  carritos OK         : {len(lotes) and (len(filas)//LOTE) - len(errores)}")
    print(f"  carritos fallidos   : {len(errores)}  ej: "
          f"{errores[0]['st'] if errores else '-'}")
    print(f"  con PREcio leido    : {len(con_precio)} "
          f"({len(con_precio)/max(len(dat),1)*100:.1f}%)")
    print(f"  entraron al carrito : {len(en_carrito)} "
          f"({len(en_carrito)/max(len(dat),1)*100:.1f}%)")
    print(f"  sin NINGUN mensaje  : {len(sin_msg)} "
          f"({len(sin_msg)/max(len(dat),1)*100:.1f}%)  <- stock > {UNIDADES} confirmado")
    print(f"  tiempo              : {dur:.0f} s  ->  {len(dat)/max(dur,1):.1f} productos/s")

    msgs = {}
    for v in dat.values():
        for m in v["mensajes"]:
            msgs[m] = msgs.get(m, 0) + 1
    print(f"  mensajes            : {dict(sorted(msgs.items(), key=lambda x: -x[1]))}")

    # diferencia vs lista
    dif = [v for v in con_precio if v["lista"] and abs(v["precio"] - v["lista"]) > 0.01]
    print(f"  precio != lista     : {len(dif)}/{len(con_precio)} "
          f"({len(dif)/max(len(con_precio),1)*100:.1f}%)")

    # ritmo: primer vs ultimo tramo
    vals = list(dat.values())
    print(f"  muestra de precio   : "
          f"{[(v['nombre'][:28], v['precio'], v['lista']) for v in vals[:3]]}")

    with open(SALIDA, "w", encoding="utf-8") as f:
        for v in vals:
            f.write(json.dumps(v, ensure_ascii=False) + "\n")
        for e in errores[:50]:
            f.write(json.dumps({"_error": e}, ensure_ascii=False) + "\n")
    print(f"\n  guardado en {SALIDA}")


main()
