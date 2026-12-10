# -*- coding: utf-8 -*-
r"""Extraer las sucursales de Mendoza del endpoint regions con sc=34."""
import json
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}
HOST = "www.vea.com.ar"
CP = "5501"


def regiones(host, cp, sc):
    url = (f"https://{host}/api/checkout/pub/regions"
           f"?country=ARG&postalCode={cp}&sc={sc}")
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=30)
        return json.loads(r.read())
    except Exception as e:
        print(f"   {host} sc={sc} -> ERR {getattr(e,'code',e)}")
        return None


for host in [HOST, "www.jumbo.com.ar"]:
    for sc in ["34", "1", "32"]:
        d = regiones(host, CP, sc)
        if d is None:
            continue
        lista = d if isinstance(d, list) else d.get("items") or [d]
        print(f"\n=== {host} sc={sc}: {len(lista)} regiones ===")
        for reg in lista:
            rid = reg.get("id") or ""
            nombre = reg.get("name") or ""
            sels = reg.get("sellers") or []
            import base64
            try:
                dec = base64.b64decode(rid).decode()
            except Exception:
                dec = rid
            print(f"   id={dec[:70]}")
            print(f"      nombre={nombre!r} | sellers={len(sels)}")
            for s in sels[:4]:
                print(f"         seller={s.get('id')} {s.get('name')!r}")
        if lista:
            break
