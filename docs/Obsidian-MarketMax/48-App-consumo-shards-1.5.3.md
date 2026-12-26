# 48 — 1.5.3: la app consume shards por tienda

## Flujo

1. `catalogo_electron.generar_artefactos()` publica, además del global:
   - `catalogo-base.db.gz` (productos, tiendas e índices; sin ofertas/caídas/FTS);
   - 5 `tienda-<sid>-precios.json.gz` con ofertas/caídas/actualización de tienda.
2. El job `publicar` de la matriz publica base + shards + manifiesto.
3. App 1.5.3, en `instalarCatalogoShards`:
   - baja `catalogo-base.db.gz` y los shards de tiendas públicas activas;
   - verifica SHA-256 de cada asset;
   - `catalog/preparar_runtime.js` copia la base, inserta ofertas/caídas/
     actualización y reconstruye `products_fts` con names/brand/links;
   - recién entonces detiene el server, reemplaza `catalogo.db` y reinicia.
4. Si algo falla (asset faltante, JSON inválido, etc.) cae a `instalarBaseCatalogo`
   con la DB global de siempre. La DB global se sigue publicando.

## Verificación

- Base generada: **3.107.198 B** gz (vs DB global 13.9 MB). 5 shards suman ~1.5 MB.
- Assembler con DB global del Release convertida en base + shards reales:
  `products 51.483`, `store_prices 69.957`, `product_caidas 114.881`,
  `actualizacion 5`, `products_fts 51.483`; igual que la global.
- API sobre runtime ensamblado vs global: diff 10.478/10.478, caída 23.800/23.800,
  búsqueda `leche` 643/643, exclusivo VEA 925/925, categorías 278/278; mismo top.
- App 1.5.3 con userData limpio actualizó en **22 s**:
  total 51.489; DB 69.958 ofertas, 114.892 caídas, 5 actualizaciones,
  FTS 51.489; shards temporales eliminados; **sin** warning de fallback global.
- Sin DB global descargada en ese camino.

## Publicación 1.5.3

- Cliente: 120.666.919 B, SHA-256
  `cdfbf14d0826e6e8d5bb2bb16fdece0f87422cdb05e96c40ddb8e51f1bd5d4dd`.
- Developer: 122.592.289 B, SHA-256
  `e674000850b63c62bf7b0da5f88d198f48b55e2ff0fb42ee136c108841e10b64`.
- EXE 1.5.2 podados.

## Siguiente

- Fravega: scraper/datos en sombra y promoción real, sin activar en la
  comparación pública. El gate genérico ya existe.
