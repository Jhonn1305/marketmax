"""vea_region_multi.py — prueba los 6 CP de Mendoza en dos endpoints de VTEX."""
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError

CP_LIST = ["5500", "5501", "5519", "5539", "5507", "5515"]
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

def probe_regions(cp):
    url = f"https://www.vea.com.ar/api/checkout/pub/regions?country=ARG&postalCode={cp}"
    try:
        with urlopen(Request(url, headers=H), timeout=15) as r:
            data = json.loads(r.read())
        if isinstance(data, list) and data:
            region = data[0]
            return {"ok": True, "regionId": region.get("id"),
                    "sellers": [s.get("id") for s in region.get("sellers", [])]}
        return {"ok": False, "err": "200 pero lista vacía"}
    except HTTPError as e:
        body = e.read().decode("utf-8", "ignore")[:150]
        return {"ok": False, "err": f"HTTP {e.code}: {body}"}
    except Exception as e:
        return {"ok": False, "err": str(e)}

def probe_postalcode(cp):
    # Endpoint alternativo: valida si VTEX reconoce la dirección
    url = f"https://www.vea.com.ar/api/checkout/pub/postal-code/ARG/{cp}"
    try:
        with urlopen(Request(url, headers=H), timeout=15) as r:
            data = json.loads(r.read())
        return {"ok": True, "city": data.get("city"), "state": data.get("state")}
    except HTTPError as e:
        return {"ok": False, "err": f"HTTP {e.code}"}
    except Exception as e:
        return {"ok": False, "err": str(e)}

print(f"{'CP':6} | {'/regions':40} | {'/postal-code':20}")
print("-" * 80)
for cp in CP_LIST:
    r = probe_regions(cp)
    p = probe_postalcode(cp)
    regions_str = f"✅ {r['regionId'][:35]}..." if r["ok"] else f"❌ {r['err'][:38]}"
    postal_str = f"✅ {p['city']}, {p['state']}" if p["ok"] else f"❌ {p['err']}"
    print(f"{cp:6} | {regions_str:40} | {postal_str:20}")