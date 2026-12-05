"""Sonda 65: guardar las senales de stock para la revision manual.

Hace las dos consultas (API IsAvailable + carrito) sobre todo el catalogo de
Carrefour y deja `db/senales_stock.json` con las tres senales por EAN, para que
`generar_revision.py` arme la pagina de revision.

No abre fichas (es lento): el campo `ficha` queda en null y la pagina lo muestra
como "sin verificar".
"""
import json
import threading
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"
SALIDA = Path(r"D:\Escritorio\MARKETMAX\db\senales_stock.json")


def pedir(ruta, metodo="GET", cuerpo=None, timeout=120):
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:  # noqa: BLE001
        return 0, ""


filas = [json.loads(l) for l in
         open(r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl",
              encoding="utf-8")]
print(f"productos: {len(filas)}")

print("[1/2] API (IsAvailable)...")
api, lock, cola = {}, threading.Lock(), list(filas)


def trab():
    while True:
        with lock:
            if not cola:
                return
            f = cola.pop(0)
        st, b = pedir(f"/api/catalog_system/pub/products/search"
                      f"?fq=alternateIds_Ean:{f.get('ean')}&sc=1")
        if st not in (200, 206) or not b:
            continue
        try:
            d = json.loads(b)
        except ValueError:
            continue
        for p in d:
            for it in p.get("items") or []:
                for s in it.get("sellers") or []:
                    if str(s.get("sellerId")) != "1":
                        continue
                    co = s.get("commertialOffer") or {}
                    with lock:
                        api[f["ean"]] = bool(co.get("IsAvailable"))
                    break


hs = [threading.Thread(target=trab) for _ in range(16)]
[h.start() for h in hs]
[h.join() for h in hs]
print(f"      {len(api)} con dato")

print("[2/2] carrito...")
car = {}
for i in range(0, len(filas), 300):
    lote = filas[i:i + 300]
    st, b = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        continue
    o = json.loads(b)["orderFormId"]
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST",
                    json.dumps({"orderItems": [
                        {"id": f["sku"], "quantity": 50, "seller": "1"}
                        for f in lote if f.get("sku")]}))
    if st2 != 200:
        continue
    try:
        for it in json.loads(b2).get("items") or []:
            car[str(it.get("id"))] = it.get("quantity") or 0
    except ValueError:
        pass
print(f"      {len(car)} lineas")

items = []
for f in filas:
    ean = f.get("ean")
    if ean not in api:
        continue
    items.append({
        "ean": ean,
        "name": f.get("name"),
        "link": f.get("link"),
        "price": f.get("price"),
        "discount": f.get("discount"),
        "api": api[ean],
        "carrito": car.get(str(f.get("sku")), 0),
        "ficha": None,
    })

SALIDA.parent.mkdir(parents=True, exist_ok=True)
SALIDA.write_text(json.dumps({
    "fecha": datetime.now().isoformat(timespec="seconds"),
    "total": len(items),
    "con_ficha_verificada": 0,
    "items": items,
}, ensure_ascii=False), encoding="utf-8")

grupos = {}
for s in items:
    ca = s["carrito"] > 0
    clave = f"api_{'si' if s['api'] else 'no'}_car_{'si' if ca else 'no'}"
    grupos[clave] = grupos.get(clave, 0) + 1
print(f"\n[OK] {len(items)} productos -> {SALIDA.name}")
for k, v in sorted(grupos.items()):
    print(f"     {k:<18} {v:>6}")
