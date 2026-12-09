# -*- coding: utf-8 -*-
r"""Prueba varias vías de consulta a VEA para el Tomate Cherry Por Kg."""
import json
import urllib.parse
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
SEG = cfg.get("vea_segment_cookie") or cfg.get("vtex_segment")
CANAL = cfg.get("vea_salesChannel", 34)
print("sc =", CANAL, "| segmento de", len(SEG), "chars")


def pedir(etiqueta, url):
    print("\n" + "-" * 70)
    print(etiqueta)
    print(url[:160])
    req = urllib.request.Request(url, headers={
        "Cookie": "vtex_segment=" + SEG,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "Accept": "application/json",
    })
    try:
        r = urllib.request.urlopen(req, timeout=25)
        crudo = r.read()
        datos = json.loads(crudo)
    except Exception as e:
        print("   ERROR:", e)
        return
    print(f"   HTTP {r.status} | {len(datos)} producto(s)")
    for p in datos[:6]:
        print(f"   * {p.get('productName')!r}")
        print(f"     id={p.get('productId')} link={p.get('linkText')!r}")
        print(f"     categorias={p.get('categories')}")
        for it in p.get("items", [])[:2]:
            print(f"     itemId={it.get('itemId')} ean={it.get('ean')} "
                  f"refId={it.get('referenceId')} mult={it.get('unitMultiplier')}")
            for s in it.get("sellers", [])[:1]:
                o = s.get("commertialOffer", {})
                print(f"        IsAvailable={o.get('IsAvailable')} qty={o.get('AvailableQuantity')} "
                      f"SellingPrice={o.get('SellingPrice')}")


B = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
# 1) búsqueda por texto
pedir("1) Búsqueda por texto 'tomate cherry'",
      B + "?ft=" + urllib.parse.quote("tomate cherry") + f"&sc={CANAL}")
# 2) por sku del item (itemId)
pedir("2) Por id de SKU de la URL (4 = productId)",
      B + "?fq=productId:4&sc=%d" % CANAL)
# 3) por referencia (el "4" podría ser referenceId)
pedir("3) Por referenceId:4",
      B + "?fq=alternateIds_RefId:4" + f"&sc={CANAL}")
# 4) el endpoint de la página de producto
pedir("4) Endpoint de la ficha (tomate-cherry-por-kg-4)",
      "https://www.vea.com.ar/api/catalog_system/pub/products/search/"
      "tomate-cherry-por-kg-4/p" + f"?sc={CANAL}")
# 5) todas las verdulería de la categoría
pedir("5) Búsqueda librada 'por kg' en Verdulería",
      B + "?ft=" + urllib.parse.quote("por kg") + f"&sc={CANAL}&_from=0&_to=20")
