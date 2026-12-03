"""Sonda 3: buscar 1887.3 y 654.75 en los endpoints de PRECIOS POR SUCURSAL.

La API del catalogo devuelve Price=3465 para el Nestle. Pero guardamos 1887.3.
Carrefour tiene 9 sucursales en Mendoza y el precio puede variar por sucursal
(como en Carrefour Francia). Se prueba:
  - la API de simulación de carrito (da el precio real de la sucursal elegida)
  - el catalogo con cada sucursal en el segmento
  - el endpoint de "pickup points"
"""
import base64
import json
import urllib.parse

import http.client

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HOST = "www.carrefour.com.ar"
EAN = "7613287529497"
PID = "679742"
SKU = "52054"
BUSCADOS = (1887.3, 654.75)


def pid_si(p):
    return f"PID {p.get('productId')}:"


def pedir(ruta, metodo="GET", cuerpo=None, cab=None):
    h = {"User-Agent": UA, "Accept": "application/json",
         "Content-Type": "application/json"}
    if cab:
        h.update(cab)
    try:
        c = http.client.HTTPSConnection(HOST, timeout=45)
        c.request(metodo, ruta, body=cuerpo, headers=h)
        r = c.getresponse()
        b = r.read().decode("utf-8", "replace")
        st = r.status
        ck = [v for k, v in r.getheaders() if k.lower() == "set-cookie"]
        c.close()
        return st, b, ck
    except Exception as e:
        return 0, str(e), []


def buscar_en(body):
    hits = []
    for n in BUSCADOS:
        if str(n) in body:
            i = body.find(str(n))
            hits.append((n, body[max(0, i - 160):i + 80]))
    return hits


# 1) region -> sucursales
st, b, _ = pedir("/api/checkout/pub/regions?country=ARG&postalCode=5501")
rid = None
sucursales = []
try:
    rid = json.loads(b)[0]["id"]
    dec = base64.b64decode(rid + "==").decode("utf-8", "replace")
    if "#" in dec:
        sucursales = [x for x in dec.split("#")[-1].split(";") if x]
except Exception:
    pass
print(f"sucursales en Mendoza: {len(sucursales)}")
for s in sucursales:
    print("   ", s)

print("\n" + "=" * 78)
print("1) SIMULACION DE CARRITO (precio real de la sucursal)")
print("=" * 78)
# el checkout de VTEX permite agregar al carrito y ver el precio
st, b, ck = pedir(
    "/api/checkout/pub/orderForms/simulation?sc=1",
    metodo="POST",
    cuerpo=json.dumps({"items": [{"id": SKU, "quantity": 1,
                                  "seller": "1"}],
                       "country": "ARG", "postalCode": "5501"}),
)
print(f"  HTTP {st} ({len(b)} bytes)")
if st == 200:
    try:
        d = json.loads(b)
        for it in d.get("items", []):
            pr = it.get("price")
            lp = it.get("listPrice")
            sp = it.get("sellingPrice")
            print(f"    item {it.get('id')}: price={pr} listPrice={lp} "
                  f"sellingPrice={sp} quantity={it.get('quantity')}")
    except Exception as e:
        print("   no parsea:", e)
    hs = buscar_en(b)
    if hs:
        print("  >>> aparece el numero buscado en la simulacion")
        for n, ctx in hs:
            print(f"     {n}: ...{ctx}...")

print("\n" + "=" * 78)
print("2) PRECIO POR SUCURSAL (catalogo con cada sucursal en el segmento)")
print("=" * 78)
Q = urllib.parse.quote(f"alternateIds_Ean:{EAN}")
for suc in sucursales[:9]:
    seg = base64.b64encode(f"SW#{suc}".encode()).decode().rstrip("=")
    ruta = (f"/api/catalog_system/pub/products/search?fq={Q}&sc=1"
            f"&regionId=" + urllib.parse.quote(seg, safe=""))
    st, b, _ = pedir(ruta)
    pr = lp = None
    if st == 200:
        try:
            d = json.loads(b)
            for it in d[0]["items"]:
                for sl in it["sellers"]:
                    if str(sl.get("sellerId")) != "1":
                        continue
                    co = sl["commertialOffer"]
                    pr, lp = co.get("Price"), co.get("ListPrice")
                    break
                break
        except Exception:
            pass
    marca = ""
    if pr and any(abs(pr - n) < 0.01 for n in BUSCADOS):
        marca = "  <<<<<< ES EL PRECIO QUE GUARDAMOS"
    print(f"  {suc:<20} Price={pr} ListPrice={lp}{marca}")

print("\n" + "=" * 78)
print("3) EL NUMERO EN CUALQUIER RESPUESTA DE ESOS PEDIDOS")
print("=" * 78)
# ultimo barrido: el buscador de la web (intelligent search) con cada termino
for term in ("nestle chocolate mani 90", "nestle chocolate con mani 90 grs"):
    q = urllib.parse.quote(term)
    st, b, _ = pedir(f"/api/io/_v/api/intelligent-search/product_search?query={q}&count=10")
    if st == 200:
        try:
            d = json.loads(b)
            for p in d.get("products", [])[:6]:
                if str(p.get("productId")) == PID or EAN in json.dumps(p):
                    # buscar el precio dentro del producto
                    txt = json.dumps(p)
                    import re
                    for m in list(re.finditer(r'"(?:Price|price|lowPrice|highPrice|listPrice)"\s*:\s*([\d.]+)', txt))[:6]:
                        print(f"   {pid_si(p)} {m.group(0)}")
        except Exception as e:
            print("  no parsea:", e)


def pid_si(p):
    return f"PID {p.get('productId')}:"
