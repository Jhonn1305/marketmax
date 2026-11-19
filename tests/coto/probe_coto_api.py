"""probe_coto_api.py — busca endpoints JSON internos en COTO Digital."""
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = "https://www.cotodigital3.com.ar"  # o cotodigital.com.ar
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

CANDIDATOS = [
    f"{BASE}/api/products?page=1",
    f"{BASE}/rest/products/search?q=leche",
    f"{BASE}/sitios/cdigi/browse/catalogo-almacen/_/N-1z141z3?format=json",
    f"{BASE}/api/catalog/products",
    f"{BASE}/rest/model/atg/commerce/catalog/ProductLookupActor/product",
]

for url in CANDIDATOS:
    try:
        with urlopen(Request(url, headers=H), timeout=10) as r:
            ct = r.headers.get("Content-Type", "")
            body = r.read()[:300]
            if "json" in ct or body.startswith(b"{"):
                print(f"✅ JSON en {url}\n   {body[:200]}")
            else:
                print(f"⚠️  {url} → {ct} (no JSON)")
    except HTTPError as e:
        print(f"❌ {url} → HTTP {e.code}")
    except Exception as e:
        print(f"❌ {url} → {type(e).__name__}")