# -*- coding: utf-8 -*-
"""Sonda: como se lee COTO por nombre y Jumbo con sc=32, antes de medir nada."""
import json
import sys
import urllib.parse

sys.path.insert(0, r"D:\Escritorio\MARKETMAX")

from utils.http_rapido import Sesion  # noqa: E402

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"


def probe_coto(nombre):
    s = Sesion("www.coto.com.ar", headers={"User-Agent": UA, "Accept": "application/json"},
               timeout=60, verboso=False)
    ruta = "/sitios/cdigi/browse?Ntt=" + urllib.parse.quote(nombre[:60]) + "&format=json&Nrpp=100&No=0"
    txt = s.texto(ruta)
    s.cerrar()
    if not txt:
        print("  COTO: sin respuesta")
        return
    d = json.loads(txt)
    print(f"  COTO campos raiz: {list(d.keys())[:8]}")
    # los productos suelen estar en contents[0].MainContent[*].Contents[*].records
    cont = d.get("contents") or []
    if not cont:
        print("  COTO: sin 'contents'")
        return
    principal = cont[0].get("MainContent") or []
    recs = []
    for bloque in principal:
        recs += (bloque.get("Contents") or [])
    print(f"  COTO: {len(recs)} registros para '{nombre[:30]}'")
    if recs:
        r = recs[0]
        print(f"  claves de un registro: {sorted(r.keys())[:20]}")
        for k in ("ean", "EAN", "codigo", "id", "title", "name", "productName"):
            if k in r:
                pass
        print(f"  id={r.get('id')} | title={(r.get('title') or '')[:40]}")
        for k, v in r.items():
            kl = k.lower()
            if "price" in kl or "precio" in kl or kl in ("ean", "codigo", "id"):
                print(f"    {k} = {v!r}"[:130])


def probe_jumbo(ean):
    s = Sesion("www.jumbo.com.ar", headers={"User-Agent": UA, "Accept": "application/json"},
               timeout=60, verboso=False)
    txt = s.texto(f"/api/catalog_system/pub/products/search?fq=alternateIds_Ean:{ean}&sc=32&_from=0&_to=4")
    s.cerrar()
    if not txt:
        print("  JUMBO: sin respuesta")
        return
    d = json.loads(txt)
    print(f"  JUMBO: {len(d)} productos")
    if d:
        for item in d[0].get("items", []):
            for sl in item.get("sellers", []):
                co = sl.get("commertialOffer", {})
                print(f"    seller={sl.get('sellerId')} Price={co.get('Price')} "
                      f"List={co.get('ListPrice')} avail={co.get('IsAvailable')}")


if __name__ == "__main__":
    print("=== JUMBO sc=32 ===")
    probe_jumbo("7790639002416")
    print("\n=== COTO por nombre ===")
    probe_coto("Agua Cellier sin gas")
