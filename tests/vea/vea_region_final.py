"""vea_region_final.py — geocoordenadas correctas + fallback a sesión."""
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError

H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
BASE = "https://www.vea.com.ar"

# Coordenadas de Godoy Cruz (lon;lat)
GEO_GODOY_CRUZ = "-68.8458;-32.8895"

CASOS = [
    ("geo + sc=1", {"geoCoordinates": GEO_GODOY_CRUZ, "sc": "1", "country": "ARG"}),
    ("geo solo",   {"geoCoordinates": GEO_GODOY_CRUZ, "country": "ARG"}),
    ("cp 5501 + sc", {"postalCode": "5501", "sc": "1", "country": "ARG"}),
]

for label, params in CASOS:
    url = f"{BASE}/api/checkout/pub/regions?{urlencode(params)}"
    print(f"\n=== {label} ===")
    try:
        with urlopen(Request(url, headers=H), timeout=15) as r:
            data = json.loads(r.read())
        if isinstance(data, list) and data:
            print(f"✅ regionId: {data[0].get('id')}")
            print(f"   sellers:  {[s.get('id') for s in data[0].get('sellers', [])]}")
        else:
            print(f"⚠️ 200 pero vacío: {data}")
    except HTTPError as e:
        print(f"❌ HTTP {e.code}: {e.read().decode('utf-8', 'ignore')[:150]}")
    except Exception as e:
        print(f"❌ {type(e).__name__}: {e}")

# Fallback: sesión con CP
print("\n=== Fallback: sesión con CP 5501 ===")
body = json.dumps({"public": {"postalCode": "5501", "country": "ARG"}}).encode()
req = Request(f"{BASE}/api/sessions", data=body,
              headers={**H, "Content-Type": "application/json"}, method="POST")
try:
    with urlopen(req, timeout=15) as r:
        session = json.loads(r.read())
    ns = session.get("namespaces", {})
    rid = ns.get("checkout", {}).get("regionId", {}).get("value")
    print(f"regionId desde sesión: {rid}")
    if not rid:
        print("La sesión no devolvió regionId. Revisar cookies vtex_segment en el navegador.")
except Exception as e:
    print(f"ERR: {e}")