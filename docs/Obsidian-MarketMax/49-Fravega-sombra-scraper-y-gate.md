# 49 — Fravega en sombra: scraper GraphQL y gate real

## Scraper

`FRAVEGA/Fravega.py` usa el GraphQL público de Fravega:

- endpoint `POST https://www.fravega.com/api/v2`;
- `items(filters, presentationFilters, pagination, sorting)` con `gtin { ... on EAN { number } }`,
  title/slug/brand, pricing (sale/list/discount), stock.availability, seller,
  images y categorización;
- `pagination.from` es índice de página (no offset); `size=100`;
- ventana máxima ~1000 resultados por consulta. Se particiona por precio en
  bandas (0..10000, ..., 1e12) y se parte a la mitad si el total >1000;
- dedupe por `code`; luego agrupa por EAN y se queda con la oferta más barata
  disponible; los productos sin GTIN usan clave `SIN-EAN-<code>` para que el
  gate los mida, no para comparar;
- salida: `sombra/fravega/datos.json.gz` (ignorada por git).
- No usa cookies/sesión ni toca la DB pública.

Scrape completo (27/12 23:50→28/12 00:08, 1127,5 s, workers 4):

- 233.833 códigos raw;
- 174.405 productos candidatos;
- 154.677 códigos con GTIN (antes de dedupe), 79.156 sin GTIN;
- 59.428 duplicados de EAN resueltos;
- `datos.json.gz` 28.823.270 B.

## Gate real

`config/tiendas.json`: Fravega `modo:sombra`, `etapas:["fravega"]`,
`activo:true`. La cadena diaria excluye etapas sombra; `job_tienda --con-carga`
devuelve 4 y no carga a la base pública. `cadena.ETAPAS` tiene `fravega`, pero
sin `--solo` queda filtrado.

Gate full:

- productos/ofertas 174.405; nombres 1.0; links 1.0; aislamiento OK;
- EAN válidos **0.5461** (< 0.95) → **FALLA**;
- precios válidos 0.9999 tras subir `max_precio` a $20M (el tope de $2M
  bloqueaba electrodomésticos legítimos; absurdos > $99M quedan fuera).

`utils/promover_tienda.py` exige gate OK + hash del candidato + reporte fresco
y `modo:sombra`; sin `--aplicar` es dry-run. Con el full devuelve 1 y no toca
config. **Fravega sigue en sombra**, no aparece en DB/API/app/release público.

## Workflow manual

`fravega_sombra.yml`: workflow_dispatch, Python 3.12, scraper + gate,
artifacts `fravega-sombra-<run_id>` (candidato y reporte, 14 días). No corre por
schedule; no usa secretos; no publica.

## Pruebas

- Banda 300k–305k: 884 códigos, 588 productos, EAN 0.5714 → gate falla.
- Full: gate falla por EAN; promoción bloqueada; `config` sigue sombra.
- `job_tienda --listar` muestra fravega; `--tienda fravega --con-carga` sale 4.
- `tests/probar_tiendas_fase2.py` y `tests/probar_gate_sombra.py`: OK con
  5 tiendas públicas + Fravega sombra.

## Pendiente

- Subir cobertura EAN de Fravega (detalle u otra fuente) para pasar el gate.
- Integración real de carga pública (load.py sigue con las 5 tiendas) cuando se
  decida activar; no se hizo en este bloque.
- Promoción pública real: hoy el script solo cambia el modo de config si el gate
  pasa; la carga pública de Fravega no está cableada.
