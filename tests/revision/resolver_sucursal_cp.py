# -*- coding: utf-8 -*-
r"""¿Se puede resolver la sucursal por codigo postal SIN sesion, en VEA y Jumbo?"""
import json
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}


def probar(host, cp):
    print(f"\n=== {host} | CP {cp} ===")
    # 1) El endpoint de segun VTEX, sin auth
    url = f"https://{host}/api/segments?country=ARG&postalCode={cp}"
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=30).read())
        seg = d.get("segment") or d
        rid = seg.get("regionId") or ""
        import base64
        try:
            dec = base64.b64decode(rid).decode()
        except Exception:
            dec = "(no decodifica)"
        print(f"   /api/segments -> {len(dec)} chars de regionId")
        print(f"      {dec[:160]}")
        sucursales = [s for s in dec.split(";") if s]
        print(f"      {len(sucursales)} sucursales en la lista")
        mend = [s for s in sucursales if "mendoza" in s.lower()
                or "sarmiento" in s.lower()]
        print(f"      con 'mendoza'/'sarmiento': {mend[:5]}")
    except Exception as e:
        print(f"   /api/segments ERR {e}")

    # 2) El endpoint de regiones (el que usa Carrefour)
    url2 = f"https://{host}/api/checkout/pub/regions?country=ARG&postalCode={cp}"
    try:
        d2 = json.loads(urllib.request.urlopen(
            urllib.request.Request(url2, headers=UA), timeout=30).read())
        print(f"   /api/checkout/pub/regions -> {len(d2)} regiones")
        for r in d2[:5]:
            print(f"      id={r.get('id')} nombre={r.get('name')!r} "
                  f"sellers={[s.get('name') for s in (r.get('sellers') or [])][:3]}")
    except Exception as e:
        print(f"   /api/checkout/pub/regions ERR {e}")


for host in ["www.vea.com.ar", "www.jumbo.com.ar"]:
    probar(host, "5501")
