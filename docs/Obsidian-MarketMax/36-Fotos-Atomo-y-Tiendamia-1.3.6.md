# 36 — Fotos embebidas de Atomo y Tiendamia (1.3.6)

## Fotos

- **Sancor Bebe 2 Advanced 200 Ml** (`7798181641435`) tiene foto en el catalogo vigente:
  URL de Jumbo CDN responde HTTP 200; probado en Chromium con el catalogo real: `naturalWidth=1000`.
  Si todavia no se ve, la app esta usando una copia/ventana de datos anterior: cerrar y abrir o Actualizar ahora.
- En 1.3.5 los 60 productos Atomo sin foto real mostraban `data:image/svg+xml...`, pero
  `urlImagen()` solo aceptaba `https://`; por eso seguian sin imagen. 1.3.6 acepta `https://` **y** `data:image/`.
- Los 60 SVG embebidos ya son parte del catalogo `datos-2026-12-25`; no hace falta regenerar datos.
  Verificado: data URI de 564 chars carga en Chromium (150×150).
- Sancor tiene foto real (no placeholder); Atomo usa el icono embebido porque el sitio no tiene foto real
  y su default remoto devuelve 404.

## Tiendamia

- `https://tiendamia.com.ar/` **no estaba** en las 254 visibles de ComparaYa ni en la lista consolidada.
- Se agrego a mano a `regionalidad-comparaya-2026-12-25.csv/.json` y a `tamano-tiendas-2026-12-25.csv`.
  Estado: **P3_SIN_EVIDENCIA**, `envio_mendoza=REVISAR`, sin local confirmado, categoria "Marketplace internacional".
- El sitio se presenta como "Comprar en USA desde Argentina"; no hay `product_count` de ComparaYa ni evidencia
  de cobertura Mendoza en el rastreo rapido. Queda en revision; **no se agrego al catalogo de la app**.
- La lista consolidada pasa a **259 filas**: P0 28, P1 1, P2 106, P3 123, P4 1.

## Publicacion

| Edicion | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente 1.3.6 | `dist/electron/MarketMax-1.3.6-portable.exe` | 119.193.727 | `cd4f34ac0a26dcf1e363b8e1fdaa7c98031e3b27dd5b6c13ae6ae2e79ae42d13` |
| Developer 1.3.6 | `dist/electron/MarketMax-Developer-1.3.6-portable.exe` | 121.115.211 | `9c047587a34d81842c82b6540fe75981bc970eaa97c786eef7f1fd69803d7004` |

Se podaron los EXE 1.3.5. No se agrego Tiendamia al catalogo ni se cambio el pipeline de datos en 1.3.6.

## Corrección 1.3.7

1.3.6 se publico con el parche puesto solo en `app/public/index.html`; al reinyectar la capa se perdio.
El filtro correcto quedo en `D:\Juan\ChatsDeepseek\mm-mejoras.js` (fuente), se inyecto y se compilo 1.3.7.

| Edicion | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente 1.3.7 | `dist/electron/MarketMax-1.3.7-portable.exe` | 119.193.879 | `b609758b49832ffea4a21c2fbb1888ce9bb3cc77fe5488be70ef613cb7d28edf` |
| Developer 1.3.7 | `dist/electron/MarketMax-Developer-1.3.7-portable.exe` | 121.116.098 | `580dd18a244fa97a579bbc5936cb3902d5e00d6af056c9245bb777754bae9f3d` |

Se podaron los EXE 1.3.6.
