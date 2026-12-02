# -*- coding: utf-8 -*-
"""Reparar el archivo de estado: deshacer el mojibake y devolver el titulo perdido."""
from pathlib import Path

F = Path(r"D:\Documentos\SBMA vault\Finanzas\MARKETMAX\MARKETMAX — Estado del proyecto.md")
raw = F.read_bytes()

# El archivo se leyo como UTF-8 y se reescribio como UTF-8, pero el texto ya
# venia doblemente codificado. Deshago el dano: reinterpretar como latin-1 y
# decodificar de nuevo como UTF-8.
t = raw.decode("utf-8")
try:
    reparado = t.encode("latin-1").decode("utf-8")
    if "—" in reparado or "✅" in reparado:
        t = reparado
        print("mojibake deshecho")
except (UnicodeEncodeError, UnicodeDecodeError):
    print("no habia mojibake de ese tipo, aplicando tabla manual")

tabla = {
    "â€”": "—", "â€“": "–", "âœ…": "✅", "â†’": "→", "â€œ": '"', "â€\x9d": '"',
    "Ã³": "ó", "Ã¡": "á", "Ã­": "í", "Ã©": "é", "Ã±": "ñ", "Ãº": "ú",
    "Ã": "Í", "Â¿": "¿", "Ã‘": "Ñ",
}
for a, b in tabla.items():
    t = t.replace(a, b)
t = t.replace("\u00c2", "")

# Devolver el titulo que se comio mi reemplazo.
falta = "### Hecho el 2/12 (tarde) — Carrefour revisado a fondo + entrega"
if falta not in t:
    ancla = "- ✅ **Carrefour es un MARKETPLACE (1.33)**"
    i = t.find(ancla)
    if i > 0:
        t = t[:i] + falta + "\n\n" + t[i:]
        print("titulo devuelto")

# Colapsar las 3 lineas vacias que quedaron.
while "\n\n\n\n" in t:
    t = t.replace("\n\n\n\n", "\n\n")

F.write_text(t, encoding="utf-8", newline="\n")
print("bytes:", len(F.read_bytes()))

for i, ln in enumerate(t.splitlines(), 1):
    if ln.startswith("### Hecho el"):
        print(i, ln)
