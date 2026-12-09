# -*- coding: utf-8 -*-
r"""¿Las verduras frescas de Carrefour tienen stock real en la sucursal?"""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/CARREFOUR")
import Carrefour as CF  # noqa: E402

# Las verduras frescas: buscar por nombre tipico
OBJETIVOS = ["Banana", "Papa cepillada", "Cebolla", "Tomate", "Manzana roja"]

encontrados = []
for linea in open("D:/Escritorio/MARKETMAX/CARREFOUR/carrefour_catalogo_v1.jsonl",
                  encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    nombre = (d.get("name") or "")
    for o in OBJETIVOS:
        if nombre.lower().startswith(o.lower()) and ("x kg" in nombre.lower()
                                                     or "x uni" in nombre.lower()):
            encontrados.append(d)
            break
    if len(encontrados) >= 6:
        break

print(f"verduras frescas encontradas en el catalogo: {len(encontrados)}")
print()
for d in encontrados:
    print(f"  {d.get('name')!r}")
    print(f"     en el catalogo: price={d.get('price')} available={d.get('available')}")
    print(f"     ean={d.get('ean')} sku={d.get('sku')}")
    # Consultar el catalogo por EAN
    url = CF._url(["alternateIds_Ean:" + str(d.get("ean"))], 0, 0)
    try:
        cuerpo = CF.disponibilidad_sucursal([d.get("ean")])
        print(f"     disponibilidad_sucursal: {cuerpo}")
    except Exception as e:
        print(f"     disponibilidad_sucursal ERR: {e}")
