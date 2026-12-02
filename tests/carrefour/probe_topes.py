"""Carrefour, paso 9: limites de paginacion y tamano de lote.

En Jumbo el tope eran 2550 productos por consulta y el header `resources`
seguia informando el total real aunque ya hubiera pasado el tope (por eso el
primer intento perdi­o la mitad). En Carrefour hay que medirlo, no suponerlo.

Se prueba:
  1. _from creciente sobre una categoria grande, buscando el primer 400
  2. si ese tope depende del total de la categoria
  3. cuantos productos por pagina acepta (_to)
"""
import base64
import json
import sys
import urllib.parse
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
TREE = "/api/catalog_system/pub/category/tree/3"
SESION = Path(__file__).resolve().parent / "carrefour_sesion.json"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhODk5"
             "=")


def segmento(region_id):
    return base64.b64encode(json.dumps({
        "channel": "1", "regionId": region_id, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()


def url(fqs=(), desde=0, hasta=49, sc=1):
    p = [f"_from={desde}", f"_to={hasta}", f"sc={sc}"]
    p += ["fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs]
    return CS + "?" + "&".join(p)


if __name__ == "__main__":
    cookies = {c["name"]: c["value"]
               for c in json.loads(SESION.read_text(encoding="utf-8"))["cookies"]}
    H = {"User-Agent": UA, "Accept": "application/json",
         "Cookie": f"vtex_session={cookies['vtex_session']}; vtex_segment={segmento(REGION_MZ)}"}
    ses = Sesion(HOST, headers=H, timeout=45)
    try:
        arbol = ses.json(TREE) or []
        print("=== categorias de nivel 1 (con stock) ===")
        cats = []
        for n in arbol:
            cid, nombre = n.get("id"), n.get("name")
            if not cid:
                continue
            t = ses.total(url([f"C:{cid}", "P:[1 TO 99999999]"], 0, 4))
            cats.append((cid, nombre, t))
            print(f"  id={str(cid):<8} {str(nombre)[:34]:34} con_stock={t}")

        cats.sort(key=lambda x: -x[2])
        cid, nombre, total = cats[0]
        print(f"\n=== tope de _from en la categoria mas grande: {nombre} ({total}) ===")

        def responde(desde):
            d = ses.json(url([f"C:{cid}", "P:[1 TO 99999999]"], desde, desde + 49))
            return d is not None and len(d) > 0

        lo, hi = 0, 20000
        while hi - lo > 50:
            mid = lo + (hi - lo) // 2
            mid -= mid % 50
            if responde(mid):
                lo = mid
            else:
                hi = mid
        print(f"  ultimo _from OK = {lo} (cubre {lo + 50} productos)")
        print(f"  primero que falla = {hi}")
        print(f"  header resources en _from=hi: {ses.total(url([f'C:{cid}', 'P:[1 TO 99999999]'], hi, hi + 4))}")

        print("\n=== tamano de pagina (_to) ===")
        for hasta in (49, 99, 199, 499):
            d = ses.json(url([f"C:{cid}", "P:[1 TO 99999999]"], 0, hasta))
            n = len(d) if d is not None else None
            print(f"  _to={hasta:<4} -> productos={n}")
    finally:
        ses.cerrar()
