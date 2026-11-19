"""vea_region_probe.py — prueba variantes para obtener regionId de VTEX."""
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = "https://www.vea.com.ar/api/checkout/pub/regions"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

# Coordenadas de Mendoza capital (aprox.)
GEO = "-32.8895;-68.8458"  # lat;lon (VTEX suele esperar lon;lat, el script prueba ambas)

CASOS = [
    ("cp solo",        {"country": "ARG", "postalCode": "5501"}),
    ("cp con letra",   {"country": "ARG", "postalCode": "M5501"}),
    ("cp + sc",        {"country": "ARG", "postalCode": "5501", "sc": "1"}),
    ("cp letra + sc",  {"country": "ARG", "postalCode": "M5501", "sc": "1"}),
    ("geo lon;lat",    {"country": "ARG", "geoCoordinates": GEO}),
    ("geo lon;lat sc", {"country": "ARG", "geoCoordinates": GEO, "sc": "1"}),
]

for label, params in CASOS:
    url = f"{BASE}?{urlencode(params)}"
    print(f"\n=== {label} ===")
    print(f"  {url}")
    try:
        with urlopen(Request(url, headers=H), timeout=15) as r:
            data = json.loads(r.read())
        # Respuesta esperada: [{"id": "v2...", "sellers": [...]}, ...]
        if isinstance(data, list) and data:
            region = data[0]
            rid = region.get("id")
            sellers = [s.get("id") for s in region.get("sellers", [])]
            print(f"  ✅ regionId: {rid}")
            print(f"     sellers:  {sellers[:8]}{'...' if len(sellers) > 8 else ''}")
        else:
            print(f"  ⚠️ 200 pero respuesta vacía: {data}")
    except HTTPError as e:
        body = e.read().decode("utf-8", "ignore")[:200]
        print(f"  ❌ HTTP {e.code} — {body}")
    except Exception as e:
        print(f"  ❌ {type(e).__name__}: {e}")