# -*- coding: utf-8 -*-
"""Segunda pasada: reparar las pocas secuencias de mojibake que quedaron."""
from pathlib import Path

F = Path(r"D:\Documentos\SBMA vault\Finanzas\MARKETMAX\MARKETMAX — Estado del proyecto.md")
t = F.read_text(encoding="utf-8")

# Cada reemplazo es literal: lo que quedo escrito es U+00E2 + U+20AC + un
# caracter que antes era el tercer byte de UTF-8 perdido en cp1252.
tabla = [
    ("\u00e2\u20ac\u00a6", "\u2026"),   # ...
    ("\u00e2\u20ac\u009d", "\u201d"),   # " derecha
    ("\u00e2\u20ac\u009c", "\u201c"),   # " izquierda
    ("\u00e2\u20ac\u2122", "\u2019"),   # '
    ("\u00e2\u20ac\u201c", "\u2013"),   # -
    ("\u00e2\u20ac\u201d", "\u2014"),   # em dash
    ("\u00f0\u0178\u0178\u00a1", "\U0001f7e1"),  # emoji circulo amarillo
    ("\u00f0\u0178\u0178\u00a2", "\U0001f7e2"),  # circulo verde
    ("\u00f0\u0178\u0178\u00a0", "\U0001f7e0"),  # circulo naranja
]
n = 0
for a, b in tabla:
    c = t.count(a)
    if c:
        t = t.replace(a, b)
        n += c
        print(f"reemplazado {a!r} x{c}")
print("total:", n)

F.write_text(t, encoding="utf-8", newline="\n")
print("bytes:", F.stat().st_size)
for i, ln in enumerate(t.splitlines(), 1):
    if "\u00e2\u20ac" in ln or "\u00f0\u0178" in ln:
        print("QUEDA:", i, repr(ln[:120]))
