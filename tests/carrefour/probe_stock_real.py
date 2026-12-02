"""Carrefour, paso 7: el stock real. La region cambia PRECIO, pero la cantidad
sigue en 99999. Hay que averiguar de donde sale el stock de verdad.

Pistas:
  - los `sellers` del producto siguen siendo sellerId=1 (CARREFOUR), no la
    sucursal (carrefourar0029). O sea que el catalogo NO devuelve la sucursal.
  - en la web, el stock se ve con "Agregar al carrito" o en la ficha.
  - VTEX tiene una simulacion del carrito que SI dice la cantidad real:
      /api/checkout/pub/orderForms/simulation
    Es la misma que usa la web para "disponibilidad de entrega".

Se prueba:
  1. simulation con el segmento de Mendoza, para ver si da cantidad real
  2. si `sc` cambia algo del stock
  3. la ficha del producto (HTML) por si trae JSON-LD con availability
"""
import base64
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "utils"))
from http_rapido import Sesion  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
CS = "/api/catalog_system/pub/products/search"
SESION = Path(__file__).resolve().parent / "carrefour_sesion.json"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")


def segmento(region_id):
    return base64.b64encode(json.dumps({
        "channel": "1", "regionId": region_id, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public",
    }).encode()).decode()


def post_json(host, ruta, cuerpo, headers):
    req = urllib.request.Request(
        f"https://{host}{ruta}", data=json.dumps(cuerpo).encode(),
        headers={**headers, "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300].decode("utf-8", "replace")
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


if __name__ == "__main__":
    cookies = {c["name"]: c["value"]
               for c in json.loads(SESION.read_text(encoding="utf-8"))["cookies"]}
    seg = segmento(REGION_MZ)
    H = {"User-Agent": UA, "Accept": "application/json",
         "Cookie": f"vtex_session={cookies['vtex_session']}; vtex_segment={seg}"}

    # Tomar algunos productos: unos con stock y otros sin
    ses = Sesion(HOST, headers=H, timeout=45)
    try:
        d = ses.json(f"{CS}?sc=1&_from=0&_to=49&fq=" +
                     urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
    finally:
        ses.cerrar()

    con_stock, sin_stock = [], []
    for p in d or []:
        for item in p.get("items") or []:
            for s in item.get("sellers") or []:
                co = s.get("commertialOffer") or {}
                reg = (item.get("itemId"), s.get("sellerId"), co.get("IsAvailable"),
                       co.get("AvailableQuantity"), p.get("productName"))
                (con_stock if co.get("IsAvailable") else sin_stock).append(reg)

    muestra = con_stock[:3] + sin_stock[:2]
    print(f"=== muestra: {len(con_stock)} con stock, {len(sin_stock)} sin stock ===")
    for it, sel, disp, qty, nom in muestra:
        print(f"  item={it} seller={sel} disp={disp} qty={qty}  {str(nom)[:44]}")

    print("\n=== 1. simulation del carrito (stock real) ===")
    for it, sel, disp, qty, nom in muestra:
        cuerpo = {"items": [{"id": it, "quantity": 1, "seller": str(sel)}],
                  "country": "ARG", "postalCode": "5501"}
        st, r = post_json(HOST, "/api/checkout/pub/orderForms/simulation", cuerpo, H)
        if isinstance(r, dict):
            items = r.get("items") or []
            log = (r.get("logisticsInfo") or [{}])
            lineas = [f"nombre={i.get('name','')[:28]} cantidad={i.get('quantity')} "
                      f"precio={i.get('price')}" for i in items]
            print(f"  item={it} -> HTTP {st} {lineas or 'carrito vacio'}")
            if log:
                for l in log[:1]:
                    sla = (l.get("slas") or [])
                    print(f"      sla={[x.get('name') for x in sla][:3]}")
        else:
            print(f"  item={it} -> HTTP {st} {str(r)[:160]}")

    print("\n=== 2. la ficha del producto (HTML) ===")
    d2 = d[0] if d else None
    if d2 and d2.get("link"):
        req = urllib.request.Request(d2["link"], headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                html = r.read().decode("utf-8", "replace")
            print(f"  {d2['link'][:80]} -> {len(html)} bytes")
            for m in re.finditer(r'"availability"\s*:\s*"([^"]+)"', html):
                print(f"    availability: {m.group(1)}")
            for m in list(re.finditer(r'"inventoryLevel"\s*:\s*"?(\d+)"?', html))[:5]:
                print(f"    inventoryLevel: {m.group(1)}")
        except Exception as e:
            print(f"  error: {type(e).__name__} {e}")
