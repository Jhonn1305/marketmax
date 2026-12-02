"""Paleta de Carrefour: probar combinaciones contra WCAG antes de elegir.

Carrefour tiene blanco, azul y rojo. La fila necesita 4 colores que funcionen
juntos (ver la nota en index.html):
    --fila-bg     fondo de la fila
    --fila-texto  color de los caracteres del producto
    --fila-realce color del resaltado (text-shadow) alrededor de las letras
    --fila-barra  barra lateral de favoritos

REGLA CRITICA: el texto se dibuja con 8 sombras del color `realce` alrededor.
Si `texto` y `realce` se parecen, la letra se vuelve ilegible. Si `realce` y
`bg` se parecen, el resaltado desaparece.

Se calcula el contraste WCAG de:
  1. texto  contra bg        (legibilidad base)         >= 4.5 AA
  2. texto  contra realce    (el trazo no se come)      >= 1.5 (diferenciable)
  3. realce contra bg        (se ve el resaltado)       >= 1.3 (diferenciable)
  4. barra  contra blanco    (la barra se ve)           >= 3.0
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def srgb(c):
    c = c / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def lum(hexcolor):
    h = hexcolor.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * srgb(r) + 0.7152 * srgb(g) + 0.0722 * srgb(b)


def contraste(a, b):
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# Carrefour real: azul #0057A0, rojo #E0001B, blanco #FFFFFF
CANDIDATAS = {
    "A. Azul oscuro + letras rojas + realce blanco (lo que propuso Juan)": {
        "bg": "#0d3a6b", "texto": "#ffffff", "nombre": "#ff5a5a",
        "realce": "#ffffff", "barra": "#e0001b"},
    "B. Azul oscuro + letras blancas + realce rojo": {
        "bg": "#0d3a6b", "texto": "#ffffff", "nombre": "#ffffff",
        "realce": "#e0001b", "barra": "#e0001b"},
    "C. Azul muy oscuro + letras blancas + realce azul brillante": {
        "bg": "#08243f", "texto": "#ffffff", "nombre": "#ffffff",
        "realce": "#1c6fb8", "barra": "#e0001b"},
    "D. Celeste claro + letras azul + realce rojo (el actual)": {
        "bg": "#e6eefa", "texto": "#0d3559", "nombre": "#0d3559",
        "realce": "#dbe6f5", "barra": "#2f6ea8"},
    "E. Blanco + letras azul + realce rojo": {
        "bg": "#ffffff", "texto": "#00427a", "nombre": "#00427a",
        "realce": "#ffd6d9", "barra": "#e0001b"},
    "F. Azul medio + letras blancas + realce amarillo": {
        "bg": "#0057a0", "texto": "#ffffff", "nombre": "#ffffff",
        "realce": "#ffc72c", "barra": "#e0001b"},
    "G. Azul oscuro + letras blancas + realce celeste claro": {
        "bg": "#0a2f52", "texto": "#ffffff", "nombre": "#ffffff",
        "realce": "#7fc4f5", "barra": "#e0001b"},
}

print(f"{'candidata':62} {'txt/bg':>7} {'txt/re':>7} {'re/bg':>7} {'bar':>6}  veredicto")
print("-" * 108)
for nombre, c in CANDIDATAS.items():
    t_bg = contraste(c["texto"], c["bg"])
    t_re = contraste(c["texto"], c["realce"])
    re_bg = contraste(c["realce"], c["bg"])
    bar = contraste(c["barra"], "#ffffff")
    # el nombre puede ser otro color; tambien hay que mirarlo
    n_re = contraste(c["nombre"], c["realce"])
    problemas = []
    if t_bg < 4.5:
        problemas.append("texto poco legible")
    if t_re < 1.5:
        problemas.append("resaltado se come la letra")
    if re_bg < 1.3:
        problemas.append("resaltado no se ve")
    if bar < 3.0:
        problemas.append("barra invisible")
    if n_re < 1.5:
        problemas.append("el NOMBRE choca con el resaltado")
    ver = "OK" if not problemas else ", ".join(problemas)
    print(f"{nombre[:62]:62} {t_bg:7.2f} {t_re:7.2f} {re_bg:7.2f} {bar:6.2f}  {ver}")
    if nombre.startswith(("A", "B", "G")):
        print(f"{'':62} nombre/realece = {n_re:.2f}")
