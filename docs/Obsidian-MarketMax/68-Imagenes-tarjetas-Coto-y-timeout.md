# 68 — Imágenes de tarjetas: prioridad no-Coto y timeout

## Diagnóstico

Los ejemplos (Pizarra Juliana, Venus íntima, Cutter Maped, Micrófono Juliana,
Lápices Faber 36, etc.) tenían `image_url` de Coto:

`static.cotodigital3.com.ar` resuelve a `200.61.221.140`. Desde esta PC
rechaza conexión (443/80) y el sitio Coto devuelve 503.

Existen alternativas para todos los ejemplos:

- Pizarra → Fravega
- Venus íntima → Carrefour
- Cutter → Fravega
- Micrófono → Fravega
- Lápices Faber 36 → Carrefour
- Cafetera Hudson → Jumbo

Todas respondieron HTTP 200 (JPEG).

`build_paquete.py` hacía `imagenes.setdefault(ean, img)` recorriendo VEA, COTO,
Jumbo, Carrefour, Atomo y Fravega. Coto ganaba aunque hubiera otra tienda.
De 31.094 productos con imagen Coto en la muestra, **5.449** tenían alternativa
no-Coto; 25.645 eran solo-Coto.

## Fix

`build_paquete.py`: separa `imagenes` (no-Coto) de `imagenes_coto`; asigna
primero la imagen no-Coto y deja Coto como último recurso.

Loader de tarjetas:

- timeout de imagen 18s → 45s;
- si la imagen ya está `ok` o `complete && naturalWidth > 0`, no se reintenta
  ni se elimina. Antes, el timeout podía quitar una imagen ya cargada.

Los productos solo-Coto siguen sin foto real hasta que vuelva su CDN; la
tarjeta usa el emoji/placeholder, no un ícono roto.

## Verificación

- Las 6 URLs alternativas dan 200.
- `py_compile` de `build_paquete.py` y `node --check` del overlay: OK.

## App 1.5.6

Se reconstruyó y publicó con el loader de imágenes actualizado.

- Cliente: 120.667.679 B, SHA-256
  `96e6204bde161c2baa1356d8346629bead1c046bd8db3de696a39158593189f1`.
- Developer: 122.596.816 B, SHA-256
  `140c5a7813aa29aee8c4e1d7a801d15cb8062eceb9c4b01232184de8e9c48284`.
- Publicado en Release de app `datos-2026-12-21`; accesos directos a 1.5.6.

## Verificación final

- Corrida de datos `53169423642`: **success**; release `datos-2027-01-01`
  actualizado 17:24 UTC.
- DB final: los 6 ejemplos tienen URL no-Coto (Fravega, Carrefour o Jumbo).
- Playwright en tarjetas: los 6 cargan con `mm-card-img ok` y
  `naturalWidth > 0`.
