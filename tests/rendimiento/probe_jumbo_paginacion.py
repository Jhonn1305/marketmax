"""Jumbo: hasta donde se puede paginar REALMENTE en una categoria grande.

Ojo: el header `resources` sigue diciendo 4750 aunque el _from sea enorme. O
sea que el total NO sirve para decidir cuantas paginas pedir. Hay que tantear:
para cada _from, ver si devuelve productos y si son NUEVOS o repetidos.
"""
import base64
import json
import sys
import urllib.parse
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE / "utils"))
from http_rapido import Sesion  # noqa: E402

SES = json.loads((BASE / "JUMBO" / "jumbo_session.json").read_text(encoding="utf-8"))
VTEX = next(c["value"] for c in SES["cookies"] if c["name"] == "vtex_session")
SEG = base64.b64encode(json.dumps({
    "channel": "32", "regionId": "U1cjanVtYm9hcmdlbnRpbmFqNTIyMm1lbmRvemE=",
    "currencyCode": "ARS", "countryCode": "ARG"}).encode()).decode()
H = {"User-Agent": "Mozilla/5.0", "Cookie": f"vtex_session={VTEX}; vtex_segment={SEG}"}
S = "/api/catalog_system/pub/products/search"


def url(fqs, d, h):
    qs = "&".join("fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs)
    return f"{S}?{qs}&sc=32&_from={d}&_to={h}"


if __name__ == "__main__":
    ses = Sesion("www.jumbo.com.ar", headers=H, timeout=60)
    try:
        todos = set()
        print("--- Almacen C:1, recorriendo de 50 en 50 ---")
        for desde in range(0, 5000, 50):
            d = ses.json(url(["C:1", "P:[1 TO 99999999]"], desde, desde + 49))
            if d is None:
                print(f"  _from={desde}: FALLO (None)")
                break
            nuevos = sum(1 for p in d if p["productId"] not in todos)
            for p in d:
                todos.add(p["productId"])
            if desde % 500 == 0 or len(d) < 50 or nuevos == 0:
                print(f"  _from={desde:<5} items={len(d):<3} nuevos={nuevos:<3} acum={len(todos)}")
            if len(d) < 50:
                break
        print(f"  TOTAL unicos: {len(todos)}")
    finally:
        ses.cerrar()
