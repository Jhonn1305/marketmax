"""Sonda 13: el stock REAL es por logistica, no por producto.

Lo medido:
  - la ficha dice "hasta 12 unidades"
  - el carrito acepta hasta 33 (pido 999 -> guarda 33)
  - pero el usuario vio "sin stock" en el carrito

Eso significa que el stock depende de COMO se entrega (retiro en sucursal vs
envio a domicilio) y de CUAL sucursal. La simulacion sin elegir entrega usa un
stock generico.

Se prueba la simulacion con cada una de las 9 sucursales de Mendoza, y con
logistica explicita. DONDE diga 0, ahi esta el "sin stock" que ve el cliente.
"""
import json

import http.client
import base64

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HOST = "www.carrefour.com.ar"
SKU = "52054"


def pedir(ruta, metodo="GET", cuerpo=None):
    h = {"User-Agent": UA, "Accept": "application/json",
         "Content-Type": "application/json"}
    c = http.client.HTTPSConnection(HOST, timeout=45)
    c.request(metodo, ruta, body=cuerpo, headers=h)
    r = c.getresponse()
    b = r.read().decode("utf-8", "replace")
    st = r.status
    c.close()
    return st, b


def sim(items, extra=None, etq=""):
    cuerpo = {"items": items, "country": "ARG", "postalCode": "5501"}
    if extra:
        cuerpo.update(extra)
    st, b = pedir("/api/checkout/pub/orderForms/simulation?sc=1",
                  "POST", json.dumps(cuerpo))
    if st != 200:
        return f"HTTP {st}", None
    try:
        return None, json.loads(b)
    except ValueError:
        return "no parsea", None


# ---- 1) cuanto stock hay de verdad ----
print("=" * 78)
print("1) STOCK MAXIMO REAL (pidiendo de a poco)")
print("=" * 78)
for n in (1, 12, 33, 34, 50, 100):
    err, d = sim([{"id": SKU, "quantity": n, "seller": "1"}])
    if err:
        print(f"  pedir {n:>3}: {err}")
        continue
    it = (d.get("items") or [{}])[0]
    print(f"  pedir {n:>3} -> guardada={it.get('quantity'):>3} "
          f"availability={it.get('availability')}")

# ---- 2) precio y stock por sucursal ----
print("\n" + "=" * 78)
print("2) POR SUCURSAL (cada una sola como regionId)")
print("=" * 78)
st, b = pedir("/api/checkout/pub/regions?country=ARG&postalCode=5501")
rid = json.loads(b)[0]["id"]
dec = base64.b64decode(rid + "==").decode()
sucs = dec.split("#")[-1].split(";") if "#" in dec else []
print(f"sucursales: {len(sucs)}")
for suc in sucs:
    # regionId de una sola sucursal
    enc = base64.b64encode(("SW#" + suc).encode()).decode().rstrip("=")
    err, d = sim([{"id": SKU, "quantity": 100, "seller": "1"}],
                 extra={"geoCoordinates": None} if False else None)
    # la simulacion no toma regionId: se usa el endpoint de catalogo
    ruta = ("/api/catalog_system/pub/products/search?"
            f"fq=alternateIds_Ean:7613287529497&sc=1&regionId="
            + __import__("urllib.parse").quote(enc, safe=""))
    st2, b2 = pedir(ruta)
    pr = qty = av = None
    if st2 == 200:
        try:
            dd = json.loads(b2)
            for it in dd[0]["items"]:
                for sl in it["sellers"]:
                    if str(sl.get("sellerId")) != "1":
                        continue
                    co = sl["commertialOffer"]
                    pr, qty, av = co.get("Price"), co.get("AvailableQuantity"), co.get("IsAvailable")
                    break
                break
        except Exception:
            pass
    print(f"  {suc:<20} Price={str(pr):>9} IsAvailable={str(av):>5} Cantidad={qty}")

# ---- 3) con cuenta de 0 stock ----
print("\n" + "=" * 78)
print("3) QUE DEVUELVE CUANDO DE VERDAD NO HAY STOCK")
print("=" * 78)
# un SKU que sepamos agotado: se busca en el catalogo uno con IsAvailable=False
st, b = pedir("/api/catalog_system/pub/products/search?"
              "fq=C:10&sc=1&_from=0&_to=49")
d = json.loads(b) if b else []
agotado = None
for p in d:
    for it in p.get("items") or []:
        for sl in it.get("sellers") or []:
            if str(sl.get("sellerId")) != "1":
                continue
            co = sl["commertialOffer"]
            if co.get("IsAvailable") is False:
                agotado = (p.get("productName"), it.get("itemId"), co.get("Price"))
                break
        if agotado:
            break
    if agotado:
        break
print(f"  producto agotado segun el catalogo: {agotado}")
if agotado:
    err, dd = sim([{"id": agotado[1], "quantity": 1, "seller": "1"}])
    if dd:
        it = (dd.get("items") or [{}])[0]
        print(f"  el carrito dice: availability={it.get('availability')} "
              f"price={it.get('price')} quantity={it.get('quantity')}")
        for m in (dd.get("messages") or [])[:4]:
            print(f"     {m.get('code')}: {str(m.get('text'))[:90]}")
