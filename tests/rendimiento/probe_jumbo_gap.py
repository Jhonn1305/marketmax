"""Por que Jumbo trae 11770 productos si espera 20196?

447 paginas x 50 = 22350 capacidad, esperado 20196, obtenido 11770.
Se analiza:
  1. cuantas paginas vinieron vacias o cortas
  2. si el total por consulta se respeta (paginas del plan vs total)
  3. duplicados de EAN entre consultas
"""
import base64
import json
import re
import sys
import urllib.parse
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE / "utils"))
from http_rapido import Sesion, pedir_varios  # noqa: E402

SES = json.loads((BASE / "JUMBO" / "jumbo_session.json").read_text(encoding="utf-8"))
VTEX = next(c["value"] for c in SES["cookies"] if c["name"] == "vtex_session")
SEG = base64.b64encode(json.dumps({
    "channel": "32", "regionId": "U1cjanVtYm9hcmdlbnRpbmFqNTIyMm1lbmRvemE=",
    "currencyCode": "ARS", "countryCode": "ARG"}).encode()).decode()
H = {"User-Agent": "Mozilla/5.0", "Cookie": f"vtex_session={VTEX}; vtex_segment={SEG}"}
S = "/api/catalog_system/pub/products/search"


def url(fqs, d=0, h=49):
    qs = "&".join("fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs)
    return f"{S}?{qs}&sc=32&_from={d}&_to={h}"


if __name__ == "__main__":
    ses = Sesion("www.jumbo.com.ar", headers=H, timeout=60)
    try:
        print("--- Almacen (C:1) con stock: paginacion real ---")
        t = ses.total(url(["C:1", "P:[1 TO 99999999]"], 0, 4))
        print(f"  total = {t}")
        print(f"  paginas segun mi plan (tope 2000) = {min(t, 2000) // 50}")

        # probar si _from puede pasar de 2000 con OTRO filtro
        for desde in (2000, 2050, 2100):
            print(f"  _from={desde} -> status {ses.total(url(['C:1','P:[1 TO 99999999]'], desde, desde+49))}")

        print("\n--- descargar TODAS las paginas y contar ---")
        n = 0
        vacias = 0
        cortas = 0
        for p in range(0, t, 50):
            d = ses.json(url(["C:1", "P:[1 TO 99999999]"], p, p + 49))
            if not d:
                vacias += 1
                continue
            if len(d) < 50:
                cortas += 1
            n += len(d)
            if p > 2200:
                break
        print(f"  descargados hasta _from=2200: {n} productos, vacias={vacias}, cortas={cortas}")
    finally:
        ses.cerrar()
