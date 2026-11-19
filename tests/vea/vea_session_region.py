"""vea_session_region.py — obtiene regionId vía API de sesiones."""
import json
from urllib.request import Request, urlopen

CP = "5500"  # el que quieras probar
H = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}

# 1. Crear/actualizar sesión con el CP
body = json.dumps({
    "public": {"postalCode": CP, "country": "ARG"}
}).encode()
req = Request("https://www.vea.com.ar/api/sessions", data=body, headers=H, method="POST")
try:
    with urlopen(req, timeout=15) as r:
        session = json.loads(r.read())
        seg = session.get("namespaces", {}).get("checkout", {}).get("regionId", {}).get("value")
        print(f"regionId desde sesión: {seg}")
except Exception as e:
    print(f"ERR: {e}")