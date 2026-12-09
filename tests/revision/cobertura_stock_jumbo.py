# -*- coding: utf-8 -*-
r"""Cobertura de lo que importa en Jumbo: productos CON STOCK."""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402
from http_rapido import pedir_varios  # noqa: E402


def traer(fqs, tope=2600):
    vistos = {}
    for desde in range(0, tope, 50):
        c = pedir_varios(Jumbo.HOST, Jumbo.H,
                         [Jumbo._url(fqs, desde, desde + 49)], hilos=1, timeout=45)
        cuerpo = c[0] if c else None
        if not cuerpo:
            break
        docs = json.loads(cuerpo)
        if not docs:
            break
        for d in docs:
            vistos[str(d["productId"])] = d
        if len(docs) < 50:
            break
    return vistos


def stock(d):
    for it in d.get("items", []):
        for s in it.get("sellers", []):
            if str(s.get("sellerId")) == "1":
                return (s.get("commertialOffer") or {}).get("IsAvailable") is True
    return False


print("=== con los CORTES nuevos (tramos de precio) ===")
todos = {}
for lo, hi in zip(Jumbo.CORTES, Jumbo.CORTES[1:]):
    d = traer(["C:3", f"P:[{lo} TO {hi}]"])
    todos.update(d)
print(f"   productos unicos: {len(todos)}")
disp = {k: v for k, v in todos.items() if stock(v)}
print(f"   CON STOCK       : {len(disp)}")

from collections import Counter  # noqa: E402
c = Counter()
for d in disp.values():
    subs = set()
    for cat in d.get("categories") or []:
        p = [x for x in str(cat).split("/") if x]
        if len(p) >= 2 and p[0] == "Frutas y Verduras":
            subs.add(p[1])
    for s in subs:
        c[s] += 1
print()
for s, k in c.most_common():
    print(f"   {k:5}  {s}")
