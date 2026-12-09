# -*- coding: utf-8 -*-
r"""¿Se puede regenerar config.json desde cero? (sin secretos, como dice la 28)"""
import base64
import json
import urllib.parse
import urllib.request

HOST = "www.vea.com.ar"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
REGION = base64.b64decode(
    "U1cjanVtYm9hcmdlbnRpbmF2MTcxc2FybWllbnRveWFsZW4=").decode()
print(f"regionId de Mendoza: {REGION}")

print()
print("=== 1) GET /api/segments?country=ARG&postalCode=5501 (sin auth) ===")
url = f"https://{HOST}/api/segments?country=ARG&postalCode=5501"
try:
    d = json.loads(urllib.request.urlopen(
        urllib.request.Request(url, headers=UA), timeout=30).read())
    seg = d.get("segment") or d
    print(f"   OK. claves: {sorted(d.keys())[:8]}")
    print(f"   regionId que devuelve: {(seg or {}).get('regionId')!r}")
    print(f"   channel: {(seg or {}).get('channel')}")
except Exception as e:
    print(f"   ERR {e}")

print()
print("=== 2) Armar el segmento a mano y probarlo ===")
seg_manual = {
    "channel": "34",
    "regionId": REGION,
    "currencyCode": "ARS",
    "countryCode": "ARG",
}
cookie = base64.b64encode(json.dumps(seg_manual).encode()).decode()
print(f"   cookie: {cookie[:60]}... ({len(cookie)} chars)")

url = (f"https://{HOST}/api/catalog_system/pub/products/search"
       "?fq=alternateIds_RefId:23210317001&sc=34&_from=0&_to=0")
hdr = dict(UA)
hdr["Cookie"] = f"vtex_segment={cookie}"
try:
    d = json.loads(urllib.request.urlopen(
        urllib.request.Request(url, headers=hdr), timeout=30).read())
    if d:
        p = d[0]
        o = p["items"][0]["sellers"][0]["commertialOffer"]
        print(f"   OK -> {p['productName']!r} Price={o.get('Price')} "
              f"IsAvailable={o.get('IsAvailable')}")
        print("   El segmento armado a mano FUNCIONA.")
    else:
        print("   devolvio 0 productos")
except Exception as e:
    print(f"   ERR {e}")

print()
print("=== 3) compara con el config.json local ===")
local = json.load(open("D:/Escritorio/MARKETMAX/config.json", encoding="utf-8"))
print(f"   cookie local == armada a mano: {local['vea_segment_cookie'] == cookie}")
dec = json.loads(base64.b64decode(local["vea_segment_cookie"]))
print(f"   segmento local: {json.dumps(dec, ensure_ascii=False)}")
