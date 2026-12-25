# 35 — Ajustes de categorías y fotos (1.3.5)

## Cambios

- La fila de categorías (chips + desplegable + Gestionar) ahora vive **dentro de `#panel-comparar`**.
  Al cambiar a Historial o Inventario, el panel se oculta y la fila desaparece con él. Solo se ve en Comparador.
- Explorar categorías: subcategorías en **2 columnas**, botones de ancho completo y texto que envuelve.
  Se quitó el recorte (`white-space: normal`, `overflow: visible`, `text-overflow: clip`, `overflow-wrap: anywhere`).
  En pantallas chicas queda 1 columna.
- Fotos:
  - Vea ya se había recuperado por RefId (URLs HTTP 200).
  - El placeholder remoto de Atomo que usamos en 1.3.4 (`es-default-home_default.jpg`) devuelve **404**.
    Se reemplazó por un SVG de bolsa embebido como data URI en `build_paquete.py`.
  - El catálogo debe regenerarse con el workflow de datos para aplicar el nuevo placeholder.

**Resultado del workflow (25/12/2026, run 51789593715): success.** Release `datos-2026-12-25` actualizado:
**51.308 productos, 0 sin foto**; asset 3.696.179 bytes; 60 productos Atomo usan el SVG embebido y Vea conserva
sus fotos reales (URLs JPEG con HTTP 200). El placeholder remoto roto quedo fuera del catálogo.

## Pruebas

- `#mm-cat-row` tiene padre `panel-comparar`; visible con panel visible y oculto cuando se oculta el panel.
- Explorar: nombre «Carteras y Accesorios» con `white-space: normal`, `overflow: visible`, `text-overflow: clip`;
  grilla de 2 columnas (426,5 px cada una en 1440 px).
- `node --check mm-mejoras.js` y `python -m py_compile build_paquete.py`: OK.

## Publicación

| Edición | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente 1.3.5 | `dist/electron/MarketMax-1.3.5-portable.exe` | 119.193.739 | `983d29f593b2379dbb81b4914ca436acebafc89dc94164396aeae808b74abee7` |
| Developer 1.3.5 | `dist/electron/MarketMax-Developer-1.3.5-portable.exe` | 121.116.211 | `f1beb497a28425601bb898b5e124f4ccd941901cbf4ab4ed0dfe5a217780e931` |

Se podaron los EXE 1.3.4.
