# 44 — Fase 2: shards por tienda y gate de sombra

## Shards de ofertas por tienda

- `catalogo_electron._shards_tiendas()` genera un `.json.gz` por tienda:
  `tienda-<sid>-precios.json.gz`.
- Contenido: `schema`, `layout=offers-by-store`, `tienda`,
  `catalogo_version`, `fecha_datos`, `store`, `actualizacion`, `precios` de esa
  tienda y `caidas` por EAN/ventana de esa tienda.
- No repite `products` ni nombres: el producto global sigue una sola vez en
  el snapshot/DB. Los precios de todas las tiendas ya no son un bloque único.
- `manifest.stores[]` ahora incluye `asset: {name, sha256, bytes}`.
- `publicar_artefactos()` sube esos 5 assets antes del manifiesto.
- Prueba 25/12: VEA 162.622 B, COTO 522.175, Jumbo 366.453, Carrefour 195.754,
  Átomo 107.595; total 1.354.599 B. Cada `precios` coincide con la cantidad de
  ofertas de su tienda y la versión del manifiesto.
- La app 1.5.1 todavía usa la DB global; los shards son la base para descargar
  solo tiendas activas en la próxima iteración.

## Gate de tienda en sombra

`utils/gate_sombra.py` valida un candidato aislado antes de promover una tienda:

```powershell
python -u utils\gate_sombra.py --tienda fravega
python -u utils\gate_sombra.py --tienda fravega --datos sombra\fravega\datos.json
```

Valida:

- tienda presente en `supers`;
- **aislamiento**: el archivo no puede traer otras tiendas en `supers` ni ofertas;
- productos con stock/precio y ofertas totales contra `config.sombra`;
- EAN de 8-14 dígitos, nombres no vacíos, links y precios válidos;
- fecha de actualización y antigüedad máxima;
- deja reporte `logs/sombra/<tienda>-<fecha>.json` con `ok`, métricas,
  umbrales, problemas, hash y bytes del candidato.

`config/tiendas.json` agrega `modo` (`publicado`/`sombra`) y bloque `sombra`
con umbrales. `job_tienda --con-carga` rechaza una tienda en sombra (código 4):
no puede escribir en la base pública. No se agregó ninguna tienda Fravega.

Pruebas:

- `tests/probar_gate_sombra.py`: sintético 600 productos OK; una oferta de otra
  tienda -> falla por no aislado; shard sintético OK.
- COTO real filtrado: 38.005 productos/ofertas, EAN/nombres/links 1.0,
  precios válidos 0,9987, antigüedad 1 día -> gate OK (reporte local).

## Pendiente

- Matriz de scraping con un solo write serializado.
- Consumir los shards por tienda en app/main (hoy sigue DB global).
- Promoción real de Fravega: scraper sombra, reporte gate y recién después
  alta en config/load/DB. No se agregó Fravega.
