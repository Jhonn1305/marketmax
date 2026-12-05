"""Sonda 71: ¿se puede saber el stock por HTTP en milisegundos, sin navegador?

La ficha renderizada tarda ~1 s porque hay que abrir un navegador. Pero el
HTML CRUDO (urllib, ~200 ms) puede traer la informacion en el JSON inicial que
VTEX embebe en la pagina. Se buscan tres cosas en el HTML sin navegador:

  1. El estado de disponibilidad de VTEX: los componentes de React se
     hidratan con un JSON en `<script>` tipo `__STATE__` o similar.
  2. Los datos del producto en el JSON-LD (`application/ld+json`), que trae
     `offers.availability` ("InStock" / "OutOfStock").
  3. La API de inteligencia de busqueda, que da `isAvailable`.

Se prueba con la COOKIE DE SESION real (sucursal carrefourar0059, Godoy Cruz)
sobre:
    - el Nestle Semi Amargo (el usuario ve "No Disponible")
    - el Nestle 90g (se puede comprar)
    - el Mantecol (sin boton)

Y se mide cuanto tarda cada metodo.
"""
import http.client
import json
import re
import time

SEGMENTO = ("eyJjYW1wYWlnbnMiOm51bGwsImNoYW5uZWwiOiIxIiwicHJpY2VUYWJsZXMiOm51bGwsInJlZ2lv"
            "bklkIjoiVTFjalkyRnljbVZtYjNWeVlYSXdNRFU1TzJOaGNuSmxabTkxY21GeU1EZzVPUT09IiwidXRt"
            "X2NhbXBhaWduIjpudWxsLCJ1dG1fc291cmNlIjpudWxsLCJ1dG1pX2NhbXBhaWduIjpudWxsLCJj"
            "dXJyZW5jeUNvZGUiOiJBUlMiLCJjdXJyZW5jeVN5bWJvbCI6IiQiLCJjb3VudHJ5Q29kZSI6IkFS"
            "RyIsImN1bHR1cmVJbmZvIjoiZXMtQVIiLCJhZG1pbl9jdWx0dXJlSW5mbyI6ImVzLUFSIiwiY2hh"
            "bm5lbFByaXZhY3kiOiJwdWJsaWMiLCJmYWNldHMiOiJkZWxpdmVyeVpvbmVzSGFzaD05NTBkMTA4"
            "NDk3MmM5NDMwMDE2ODc0MGQ4NjM1NDcwOTtwaWNrdXBQb2ludHNIYXNoPTMyOTljZTUzOWRhNzYx"
            "MWRmNTU5MDU1MDAzZWIyOGQ2O2NvdW50cnk9QVJHO2Nvb3JkaW5hdGVzPS02OC44NDc0NzcyLCAt"
            "MzIuOTIyNDcwNTsifQ")
HOST = "www.carrefour.com.ar"

H = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/json",
    "Accept-Language": "es-AR,es;q=0.9",
    "Cookie": f"vtex_segment={SEGMENTO}",
}

CASOS = [
    ("Nestle Semi Amargo 25g (usuario ve NO DISPONIBLE)",
     "/nestle-chocolate-semiamargo-25-grs-764049/p"),
    ("Nestle con mani 90g (se puede comprar)",
     "/nestle-chocolate-con-mani-90-grs-679742/p"),
    ("Leche Serenisima 1L (control)",
     "/leche-la-serenisima-liviana-1-1l-720720/p"),
]


def traer(ruta, timeout=60):
    t0 = time.time()
    c = http.client.HTTPSConnection(HOST, timeout=timeout)
    c.request("GET", ruta, headers=H)
    r = c.getresponse()
    b = r.read().decode("utf-8", "replace")
    st = r.status
    c.close()
    return st, b, time.time() - t0


print("=" * 78)
print("HTML CRUDO (sin navegador), CON COOKIE de Godoy Cruz")
print("=" * 78)

for etiqueta, ruta in CASOS:
    print(f"\n{etiqueta}")
    st, html, t = traer(ruta)
    print(f"  HTTP {st} | {len(html)} bytes | {t*1000:.0f} ms")

    # 1) JSON-LD
    ld = []
    for m in re.finditer(
            r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
            html, re.S):
        try:
            ld.append(json.loads(m.group(1)))
        except ValueError:
            pass
    for d in ld:
        if isinstance(d, dict) and d.get("@type") == "Product":
            off = d.get("offers") or {}
            if isinstance(off, list):
                off = off[0] if off else {}
            print(f"  JSON-LD offers.availability = {off.get('availability')!r}")
            print(f"  JSON-LD offers.price        = {off.get('price')!r}")

    # 2) el estado de VTEX embebido
    for patron in (r'__STATE__\s*=\s*(\{.*?\});\s*</script>',
                   r'window\.__RUNTIME__\s*=\s*(\{.*?\});?\s*</script>',
                   r'"isAvailable"\s*:\s*(true|false)',
                   r'"availability"\s*:\s*"([^"]+)"'):
        encontrados = re.findall(patron, html, re.S)
        if encontrados:
            print(f"  patron {patron[:38]!r}: {len(encontrados)} ocurrencias")
            if len(encontrados) <= 4:
                for e in encontrados[:4]:
                    print(f"      {str(e)[:120]}")
            else:
                vals = set(str(x)[:20] for x in encontrados)
                print(f"      valores distintos: {list(vals)[:6]}")

    # 3) el texto literal del boton en el HTML
    for txt in ("No Disponible", "AGREGAR", "Agregar"):
        n = html.count(txt)
        if n:
            print(f"  el HTML contiene {txt!r}: {n} veces")

print("\n" + "=" * 78)
print("LA API CON COOKIE: ¿cambia IsAvailable con la sucursal Godoy Cruz?")
print("=" * 78)
for etiqueta, ruta in CASOS:
    ean = {"Nestle Semi Amargo": "8445291565364",
           "Nestle con mani": "7613287529497",
           "Leche Serenisima": None}
    clave = next((k for k in ean if k in etiqueta), None)
    if not clave or not ean[clave]:
        continue
    e = ean[clave]
    t0 = time.time()
    c = http.client.HTTPSConnection(HOST, timeout=60)
    c.request("GET", f"/api/catalog_system/pub/products/search"
                     f"?fq=alternateIds_Ean:{e}&sc=1", headers=H)
    r = c.getresponse()
    b = r.read().decode("utf-8", "replace")
    c.close()
    ms = (time.time() - t0) * 1000
    print(f"\n  {etiqueta}  ({ms:.0f} ms)")
    try:
        d = json.loads(b)
    except ValueError:
        print("    respuesta no JSON")
        continue
    for p in d:
        for it in p.get("items") or []:
            for s in it.get("sellers") or []:
                if str(s.get("sellerId")) != "1":
                    continue
                co = s.get("commertialOffer") or {}
                print(f"    IsAvailable = {co.get('IsAvailable')}  "
                      f"Price = {co.get('Price')}  "
                      f"Quantity = {co.get('AvailableQuantity')}")
