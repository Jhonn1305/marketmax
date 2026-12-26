# 41 — Refactor Fase 1: SQLite/FTS local (1.5.0)

## UI de esta entrega

- Vista lista: al elegir **Exclusivo en este supermercado**, aparece el mismo botón
  `Tienda | VEA | ▾` al lado del picker de vistas. Abre el mismo modal de selección única.
- `solo_super` viaja al API de catálogo; la tabla muestra solo exclusivos de esa tienda.
- Texto renombrado a **Exclusivo en este supermercado** en tarjetas, vista lista,
  selector de vistas y datos curiosos de la ventana.
- Verificado con VEA: 921 exclusivos, todos con stock en VEA; al cambiar a COTO, 29.222 y
  todos COTO.

## Arquitectura

### DB local

`utils/build_catalogo_db.py` genera `catalogo.db` desde el snapshot liviano:

| Tabla | Filas actuales | Uso |
|---|---:|---|
| products | 51.318 | catálogo visible, incluye image_url y cats_root |
| stores | 5 | tiendas activas actuales |
| store_prices | 69.814 | ofertas |
| product_caidas | 101.846 | solo caídas >0 por EAN/ventana/tienda |
| products_fts | 51.318 | FTS5: nombre, marca, links, EAN |
| product_families | 0 | lugar para familia/variante |
| product_variants | 0 | lugar para variante y atributos |
| actualizacion | 5 | fecha/puntos/al_dia por tienda |
| price_history | 0 | se conserva por compatibilidad del server; historial sigue en shards |

- DB cruda 56,6 MB; `catalogo.db.gz` 11,37 MB.
- Se evita duplicar 1,55 M filas de historial diario: las caídas por ventana se guardan
  precalculadas; los shards de historial existentes siguen alimentando el gráfico.
- `ANALYZE` al construir; índices para ofertas disponibles, caídas, productos y FTS.

### Server

- Se reutiliza `app/server.js` (misma API) dentro de Electron mediante
  `ELECTRON_RUN_AS_NODE=1`, con `better-sqlite3` 13.2 Node-API (prebuild win32-x64).
- `catalog/node_modules` es el runtime podado (4,6 MB); `catalog/package.json` y
  `package-lock.json` quedan versionados. `catalog/README.md` documenta `npm ci`.
- Main arranca el server en puerto libre, con `MARKETMAX_DB=cache/catalogo.db`; lo cierra
  en `before-quit` y en salida forzada.
- `/api/catalog/*` es proxeado a `/api/*` del server SQLite; `/api/local/*` sigue siendo
  el backend de cuentas/estado; `/api/stats` responde `modo:local` para la DB nueva.
- `modo-local.js`: rutas de catálogo intentan primero SQLite; si falla, caen al adaptador
  JSON viejo. JSON ahora es perezoso: el arranque normal no pide `datos.json`.
- `/api/sepa/` se responde vacío sin cargar JSON; historial usa IPC de shards cuando existe.

### Compatibilidad / paridad

- `HAS_IMAGE_URL`, `HAS_PRODUCT_CAIDAS`, `HAS_ACTUALIZACION`, `HAS_FTS`, `HAS_CATS_ROOT`
  detectan la DB nueva. La base histórica de la PC mantiene su comportamiento.
- En DB nueva, el server reproduce el contrato del adaptador JSON:
  - cuarentena no se oculta (141 productos, 81 con diferencia positiva);
  - vista diff exige `mayor > menor`;
  - exclusivo usa la cantidad de tiendas activas; `solo_super` filtra la tienda;
  - empates se ordenan por `rowid` (orden original del snapshot) igual que el sort estable JSON;
  - categorías raíz se precalculan en `cats_root` y se filtra por igualdad;
  - caídas salen de `product_caidas`; actualización de `actualizacion`;
  - búsqueda usa FTS5 para candidatos y conserva scoring/sinónimos del server.
- `modo-local.js` mantiene fallback JSON si el backend no está listo, así una
  actualización no deja la pantalla vacía.

## Pruebas de paridad (datos reales 25/12)

Contra el adaptador JSON viejo vs server SQLite con misma DB:

- Diff 5 tiendas: total **10.451 = 10.451**, top 12 mismo orden, 12/12 EAN.
- Caída 30 días: **21.893 = 21.893**, top 12 mismo orden.
- Exclusivo VEA: **921 = 921**, top 12 mismo orden.
- Diff mindif 25 con VEA+COTO: **694 = 694**, top 12 mismo orden.
- Caída 7 días/min 5/COTO: **2.515 = 2.515**, top 12 mismo orden.
- Exclusivo COTO: **29.222 = 29.222**, top 12 mismo orden.
- Categoría Almacén: **2.084 = 2.084**, top 12 mismo orden.
- `/api/categories`: 278 raíces en ambos, mismas cantidades; sólo ordena distinto en empates.
- Búsqueda: **difiere** (leche: 603 JSON vs 643 server), porque el server indexa también
  nombres de link y sinónimos, y puntúa distinto. Top 11 de 12; EAN exacto 1 = 1.
  Esto es una diferencia conocida de ranking/total, no de contrato.
- Metadata: stores 5/5, health 5/5, actualizacion 2/2, links 2/2, localidades 2/2,
  sucursales 6/6.
- Proxy renderer -> `/api/catalog`: 3 secciones, 36 tarjetas, 0 pedidos de `datos.json`,
  16 pedidos catalogados, imágenes cargando; sin errores de página.
- Portable 1.5.0 empaquetado con userData temporal: arranca SQLite semilla (1.500 productos)
  y responde `/api/catalog/stores` y `/api/catalog/stats`.

## Flujo de publicación

- `catalogo_electron.generar_artefactos()` agrega `database` al manifiesto:
  `catalogo.db.gz` (schema 1, sha256, bytes, productos), y `publicar_artefactos()` lo sube
  antes del manifiesto.
- Main: `instalarBaseCatalogo()` descarga, verifica SHA, descomprime, comprueba cabecera
  SQLite, para el server, reemplaza DB, actualiza sello de versión y reinicia catálogo.
- Si el JSON está al día pero la DB falta/esta vieja, la descarga igual.
- `preparar_electron.py` incluye el runtime, `server.js`, `sucursales.json` y una DB
  semilla de 1.500 productos para abrir sin red; se reemplaza con la DB completa al
  actualizar.

## Publicación 1.5.0

| Edición | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente 1.5.0 | `dist/electron/MarketMax-1.5.0-portable.exe` | 120.665.974 | `18091387bc1bb5915cc41bad79f9924da0e26f9318af501574b5274272250b31` |
| Developer 1.5.0 | `dist/electron/MarketMax-Developer-1.5.0-portable.exe` | 122.594.215 | `46132c4246807242bf422085d6ece444a17c96466249a7348026db27ddf3f67f` |

Se podaron los EXE 1.4.1.

## Cierre del flujo diario (26/12)

- Workflow `actualizar` run `51931053036`: **success**.
- Release `datos-2026-12-26`: incluye `catalogo.db.gz` de **13.850.383 bytes**, manifest
  `database.productos` 51.291, `to_version` `2026-12-26-9682a87556`.
- Prueba real app 1.5.0 portable con userData vacío:
  - arranca con seed 1.500;
  - a los 42 s descarga DB completa y actualiza marker;
  - `/api/catalog/stats` -> 51.291 productos / 10.986 comparables;
  - página servida por la app: 3 secciones, 36 tarjetas, **0 pedidos de `datos.json`**,
    stats `51.291 productos · 10.986 comparables · Actualizado: 2026-12-26`;
  - sin errores de página.
- El fallback JSON sigue disponible si la DB no está lista; no deja pantalla vacía.

Pendiente para la próxima etapa: tiendas activas multi-tenant, manifiestos/jobs por tienda
y recién después el scraper Fravega en modo sombra. Familia/variante quedan como tablas
vacías en la DB para el matcher futuro.
