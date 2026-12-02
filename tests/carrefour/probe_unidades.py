"""Carrefour, paso 8: LAS UNIDADES DEL PRECIO. Critico.

El endpoint del catalogo devuelve Price=1970.0 y el de simulation devuelve
precio=197000 para la MISMA leche. Uno esta en pesos y el otro en centavos.
Si se mezclan, la comparacion se rompe (un producto aparece $100 veces mas
caro).

Hay tres fuentes para el mismo dato:
  a) catalog_system:  Price / ListPrice
  b) simulation:      price (centavos)
  c) HTML de la ficha: JSON-LD con "price"

Se comparan las tres y se decide cual es la verdad. El valor bueno es el que
coincide con lo que se ve en la web.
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
        "channelPrivacy": "public"}).encode()).decode()


def post_json(ruta, cuerpo, headers):
    req = urllib.request.Request(
        f"https://{HOST}{ruta}", data=json.dumps(cuerpo).encode(),
        headers={**headers, "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:200].decode("utf-8", "replace")


if __name__ == "__main__":
    cookies = {c["name"]: c["value"]
               for c in json.loads(SESION.read_text(encoding="utf-8"))["cookies"]}
    H = {"User-Agent": UA, "Accept": "application/json",
         "Cookie": f"vtex_session={cookies['vtex_session']}; vtex_segment={segmento(REGION_MZ)}"}

    ses = Sesion(HOST, headers=H, timeout=45)
    try:
        d = ses.json(f"{CS}?sc=1&_from=0&_to=9&fq=" +
                     urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
    finally:
        ses.cerrar()

    print(f"{'producto':34} {'cat.Price':>11} {'cat.List':>10} {'sim.price':>12} {'sim/100':>10} {'JSON-LD':>10}")
    print("-" * 95)
    for p in (d or [])[:6]:
        item = (p.get("items") or [{}])[0]
        s = (item.get("sellers") or [{}])[0]
        co = s.get("commertialOffer") or {}
        precio_cat = co.get("Price")
        lista_cat = co.get("ListPrice")

        st, r = post_json("/api/checkout/pub/orderForms/simulation",
                          {"items": [{"id": item.get("itemId"), "quantity": 1,
                                      "seller": str(s.get("sellerId"))}],
                           "country": "ARG", "postalCode": "5501"}, H)
        sim = None
        if isinstance(r, dict) and r.get("items"):
            sim = r["items"][0].get("price")

        # JSON-LD de la ficha
        jsonld = None
        link = p.get("link")
        if link:
            try:
                req = urllib.request.Request(link, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=45) as rr:
                    html = rr.read().decode("utf-8", "replace")
                m = re.search(r'"@type"\s*:\s*"Product".{0,1200}?"price"\s*:\s*"?([\d.]+)"?',
                              html, re.S)
                if m:
                    jsonld = m.group(1)
            except Exception:
                pass

        print(f"{str(p.get('productName'))[:34]:34} {str(precio_cat):>11} {str(lista_cat):>10} "
              f"{str(sim):>12} {str(round(sim / 100, 2) if sim else None):>10} {str(jsonld):>10}")
