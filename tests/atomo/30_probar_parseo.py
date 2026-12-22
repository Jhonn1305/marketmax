# -*- coding: utf-8 -*-
"""Prueba el parseo de Atomo.py contra el HTML real, sin barrido completo."""
import http.client
import sys
from pathlib import Path

sys.path.insert(0, str(Path(r"D:\Escritorio\Workstation\MARKETMAX\ATOMO")))
from Atomo import precio_ar, parsear_article, articles_de, paginas_de  # noqa

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"


def get(ruta):
    c = http.client.HTTPSConnection("atomoconviene.com", timeout=45)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse()
    t = r.read().decode("utf-8", "replace")
    c.close()
    return t


print("=== precio_ar ===")
casos = [("7.500,00 $", 7500.0), ("848,00 $", 848.0), ("1.234.567,89 $", 1234567.89),
         ("971,00\xa0$", 971.0), ("25.000 $", 25000.0), ("", None), (None, None),
         ("3.194,00 $", 3194.0), ("1.000", 1000.0), ("0,00 $", None)]
malos = 0
for t, esp in casos:
    got = precio_ar(t)
    ok = (got == esp) if esp is not None else (got is None)
    if not ok:
        malos += 1
    print(f"  {str(t)!r:<22} -> {got!r:<12} esperado {esp!r:<12} {'OK' if ok else '<-- MAL'}")
print(f"  {len(casos)-malos}/{len(casos)} correctos")

print("\n=== parseo de 100 productos reales ===")
html = get("/atomo-ecommerce/3-almacen?page=1")
arts = articles_de(html)
print(f"articulos encontrados: {len(arts)}")
print(f"paginas segun 'Mostrando': {paginas_de(html)}")

prods, fallidos = [], []
for a in arts:
    d = parsear_article(a)
    if d:
        prods.append(d)
    else:
        fallidos.append(a[:200])

print(f"parseados: {len(prods)} | fallidos: {len(fallidos)}")

sin_ean = [p for p in prods if not p["ean"]]
sin_precio_stock = [p for p in prods if p["available"] and not p["price"]]
agotados_con_precio = [p for p in prods if not p["available"] and p["price"]]
print(f"  sin EAN: {len(sin_ean)}")
print(f"  CON stock pero SIN precio: {len(sin_precio_stock)}  <-- deberia ser 0")
print(f"  SIN stock con precio: {len(agotados_con_precio)}  <-- deberia ser 0")

# rango de precios: detecta errores de parseo (un precio de 750000 seria '7.500' mal leido)
precios = sorted(p["price"] for p in prods if p["price"])
if precios:
    print(f"\n  precio minimo: {precios[0]:,.2f}")
    print(f"  precio maximo: {precios[-1]:,.2f}")
    print(f"  mediana:       {precios[len(precios)//2]:,.2f}")

print("\n=== muestra ===")
for p in prods[:6]:
    print(f"  {p['ean']} stock={p['stock']:>3} price={p['price']} avail={p['available']} {p['name'][:40] if p['name'] else '?'}")

# EAN duplicados dentro de la pagina
vistos = {}
dup = 0
for p in prods:
    if p["ean"] in vistos:
        dup += 1
    vistos[p["ean"]] = 1
print(f"\nEAN repetidos en la pagina: {dup}")

sys.exit(1 if (malos or fallidos or sin_precio_stock or agotados_con_precio) else 0)
