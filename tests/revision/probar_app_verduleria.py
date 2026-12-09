# -*- coding: utf-8 -*-
r"""¿La app encuentra los 11 productos del usuario?"""
import json
import urllib.parse
import urllib.request

SKUS = [
    ("Tomate Perita Por Kg", "23210314001", 6490),
    ("Tomate Cherry Por Kg", "23210317001", 6790),
    ("Zapallito Redondo Por Kg", "23210320001", 1390),
    ("Tomate Redondo", "23210315008", 3290),
    ("Pimiento Verde", "23210349001", 7590),
    ("Pepino Por Kg", "23210306001", 3590),
    ("Chaucha Rolliza Por Kg", "23210304001", 6790),
    ("Pimiento Rojo", "23210346001", 8990),
    ("Tomate Cherry Racimo", "23210416001", 7990),
    ("Tomate Cherry Amarillo", "23210317006", 7990),
    ("Pepino Mini X Kg", "23210466001", 5990),
]


def buscar(q, limite=50):
    url = (f"http://127.0.0.1:3000/api/products?q={urllib.parse.quote(q)}"
           f"&limit={limite}")
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


print(f"{'PRODUCTO':26} {'BUSQUEDA':20} {'OK?':4} {'VEA':>9} {'encuentra'}")
print("-" * 90)
fallos = 0
for nombre, ean, precio_web in SKUS:
    # buscar por el nombre (como haria un usuario)
    q = nombre.lower().replace(" por kg", "").replace(" x kg", "")
    d = buscar(q)
    fila = next((r for r in d.get("rows", []) if r.get("ean") == ean), None)
    if fila:
        vea = fila.get("prices", {}).get("vea", {})
        p = vea.get("price")
        match = "SI" if p == precio_web else f"NO (${p})"
        print(f"{nombre:26} {q:20} {'SI':4} {p:>9,.0f} {match}")
    else:
        fallos += 1
        # probar por EAN
        d2 = buscar(ean)
        fila2 = next((r for r in d2.get("rows", []) if r.get("ean") == ean), None)
        print(f"{nombre:26} {q:20} {'NO':4} {'-':>9} "
              f"{'por EAN: SI' if fila2 else 'NO ENCONTRADO'}")

print("-" * 90)
print(f"Encontrados por nombre: {len(SKUS) - fallos}/{len(SKUS)}")
