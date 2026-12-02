"""Jumbo: el paralelismo devuelve paginas vacias?

Secuencial: Bebidas 1951/1951, Perfumeria 1591/1591. Sin una sola falla.
Paralelo con 24 hilos: el barrido baja a 11770. Se compara la MISMA consulta
descargada secuencial vs en paralelo, y se cuenta cuantas vienen vacias o None.
"""
import base64
import json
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


def url(fqs, d, h):
    qs = "&".join("fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs)
    return f"{S}?{qs}&sc=32&_from={d}&_to={h}"


def contar(c):
    if c is None:
        return "None"
    try:
        return len(json.loads(c))
    except Exception:
        return "roto"


if __name__ == "__main__":
    fqs = ["C:2", "P:[1 TO 99999999]"]   # Bebidas, 1951
    rutas = [url(fqs, p, p + 49) for p in range(0, 1951, 50)]
    print(f"Bebidas: {len(rutas)} paginas")

    for hilos in (1, 4, 8, 16, 24, 32):
        cuerpos = pedir_varios("www.jumbo.com.ar", H, rutas, hilos=hilos, timeout=60)
        res = [contar(c) for c in cuerpos]
        none_n = sum(1 for x in res if x == "None")
        vacias = sum(1 for x in res if x == 0)
        total = sum(x for x in res if isinstance(x, int))
        print(f"  hilos={hilos:<3} None={none_n:<3} vacias={vacias:<3} productos={total}")
