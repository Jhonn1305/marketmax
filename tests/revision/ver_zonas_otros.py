# -*- coding: utf-8 -*-
r"""Ver el contenido real de zonas/sucursales de cada super."""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}


def traer(url, headers=None):
    h = dict(UA)
    if headers:
        h.update(headers)
    try:
        return urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25).read()
    except Exception as e:
        return f"ERR {getattr(e,'code',e)}".encode()


print("=" * 70)
print("COTO: /api/sucursales")
print("=" * 70)
c = traer("https://www.cotodigital.com.ar/api/sucursales")
try:
    d = json.loads(c)
    print(json.dumps(d, ensure_ascii=False, indent=1)[:2500])
except Exception:
    print(c[:800])

print()
print("=" * 70)
print("JUMBO: /api/checkout/pub/regions")
print("=" * 70)
c = traer("https://www.jumbo.com.ar/api/checkout/pub/regions"
          "?country=ARG&postalCode=5501&sc=32")
try:
    d = json.loads(c)
    lista = d if isinstance(d, list) else [d]
    print(f"{len(lista)} regiones")
    for reg in lista:
        sels = reg.get("sellers") or []
        print(f"   id={str(reg.get('id'))[:50]}")
        print(f"      {len(sels)} sellers: {[s.get('id') for s in sels][:4]}")
except Exception as e:
    print(f"   {c[:400]}")

print()
print("=" * 70)
print("CARREFOUR: /api/checkout/pub/regions")
print("=" * 70)
c = traer("https://www.carrefour.com.ar/api/checkout/pub/regions"
          "?country=ARG&postalCode=5501&sc=1")
try:
    d = json.loads(c)
    lista = d if isinstance(d, list) else [d]
    print(f"{len(lista)} regiones")
    for reg in lista:
        sels = reg.get("sellers") or []
        print(f"   id={str(reg.get('id'))[:50]}")
        print(f"      {len(sels)} sellers: {[s.get('id') for s in sels][:6]}")
except Exception as e:
    print(f"   {c[:400]}")

print()
print("=" * 70)
print("ATOMO: ¿tiene sucursales? (PrestaShop)")
print("=" * 70)
for ruta in ["/atomo-ecommerce/?controller=stores&action=all",
             "/atomo-ecommerce/?fc=module&module=blockstorelocator"]:
    c = traer("https://atomoconviene.com" + ruta)
    print(f"   {ruta[:52]:54} {len(c):>7}B {c[:120]}")
