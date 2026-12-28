# 53 — Loader genérico por tienda y Fravega pública (solo EAN válidos)

## Decisión

Fravega queda **publicada** pero solo con EAN válidos para el loader:
8/12/13/14 dígitos, excluyendo ISBN 978/979. Los productos sin EAN válido
quedan en `sombra/fravega/datos.json.gz` para enriquecimiento o matcher futuro.

Conteos reales (candidato 28/12/2026):

- candidato total: 174.405 productos;
- JSONL público: **93.828** EAN válidos (`FRAVEGA/fravega_catalogo_v1.jsonl`);
- fuera: 80.577 = 79.156 sin EAN + 1.421 con formato inválido/ISBN;
- gate con `politica_ean: solo_validos`: **OK**;
  - ofertas evaluadas: 93.828;
  - `ean_validos`: 1,0; `ean_validos_raw`: 0,538;
  - `filtradas_fuera`: 80.577;
  - nombres 1,0; links 1,0; precios válidos 0,9999;
  - reporte: `logs/sombra/fravega-ean-validos-20261228.json`.

OJO: los 95.249 EAN "válidos" del reporte anterior usaban `^\d{8,14}$` y no
coincidían con `is_valid_ean()` del loader. El número publicable real es 93.828.

La promoción se hizo con `utils/promover_tienda.py --tienda fravega --aplicar`.
`config/tiendas.json`: `modo: publicado`, `politica_ean: solo_validos`.

## Loader genérico

`db/load.py` ya no tiene listas de precios posicionales por tienda:

- `TIENDAS` define archivo, mínimo, campos de precio, link y SKU por tienda.
- Solo carga tiendas activas con `modo: publicado` según config.
- `normalizar_oferta()` convierte el JSONL de cualquier scraper a un dict común.
- `rows` es una lista de dicts; `ofertas` va por tienda y los precios se arman
  recorriendo tiendas.
- Sweep de faltantes, disponibilidad y historial recorren las tiendas cargadas.
- `sincronizar_tiendas()` actualiza `stores` desde config.
- `MM_TIENDAS_CONFIG` permite testear con una config temporal.

Paridad comprobada con las 5 tiendas (mismos JSONL y DB):

- loader viejo: 136.548 productos, 85.241 baneados, 173.241 precios, 69.745 historia;
- loader nuevo: mismos números.

Carga con Fravega pública en copia DB:

- 93.828 filas de precio Fravega, todas con stock y precio;
- 6 tiendas activas en `stores`;
- 227.461 productos en la unión histórica (incluye sobrantes de catálogos viejos).

## Otros cables

- `FRAVEGA/Fravega.py` exporta JSONL con EAN válidos al final del scrape
  (`--jsonl` opcional; default `FRAVEGA/fravega_catalogo_v1.jsonl`; en `--rango`
  no pisa el archivo público).
- `FRAVEGA/*.jsonl` está en `.gitignore` (43 MB): viaja como artifact en CI.
- `utils/build_paquete.py`: `DOCS` sale de tiendas públicas de config; fravega
  incluida en el scan de imágenes.
- `utils/verificar_catalogo.py`: mínimo Fravega 5.000 filas.
- `.github/workflows/actualizar_matriz.yml`: incluye Fravega, timeout scrape 50 min.
- `tests/probar_tiendas_fase2.py`, `probar_gate_sombra.py` y
  `probar_loader_generico.py` actualizados.

## Chequeo cruzado de nombres

Es un heurístico que ya existía solo para **VEA vs COTO**: si comparten EAN pero
los nombres no comparten 2 palabras (o 1 palabra + misma medida), se marca
`Sin confirmar (nombres distintos entre supers)`. Sirve para detectar EAN mal
asociados entre esas dos tiendas. **Fravega no participa** de ese chequeo.

## Desaparecidos

Antes, si un producto no aparecía en ningún JSONL, el bloque de desaparecidos
lo reconsultaba en VEA y podía marcarlo como inexistente. Con una tienda nueva
de exclusivos eso es peligroso cuando su scraper falla: sus productos no están
en `vigentes` y podrían quedar en cuarentena aunque la tienda solo haya fallado.
El loader genérico ahora exige que **todas las tiendas que antes tenían el
producto hayan respondido bien**, y `vigentes` es la unión de todas las tiendas
incluida Fravega.

## Pendientes

- Correr el workflow real de Actions con Fravega y verificar artifacts/paquete.
- No hay enriquecimiento EAN automático todavía; los 80.577 quedan en sombra.
- Fravega en `actualizar.yml` fallback dependerá de la config pública; el camino
  diario es `actualizar_matriz.yml`.
