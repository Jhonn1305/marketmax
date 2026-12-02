"""Carrefour, paso 24: las 2 discrepancias API vs web. Hay que entenderlas.

Banana:  api=3599  web=2299
Pure:    api=990   web=1200

Sospechas:
  a) mi segmento de Mendoza esta MAL armado y la API responde con otro precio.
     En el paso 6 se vio que sin region la banana estaba en 2299 y con region
     en 3599... o al reves. Hay que repetir la prueba mirando ESTOS productos.
  b) el JSON-LD de la pagina trae el precio de OTRA sucursal (la que la pagina
     tiene seleccionada), y la pagina esta en Buenos Aires.
  c) el precio por kilo vs por unidad (banana es x kg).

Se prueban las 4 combinaciones (con/sin region x con/sin sesion) para el MISMO
producto y se compara contra la web.
"""
import base64
import json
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
SESION = Path(__file__).resolve().parent / "carrefour_sesion.json"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")
REGION_BA = "U1cjY2FycmVmb3VyYXIwMDAyO2NhcnJlZm91cmFyMDg5OQ=="
CS = "/api/catalog_system/pub/products/search"
OBJETIVOS = {"7790742363107": "Leche Serenisima (control)",
             "2508844000005": "Banana",
             "7790272001029": "Pure de tomate"}


def segmento(region_id):
    return base64.b64encode(json.dumps({
        "channel": "1", "regionId": region_id, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()


def buscar(ean, headers_extra, etiqueta):
    """Busca por EAN en el catalogo y devuelve precio/list/listadoporKg."""
    H = {"User-Agent": UA, "Accept": "application/json"}
    H.update(headers_extra)
    ruta = (f"{CS}?sc=1&_from=0&_to=4&fq="
            + urllib.parse.quote(f"alternateIds_Ean:{ean}", safe=":[]"))
    try:
        with urllib.request.urlopen(urllib.request.Request(
                f"https://{HOST}{ruta}", headers=H), timeout=45) as r:
            d = json.loads(r.read())
    except Exception as e:
        print(f"  {etiqueta:34} error {type(e).__name__}")
        return None
    if not d:
        print(f"  {etiqueta:34} (no encontrado por EAN)")
        return None
    p = d[0]
    item = (p.get("items") or [{}])[0]
    s = (item.get("sellers") or [{}])[0]
    co = s.get("commertialOffer") or {}
    return {"nombre": p.get("productName"), "price": co.get("Price"),
            "list": co.get("ListPrice"), "unit": (co.get("Price") and
            p.get("items", [{}])[0].get("unitMultiplier"))}


if __name__ == "__main__":
    cookies = {c["name"]: c["value"]
               for c in json.loads(SESION.read_text(encoding="utf-8"))["cookies"]}
    combinaciones = [
        ("sin cookie, sin region", {}),
        ("sin cookie, region MZA", {"Cookie": f"vtex_segment={segmento(REGION_MZ)}"}),
        ("con sesion, region MZA",
         {"Cookie": f"vtex_session={cookies['vtex_session']}; "
                    f"vtex_segment={segmento(REGION_MZ)}"}),
        ("con sesion, region BA",
         {"Cookie": f"vtex_session={cookies['vtex_session']}; "
                    f"vtex_segment={segmento(REGION_BA)}"}),
    ]

    for ean, nombre in OBJETIVOS.items():
        print(f"\n=== {nombre} (EAN {ean}) ===")
        for etiqueta, extra in combinaciones:
            r = buscar(ean, extra, etiqueta)
            if r:
                print(f"  {etiqueta:34} price={r['price']:<10} list={r['list']:<10} "
                      f"unitMult={r['unit']}")
