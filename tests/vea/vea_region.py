"""vea_region.py — obtiene regionId y sellers para un CP argentino."""
import json
from urllib.request import Request, urlopen

CP = "5501"
URL = "https://www.vea.com.ar/api/checkout/pub/regions?geoCoordinates=-68.8458;-32.8895&sc=1&country=ARG"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

with urlopen(Request(URL, headers=H), timeout=20) as r:
    data = json.loads(r.read())

print(json.dumps(data, indent=2, ensure_ascii=False))