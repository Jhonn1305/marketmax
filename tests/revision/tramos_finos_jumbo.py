# -*- coding: utf-8 -*-
r"""¿Cuantos productos CON STOCK hay en cada subcategoria? Buscar los 252."""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402
from http_rapido import pedir_varios  # noqa: E402

# CORTES de Jumbo: tramos finos para pasar el tope
CORTES = list(range(0, 1001, 50)) + [1200, 1400, 1700, 2000, 2500, 3000, 4000,
                                     5000, 7000, 10000, 15000, 25000, 50000,
                                     100000, 99999999]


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


def con_stock(d):
    for it in d.get("items", []):
        for s in it.get("sellers", []):
            if str(s.get("sellerId")) == "1":
                o = s.get("commertialOffer") or {}
                if o.get("IsAvailable") is True:
                    return True
    return False


print("=== C:3 partido por tramos finos de precio (sin DISPONIBLE) ===")
todos = {}
for lo, hi in zip(CORTES, CORTES[1:]):
    d = traer(["C:3", f"P:[{lo} TO {hi}]"])
    nuevos = {k: v for k, v in d.items() if k not in todos}
    todos.update(d)
    if d:
        print(f"   P:[{lo} TO {hi}] -> {len(d)} ({len(nuevos)} nuevos)")

print()
print(f"TOTAL unico: {len(todos)}")
stock = [d for d in todos.values() if con_stock(d)]
print(f"CON STOCK  : {len(stock)}")
print()
from collections import Counter  # noqa: E402
c = Counter()
for d in stock:
    subs = set()
    for cat in d.get("categories") or []:
        p = [x for x in str(cat).split("/") if x]
        if len(p) >= 2 and p[0] == "Frutas y Verduras":
            subs.add(p[1])
    for s in subs:
        c[s] += 1
for s, k in c.most_common():
    print(f"   {k:5}  {s}")
