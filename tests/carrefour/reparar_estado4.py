# -*- coding: utf-8 -*-
"""Ultima pasada: vocales acentuadas que quedaron como latin-1 suelto."""
import re
import unicodedata
from pathlib import Path

F = Path(r"D:\Documentos\SBMA vault\Finanzas\MARKETMAX\MARKETMAX — Estado del proyecto.md")
t = F.read_text(encoding="utf-8")

# "I" + U+0160 es el dano tipico de "U" (U+00DA) mojibakeada.
tabla = [
    ("I\u0160ltima", "\u00daltima"),   # Ultima
    ("I\u0160", "\u00da"),
    ("I\u00a1", "\u00cd"),
    ("I\u00a9", "\u00c9"),
]
for a, b in tabla:
    if a in t:
        print("reemplazado", repr(a), "->", repr(b), "x", t.count(a))
        t = t.replace(a, b)

# Avisar de cualquier caracter de control raro o bloques que no son español.
raros = {}
for ch in t:
    o = ord(ch)
    if o > 127:
        raros[ch] = raros.get(ch, 0) + 1
print("\ncaracteres no-ASCII distintos:", len(raros))
for ch, c in sorted(raros.items(), key=lambda kv: -kv[1])[:40]:
    nombre = unicodedata.name(ch, "?")
    print(f"  {ch!r:8} U+{ord(ch):04X} x{c:4}  {nombre}")

F.write_text(t, encoding="utf-8", newline="\n")
print("\nbytes:", F.stat().st_size)
