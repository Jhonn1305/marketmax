"""Jumbo: por que se estanca en 11770 con 437 paginas pedidas.

11770 / 50 = 235.4. O sea que de las 437 paginas, solo ~235 trajeron datos.
Sospecha: las paginas de las CONSULTAS GRANDES (Almacen partido por precio)
fallan mas alla de cierto _from GLOBAL acumulado, o el paralelismo hace que
VTEX devuelva vacio cuando se piden muchas de una.

Prueba: pedir las 437 paginas y contar cuales vinieron vacias, agrupadas.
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


if __name__ == "__main__":
    ses = Sesion("www.jumbo.com.ar", headers=H, timeout=60)
    try:
        # Categoria que NO se parte: Bebidas (1951) y Perfumeria (1591)
        for cid, nombre in [(2, "Bebidas"), (11, "Perfumeria")]:
            fqs = [f"C:{cid}", "P:[1 TO 99999999]"]
            t = ses.total(url(fqs, 0, 4))
            print(f"\n--- {nombre} total={t} ---")
            vacias = 0
            n = 0
            for p in range(0, t, 50):
                d = ses.json(url(fqs, p, p + 49))
                if not d:
                    vacias += 1
                    print(f"  _from={p} VACIA")
                else:
                    n += len(d)
                    if len(d) < 50:
                        print(f"  _from={p} corta ({len(d)})")
            print(f"  descargados={n} vacias={vacias}")
    finally:
        ses.cerrar()
