# -*- coding: utf-8 -*-
r"""Comprueba si VEA guarda la verdulería con RefId (SKU de la web) en vez de EAN."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = str(cfg.get("vea_salesChannel", 34))
B = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

CASOS = [
    ("Tomate Cherry Por Kg", "23210317001", "tomate-cherry-por-kg-4"),
    ("Zapallito Redondo Por Kg", "23210320001", "zapallito-redondo-por-kg-2"),
    ("Tomate Redondo", "23210315008", "tomate-redondo-mediano-por-kg"),
]


def pedir(url):
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    })
    try:
        return json.loads(urllib.request.urlopen(req, timeout=25).read())
    except Exception as e:
        return [("ERR", str(e))]


for nombre, refid, slug in CASOS:
    print("=" * 70)
    print(f"{nombre}   SKU de la web = {refid}")
    # Buscar por RefId
    d = pedir(B + "?fq=alternateIds_RefId:" + refid + "&sc=" + CANAL)
    if d and isinstance(d[0], dict):
        print(f"  POR RefId -> {len(d)} producto(s)  ✅")
        for p in d[:2]:
            print(f"     {p.get('productName')!r} link={p.get('linkText')!r}")
            for it in p.get("items", [])[:2]:
                o = it.get("sellers", [{}])[0].get("commertialOffer", {})
                print(f"        itemId={it.get('itemId')} ean={it.get('ean')} "
                      f"mult={it.get('unitMultiplier')} "
                      f"IsAvailable={o.get('IsAvailable')} qty={o.get('AvailableQuantity')}")
    else:
        print(f"  POR RefId -> {d}")
    # Buscar por texto
    d = pedir(B + "?ft=" + urllib.parse.quote(nombre) + "&sc=" + CANAL)
    if d and isinstance(d[0], dict):
        for p in d[:3]:
            if p.get("linkText") == slug:
                for it in p.get("items", [])[:2]:
                    o = it.get("sellers", [{}])[0].get("commertialOffer", {})
                    print(f"  POR TEXTO -> {p.get('productName')!r} "
                          f"ean={it.get('ean')} mult={it.get('unitMultiplier')} "
                          f"IsAvailable={o.get('IsAvailable')} qty={o.get('AvailableQuantity')}")
                break
        else:
            print(f"  POR TEXTO -> no apareció {slug!r} entre {len(d)}")
