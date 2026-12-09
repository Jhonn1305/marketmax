# -*- coding: utf-8 -*-
r"""¿Carrefour Mendoza no vende verduras frescas, o el regionId esta mal?"""
import json
import sys
import urllib.parse

sys.path.insert(0, "D:/Escritorio/MARKETMAX/CARREFOUR")
import Carrefour as CF  # noqa: E402


def ficha(ean):
    url = f"{CF.CS}?fq=alternateIds_Ean:{ean}&sc={CF.SC}"
    try:
        return json.loads(CF.pedir(url, headers=CF.H, timeout=30))
    except Exception as e:
        return [{"_e": str(e)}]


# Tomar 3 verduras frescas del catalogo (todas sin stock)
objetivos = []
for linea in open("D:/Escritorio/MARKETMAX/CARREFOUR/carrefour_catalogo_v1.jsonl",
                  encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    cats = str(d.get("cats"))
    if "erduras" in cats or "rutas" in cats:
        objetivos.append(d)
    if len(objetivos) >= 4:
        break

print("=== fichas de verduras frescas (las que dan sin stock) ===")
for d in objetivos:
    print()
    print(f"  {d.get('name')!r}  ean={d.get('ean')}  price={d.get('price')}")
    dd = ficha(d.get("ean"))
    if not dd or "_e" in dd[0]:
        print(f"     la API no lo devuelve: {dd}")
        continue
    p = dd[0]
    for it in p.get("items", [])[:1]:
        for s in it.get("sellers", [])[:2]:
            o = s.get("commertialOffer") or {}
            print(f"     seller={s.get('sellerId')} IsAvailable={o.get('IsAvailable')} "
                  f"qty={o.get('AvailableQuantity')} Price={o.get('Price')}")
    print(f"     categorias: {(p.get('categories') or [])[:2]}")
