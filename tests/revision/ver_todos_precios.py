# -*- coding: utf-8 -*-
r"""Todos los campos de precio del producto, para ver cual es 0/roto."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

CASOS = [
    ("23210315008", "Tomate Redondo", "MALO"),
    ("23210314001", "Tomate Perita", "BUENO"),
    ("23210317001", "Tomate Cherry", "BUENO"),
]


def campos(refid):
    q = ["_from=0", "_to=0", "sc=" + CANAL,
         "fq=" + urllib.parse.quote("alternateIds_RefId:" + refid, safe="")]
    req = urllib.request.Request(CS + "?" + "&".join(q), headers={
        "Cookie": "vtex_segment=" + SEG, "User-Agent": "Mozilla/5.0"})
    d = json.loads(urllib.request.urlopen(req, timeout=30).read())
    return d[0] if d else None


def plano(obj, prefijo="", out=None):
    """Aplana el dict para ver TODO lo que tenga numeros."""
    if out is None:
        out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            plano(v, f"{prefijo}.{k}" if prefijo else k, out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:3]):
            plano(v, f"{prefijo}[{i}]", out)
    else:
        out[prefijo] = obj
    return out


for refid, nombre, tipo in CASOS:
    p = campos(refid)
    if not p:
        print(f"{nombre}: no trae")
        continue
    it = p["items"][0]
    print("=" * 70)
    print(f"{nombre}  [{tipo}]")
    print(f"  measurementUnit={it.get('measurementUnit')!r} "
          f"unitMultiplier={it.get('unitMultiplier')!r}")
    print(f"  unitMultiplierUnlimited={it.get('unitMultiplierUnlimited')!r}")
    o = it["sellers"][0]["commertialOffer"]
    print("  commertialOffer:")
    for k in sorted(o):
        v = o[k]
        if isinstance(v, (int, float, str, bool)) or v is None:
            print(f"     {k:26} = {v!r}")
    # campos de nivel producto que huelan a precio
    print("  nivel producto:")
    for k in sorted(p):
        if "price" in k.lower() or "Price" in k:
            print(f"     {k:26} = {p[k]!r}")
