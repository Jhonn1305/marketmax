"""Carrefour, paso 12: descuentos via /_v/search-promotions.

La doc vieja dice "mismo tema con promociones que Jumbo (POST dio 400)". Pero
el 400 de Jumbo se debia a un detalle que despues se encontro: hace falta el
SELLER correcto y el cuerpo bien armado. Carrefour es distinto: los productos
vienen con sellerId=1 (CARREFOUR) y la region tiene muchos sellers (las
sucursales: carrefourar0029 = Hiper Mendoza Azul, etc.).

Se prueba:
  1. POST con seller=1 y seller=<sucursal>, varios lotes
  2. que devuelve (grupos generic/sgc/prime como Jumbo?)
  3. si hace falta curl_cffi o alcanza urllib
  4. el ListPrice del catalogo: NO es promo, es precio "tachado" de oferta.
     Hay que decidir si el descuento de Carrefour sale de ListPrice o del
     endpoint de promociones.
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
CS = "/api/catalog_system/pub/products/search"
PROMOS = "/_v/search-promotions"
SESION = Path(__file__).resolve().parent / "carrefour_sesion.json"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")


def segmento(region_id):
    return base64.b64encode(json.dumps({
        "channel": "1", "regionId": region_id, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()


def post(ruta, cuerpo, headers, con_curl=False):
    url = f"https://{HOST}{ruta}"
    if con_curl:
        try:
            from curl_cffi import requests as cffi
            r = cffi.post(url, json=cuerpo, headers=headers,
                          impersonate="chrome", timeout=60)
            return r.status_code, r.text
        except Exception as e:
            return None, f"{type(e).__name__}: {e}"
    req = urllib.request.Request(
        url, data=json.dumps(cuerpo).encode(),
        headers={**headers, "Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


if __name__ == "__main__":
    cookies = {c["name"]: c["value"]
               for c in json.loads(SESION.read_text(encoding="utf-8"))["cookies"]}
    H = {"User-Agent": UA, "Accept": "*/*",
         "Referer": "https://www.carrefour.com.ar/",
         "Origin": "https://www.carrefour.com.ar",
         "Cookie": f"vtex_session={cookies['vtex_session']}; "
                   f"vtex_segment={segmento(REGION_MZ)}"}

    # Sacar SKUs reales (itemId) del catalogo
    ses = Sesion(HOST, headers=H, timeout=45)
    try:
        d = ses.json(f"{CS}?sc=1&_from=0&_to=49&fq="
                     + urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
    finally:
        ses.cerrar()

    skus = []
    for p in d or []:
        for item in p.get("items") or []:
            if item.get("itemId"):
                skus.append(str(item["itemId"]))
    skus = list(dict.fromkeys(skus))
    print(f"{len(skus)} SKUs de muestra: {skus[:6]}\n")

    sellers = ["1", "carrefourar0029", "carrefourar0899", "carrefour"]
    for seller in sellers:
        for metodo in ("urllib", "curl_cffi"):
            st, txt = post(PROMOS, {"seller": seller, "skus": skus}, H,
                           con_curl=(metodo == "curl_cffi"))
            corto = (txt or "")[:110].replace("\n", " ")
            print(f"  seller={seller:18} {metodo:10} HTTP {st} {len(txt or ''):>7} B  {corto}")
        print()

    print("=== si alguno anduvo, que trae ===")
    st, txt = post(PROMOS, {"seller": "1", "skus": skus}, H)
    if st == 200 and txt:
        try:
            datos = json.loads(txt)
            print(f"  claves: {list(datos.keys())}")
            grupos = datos.get("promotions") or {}
            for nombre, g in grupos.items():
                pr = (g or {}).get("promotions") or {}
                print(f"    {nombre:14} {len(pr)} con promo")
                for sku, info in list(pr.items())[:3]:
                    print(f"      {sku}: {json.dumps(info, ensure_ascii=False)[:200]}")
        except ValueError:
            print(f"  no es JSON: {txt[:200]}")

    print("\n=== ListPrice como fuente de descuento ===")
    print("  (en el catalogo, ListPrice > Price = precio tachado)")
    ses = Sesion(HOST, headers=H, timeout=45)
    try:
        d = ses.json(f"{CS}?sc=1&_from=0&_to=49&fq="
                     + urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
    finally:
        ses.cerrar()
    n_lista = 0
    for p in d or []:
        for item in p.get("items") or []:
            for s in item.get("sellers") or []:
                co = s.get("commertialOffer") or {}
                pr, lp = co.get("Price"), co.get("ListPrice")
                if pr and lp and lp > pr:
                    n_lista += 1
    print(f"  de {len(d or [])} productos, {n_lista} tienen ListPrice > Price")
