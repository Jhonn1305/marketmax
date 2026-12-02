# -*- coding: utf-8 -*-
"""Tercera pasada: emojis sueltos que quedaron rotos."""
from pathlib import Path

F = Path(r"D:\Documentos\SBMA vault\Finanzas\MARKETMAX\MARKETMAX — Estado del proyecto.md")
t = F.read_text(encoding="utf-8")

tabla = [
    ("\u00f0\u0178\u201d\u00b5", "\U0001f535"),   # circulo azul
    ("\u00e2\u00ac\u0153", "\u2b1c"),             # cuadrado blanco
    ("\u00e2\u203a\u201d", "\u26d4"),             # no entrar
    ("\u00f0\u0178\u203a\u2019", "\U0001f6d2"),   # carrito
    ("\u00f0\u0178\u2019\u00a1", "\U0001f4a1"),   # lamparita
    ("\u00f0\u0178\u201c\u00a6", "\U0001f4a6"),   # salpicadura
    ("\u00f0\u0178\u2018\u00a1", "\U0001f441"),   # ojo
    ("\u00f0\u0178\u201c\u0085", "\U0001f4c5"),   # calendario
    ("\u00f0\u0178\u201d\u00a5", "\U0001f525"),   # fuego
    ("\u00f0\u0178\u017d\u00af", "\U0001f3af"),   # diana
    ("\u00f0\u0178\u00a4\u2013", "\U0001f916"),   # robot
    ("\u00f0\u0178\u2018\u008d", "\U0001f44d"),   # pulgar
    ("\u00f0\u0178\u00a7\u00a9", "\U0001f9e9"),   # pieza
    ("\u00f0\u0178\u201c\u0161", "\U0001f4da"),   # libros
    ("\u00f0\u0178\u0161\u20ac", "\U0001f680"),   # cohete
    ("\u00e2\u0153\u2026", "\u2705"),             # check
    ("\u00e2\u0153\u201c", "\u2713"),             # tilde
    ("\u00e2\u0161\u00a0", "\u26a0"),             # advertencia
    ("\u00f0\u0178\u2018\u017e", "\U0001f41e"),   # bicho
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

# Quien tenga U+FFFD o mojibake tipico
malos = ["\u00e2\u20ac", "\u00f0\u0178", "\u00c3\u00a9", "\ufffd"]
for i, ln in enumerate(t.splitlines(), 1):
    if any(m in ln for m in malos):
        print("QUEDA:", i, repr(ln[:130]))
