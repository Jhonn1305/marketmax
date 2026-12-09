# -*- coding: utf-8 -*-
r"""¿Los 8 que faltan entre 244 y 252 estan fuera del tope, o es otro criterio?"""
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


def analizar(d):
    """Devuelve (IsAvailable, AvailableQuantity, precio) del seller 1."""
    for it in d.get("items", []):
        for s in it.get("sellers", []):
            if str(s.get("sellerId")) == "1":
                o = s.get("commertialOffer") or {}
                return (o.get("IsAvailable"), o.get("AvailableQuantity"),
                        o.get("Price"))
    return (None, None, None)


print("=== A) C:3 plano (2550, tope) ===")
plano = traer(["C:3"])
print(f"   productos: {len(plano)}")

print()
print("=== B) C:3 por subcategorias (para pasar el tope) ===")
SUBS = [3, 48, 49, 50, 51, 52]
sub_todos = {}
for cid in SUBS:
    d = traer([f"C:{cid}"])
    if d:
        sub_todos.update(d)
    print(f"   C:{cid} -> {len(d)}")

print()
print("=== C) union ===")
union = dict(plano)
union.update(sub_todos)
print(f"   union: {len(union)}")

print()
print("=== D) criterios de 'con stock' sobre la union ===")
criterios = {
    "IsAvailable is True": lambda a, q, p: a is True,
    "AvailableQuantity > 0": lambda a, q, p: (q or 0) > 0,
    "IsAvailable y qty>0": lambda a, q, p: a is True and (q or 0) > 0,
    "tiene precio > 0": lambda a, q, p: (p or 0) > 0,
}
for nombre, fn in criterios.items():
    n = 0
    for d in union.values():
        a, q, p = analizar(d)
        if fn(a, q, p):
            n += 1
    print(f"   {nombre:24} -> {n}")

print()
print("=== E) sobre C:3 plano solamente ===")
for nombre, fn in criterios.items():
    n = 0
    for d in plano.values():
        a, q, p = analizar(d)
        if fn(a, q, p):
            n += 1
    print(f"   {nombre:24} -> {n}")
