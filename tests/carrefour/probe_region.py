"""Carrefour, paso 5: decodificar regionId y encontrar la sucursal de Mendoza.

El segmento capturado tiene:
  regionId = U1cjY2FycmVmb3VyYXIwMDAyO2NhcnJlZm91cmFyMDg5OQ==
  facets   = coordinates=-58.468,-34.532   <- BUENOS AIRES, no Mendoza

Hay que:
  1. decodificar el regionId (dice que sucursal es)
  2. preguntar a VTEX que sucursales hay en Mendoza y con que regionId
  3. verificar que el stock cambie al usar una region de Mendoza

Para (2) VTEX expone:
  /api/checkout/pub/regions?country=ARG&postalCode=5501...
  /api/checkout/pub/regions/{regionId}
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
SESION = Path(__file__).resolve().parent / "carrefour_sesion.json"


def decodificar_b64(v):
    relleno = v.replace("-", "+").replace("_", "/")
    relleno += "=" * (-len(relleno) % 4)
    return base64.b64decode(relleno).decode("utf-8", "replace")


if __name__ == "__main__":
    ses_data = json.loads(SESION.read_text(encoding="utf-8"))
    cookies = {c["name"]: c["value"] for c in ses_data["cookies"]}
    seg = json.loads(decodificar_b64(cookies["vtex_segment"]))
    region = seg.get("regionId", "")
    print("=== regionId de la sesion capturada ===")
    print(f"  codificado: {region}")
    print(f"  decodificado: {decodificar_b64(region)!r}")

    H = {"User-Agent": UA, "Accept": "application/json",
         "Cookie": f"vtex_segment={cookies['vtex_segment']}; "
                   f"vtex_session={cookies['vtex_session']}"}
    ses = Sesion(HOST, headers=H, timeout=45)
    try:
        print("\n=== regiones por codigo postal (Mendoza 5501) ===")
        for cp in ("5501", "5500", "M5501"):
            for extra in ("", "&geoCoordinates=-32.9482,-68.8241"):
                ruta = f"/api/checkout/pub/regions?country=ARG&postalCode={cp}{extra}"
                d = ses.json(ruta)
                if isinstance(d, list) and d:
                    print(f"  cp={cp}{' (+coords)' if extra else '':12} -> {len(d)} regiones")
                    for r in d[:3]:
                        print(f"     id={r.get('id')}")
                        print(f"       -> {decodificar_b64(str(r.get('id')))[:90]}")
                        print(f"       sellers={r.get('sellers')}")
                    break
                else:
                    print(f"  cp={cp}{' (+coords)' if extra else '':12} -> {str(d)[:90]}")

        print("\n=== region actual: existe? ===")
        d = ses.json(f"/api/checkout/pub/regions/{urllib.parse.quote(region, safe='')}")
        print(f"  {str(d)[:400]}")

        print("\n=== sellers del sitio ===")
        d = ses.json("/api/seller-register/pvt/sellers?page=1&pageSize=50")
        if isinstance(d, dict):
            items = d.get("items") or d.get("sellers") or []
            print(f"  {len(items)} sellers")
            for s in items[:15]:
                print(f"    {s.get('id')} {s.get('name')}")
        else:
            print(f"  {str(d)[:200]}")
    finally:
        ses.cerrar()
