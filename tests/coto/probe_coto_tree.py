# probe_coto_tree.py — ¿COTO expone el árbol VTEX?
import json
from urllib.request import Request, urlopen

BASE = "https://www.coto.com.ar"  # ajustar si es cotodigital.com.ar
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

try:
    with urlopen(Request(f"{BASE}/api/catalog_system/pub/category/tree/3", headers=H), timeout=15) as r:
        tree = json.loads(r.read())
    top = [n["name"] for n in tree]
    print(f"✅ VTEX confirmado. Top-level: {len(top)} → {top[:5]}...")
except Exception as e:
    print(f"❌ No es el endpoint VTEX clásico: {type(e).__name__}: {e}")