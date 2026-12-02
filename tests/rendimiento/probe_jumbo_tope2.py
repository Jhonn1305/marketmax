"""Jumbo: frontera exacta del tope de _from, con varias categorias.

El tope parece estar entre 2550 y 2600. Se prueba en Almacen y en otra
categoria grande, porque el limite podria depender del total.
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


def anda(ses, fqs, desde):
    d = ses.json(url(fqs, desde, desde + 49))
    return d is not None and len(d) > 0


if __name__ == "__main__":
    ses = Sesion("www.jumbo.com.ar", headers=H, timeout=60)
    try:
        for cid, nombre in [(1, "Almacen"), (16, "Hogar y textil"), (465, "Tiempo Libre")]:
            fqs = [f"C:{cid}", "P:[1 TO 99999999]"]
            t = ses.total(url(fqs, 0, 4))
            lo, hi = 0, 10000
            # buscar el primer _from que falla
            while hi - lo > 50:
                mid = lo + (hi - lo) // 2
                mid -= mid % 50
                if anda(ses, fqs, mid):
                    lo = mid
                else:
                    hi = mid
            print(f"  {nombre:16} total={t:<6} ultimo _from OK={lo} (cubre {lo + 50} productos)"
                  f" | primero que falla={hi}")
    finally:
        ses.cerrar()
