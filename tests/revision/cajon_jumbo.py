# -*- coding: utf-8 -*-
r"""?Que hay en P:[0 TO 5]? ¿Los productos sin precio tienen offer valida?"""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402
from http_rapido import pedir_varios  # noqa: E402

print("=== primeros 20 de P:[0 TO 5] ===")
c = pedir_varios(Jumbo.HOST, Jumbo.H, [Jumbo._url(["C:3", "P:[0 TO 5]"], 0, 19)],
                 hilos=1, timeout=45)
docs = json.loads(c[0]) if c and c[0] else []
for d in docs:
    oferta = None
    for it in d.get("items", []):
        for s in it.get("sellers", []):
            if str(s.get("sellerId")) == "1":
                o = s.get("commertialOffer") or {}
                oferta = (o.get("Price"), o.get("IsAvailable"), o.get("AvailableQuantity"))
    print(f"   {str(d.get('productName'))[:40]:42} {oferta}")

print()
print("=== ¿cuantos de P:[0 TO 5] tienen precio real > 0? ===")
con_precio = 0
sin_precio = 0
disponibles = 0
total_leidos = 0
for desde in range(0, 2600, 50):
    cc = pedir_varios(Jumbo.HOST, Jumbo.H,
                      [Jumbo._url(["C:3", "P:[0 TO 5]"], desde, desde + 49)],
                      hilos=1, timeout=45)
    cuerpo = cc[0] if cc else None
    if not cuerpo:
        break
    ds = json.loads(cuerpo)
    if not ds:
        break
    for d in ds:
        total_leidos += 1
        p = None
        av = False
        for it in d.get("items", []):
            for s in it.get("sellers", []):
                if str(s.get("sellerId")) == "1":
                    o = s.get("commertialOffer") or {}
                    p = o.get("Price")
                    av = o.get("IsAvailable") is True
        if p and p > 0:
            con_precio += 1
        else:
            sin_precio += 1
        if av:
            disponibles += 1
    if len(ds) < 50:
        break

print(f"   leidos      : {total_leidos}")
print(f"   con precio  : {con_precio}")
print(f"   sin precio  : {sin_precio}")
print(f"   disponibles : {disponibles}")
