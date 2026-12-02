"""Diagnostico de la fase C de VEA: por que no devolvio ids.

ISearch filtra por `price/{lo}:{hi}`. Se prueba:
  1. Que devuelve una sonda de total (count=1) en un tramo.
  2. Si `resources` viene igual en ISearch o hay que leer recordsFiltered.
  3. Que pasa con un tramo directo.
"""
import json
import sys
import urllib.parse
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE / "utils"))
from http_rapido import Sesion  # noqa: E402

CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
SC = CFG["vea_salesChannel"]
REGION = CFG["vea_regionId"]
SEG = CFG["vea_segment_cookie"]
H = {"User-Agent": "Mozilla/5.0", "Cookie": f"vtex_segment={SEG}"}
IS_PATH = "/api/io/_v/api/intelligent-search/product_search/"


def url_is(price_path=None, page=1, count=100):
    u = IS_PATH
    if price_path:
        u += f"price/{price_path}"
    q = {"query": "", "count": count, "page": page, "hideUnavailableItems": "true",
         "sc": SC, "regionId": REGION}
    return u + "?" + urllib.parse.urlencode(q)


if __name__ == "__main__":
    ses = Sesion("www.vea.com.ar", headers=H, timeout=45)
    try:
        print("--- sin price_path ---")
        _, st, cab = ses._pedir(url_is(None, 1, 1))
        print(f"  status={st} resources={cab.get('resources')}")
        d = ses.json(url_is(None, 1, 1))
        print(f"  recordsFiltered={d.get('recordsFiltered') if d else None}")

        print("--- con price_path 0.01:500 ---")
        _, st, cab = ses._pedir(url_is("0.01:500", 1, 1))
        print(f"  status={st} resources={cab.get('resources')}")
        d = ses.json(url_is("0.01:500", 1, 1))
        print(f"  recordsFiltered={d.get('recordsFiltered') if d else None}")
        print(f"  total() del modulo = {ses.total(url_is('0.01:500', 1, 1))}")

        print("--- con price_path 5000:10000 ---")
        d = ses.json(url_is("5000:10000", 1, 5))
        print(f"  recordsFiltered={d.get('recordsFiltered') if d else None}")
        if d:
            print(f"  productos en pagina: {len(d.get('products', []))}")
    finally:
        ses.cerrar()
