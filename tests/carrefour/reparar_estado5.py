# -*- coding: utf-8 -*-
"""Reparacion final: secuencias de 2-3 caracteres que quedaron del mojibake.

Cada clave son los bytes UTF-8 originales leidos como cp1252, escritos como
escapes para que el propio archivo no sufra el mismo dano.
"""
from pathlib import Path

F = Path(r"D:\Documentos\SBMA vault\Finanzas\MARKETMAX\MARKETMAX — Estado del proyecto.md")
t = F.read_text(encoding="utf-8")

tabla = {
    "\u00ed\u0161\u201altima": "\u00daltima",          # Ultima (U+00DA)
    "\u00cd\u0161": "\u00da",
    "\u00cd\x81": "\u00cd",                            # I acentuada
    "\u00c3\u00a1": "\u00e1",
    "\u00e2\u2030\u00a5": "\u2265",                    # >=
    "\u00e2\u2021\u2019": "\u21d2",                    # =>
    "\u00e2\u02c6\u2019": "\u2212",                    # signo menos
    "\u00e2\u02c6\u201c": "\u2212",
    "\u00e2\u2020\u2014": "\u2197",                    # flecha arriba-derecha
    "\u00e2\u0153\u2022": "\u2715",                    # cruz
    "\u00e2\u0161\u00a0\u00ef\u00b8\u008f": "\u26a0\ufe0f",  # advertencia
    "\u00ef\u00b8\u008f": "\ufe0f",                    # selector de variacion
    "\u00e2\u201a\u00ac": "\u20ac",
    "\u00c5\u2018": "\u0151",
}

total = 0
for a, b in tabla.items():
    c = t.count(a)
    if c:
        t = t.replace(a, b)
        total += c
        print(f"{a!r} -> {b!r}  x{c}")
print("total reemplazos:", total)

# BOM al principio: no hace dano, pero se saca para que el archivo sea limpio.
if t.startswith("\ufeff"):
    t = t[1:]

F.write_text(t, encoding="utf-8", newline="\n")

import unicodedata
malos = 0
for i, ln in enumerate(t.splitlines(), 1):
    for ch in ln:
        o = ord(ch)
        nombre = unicodedata.name(ch, "")
        # Nombres sospechosos: letras latinas sueltas que no son español.
        if nombre in ("LATIN SMALL LETTER A WITH CIRCUMFLEX",
                      "LATIN CAPITAL LETTER I WITH SHARP",
                      "MODIFIER LETTER CIRCUMFLEX ACCENT",
                      "DAGGER", "DOUBLE DAGGER", "PER MILLE SIGN",
                      "YEN SIGN", "FEMININE ORDINAL INDICATOR",
                      "LATIN SMALL LIGATURE OE", "LATIN SMALL LETTER S WITH CARON",
                      "LATIN SMALL LETTER I WITH DIAERESIS", "CEDILLA",
                      "LEFT-POINTING DOUBLE ANGLE QUOTATION MARK") and ch not in "\u00ab":
            print("QUEDA:", i, repr(ln[:120]))
            malos += 1
print("lineas sospechosas:", malos)
print("bytes:", F.stat().st_size)
