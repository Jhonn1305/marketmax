"""Carrefour, paso 11: que son los ~10 errores por tanda si no son challenge?

En la prueba anterior: ok=51/60, challenge=0, otros_errores=9. Hay que ver el
motivo exacto. Sospechas:
  - 400 por pedir _from > 2550 (el tope que ya medimos)
  - 400 por otra razon
  - timeouts

Si son los del tope, no es un problema: el plan nunca pide mas de 2550.
"""
import base64
import json
import sys
import time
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
SESION = Path(__file__).resolve().parent / "carrefour_sesion.json"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")


def segmento(region_id):
    return base64.b64encode(json.dumps({
        "channel": "1", "regionId": region_id, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()


if __name__ == "__main__":
    cookies = {c["name"]: c["value"]
               for c in json.loads(SESION.read_text(encoding="utf-8"))["cookies"]}
    H = {"User-Agent": UA, "Accept": "application/json",
         "Cookie": f"vtex_session={cookies['vtex_session']}; "
                   f"vtex_segment={segmento(REGION_MZ)}"}
    ses = Sesion(HOST, headers=H, timeout=45, verboso=False)
    try:
        print("=== paginas 0..2999, que status devuelve cada una ===")
        estados = {}
        for desde in range(0, 3000, 50):
            ruta = (CS + f"?_from={desde}&_to={desde + 49}&sc=1&fq="
                    + urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
            txt, st, cab = ses._pedir(ruta)
            if txt is None:
                estados.setdefault(f"FALLO {st}", []).append(desde)
                continue
            try:
                n = len(json.loads(txt))
            except ValueError:
                estados.setdefault("json invalido", []).append(desde)
                continue
            estados.setdefault(f"{st} ({'llena' if n == 50 else 'corta' if n else 'vacia'})",
                               []).append(desde)

        for k, v in sorted(estados.items()):
            muestra = v[:6]
            print(f"  {k:22} {len(v):>3} paginas  desde {muestra}"
                  + (" ..." if len(v) > 6 else ""))

        print("\n=== probando el tope con otra categoria (Bebidas, 1683) ===")
        for desde in (1600, 1650, 1700):
            ruta = (CS + f"?_from={desde}&_to={desde + 49}&sc=1&fq="
                    + urllib.parse.quote("C:255", safe=":[]") + "&fq="
                    + urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
            txt, st, _ = ses._pedir(ruta)
            n = None
            if txt is not None:
                try:
                    n = len(json.loads(txt))
                except ValueError:
                    pass
            print(f"  Bebidas _from={desde} -> HTTP {st} productos={n}")
    finally:
        ses.cerrar()
