# 54 — Plan corregido y conteos EAN por tienda

## Orden decidido (28/12/2026)

1. **Fravega funcionando** en la app y en el pipeline diario.
2. **Mercado Libre**.
3. **Cúspide**.
4. Resolver los problemas de cada una antes de pasar a la siguiente.
5. Recién entonces **radar de tiendas** (Maps/OSM → web → scraper → aviso).
6. Al final evaluar migración de Electron a Rust.

No se agregan más tiendas hasta cerrar 1–4. La cola P0 de [[32-Plan-crecimiento-refactor-tiendas]] queda congelada.

## Ranking: no confundir ofertas con EAN válidos

`Ofertas ComparaYa` es el `product_count` scrapeado por ComparaYa. No implica
EAN único, EAN válido ni disponibilidad. `EAN válido` es después del scrape de
MarketMax, dedupe y filtro de identificador.

Medición al 27/12/2026 sobre `public-latest.db` (5 tiendas) y candidato Fravega
del 28/12:

| Tienda | Ofertas ComparaYa | Productos únicos cargados | Con EAN válido | Observación |
|---|---:|---:|---:|---|
| VEA | 7.437 | 6.346 | 6.081 | 265 claves internas de granel/RefId no son EAN |
| COTO | 38.619 | 38.076 | 38.076 | |
| Jumbo | 19.395 | 14.772 | 14.772 | |
| Carrefour | 8.355 | 7.075 | 7.075 | |
| Átomo | 3.551 | 3.353 | 3.353 | |
| Fravega | 234.272 | 174.405 tras dedupe (233.833 códigos crudos) | **93.828** | fuera: 80.577 = 79.156 sin EAN + 1.421 con formato inválido/ISBN |

Regla EAN actual: 8/12/13/14 dígitos; excluye ISBN 978/979. **Cúspide** es
libros y su SKU es ISBN-13: al entrar hay que aceptar ISBN 978/979 como GTIN
válido. Esa decisión se toma en la fase Cúspide, no ahora.

### Tiendas documentadas todavía sin medir

| Tienda | Ofertas ComparaYa | EAN válidos medidos |
|---|---:|---:|
| Mercado Libre | 202.921 | sin medir |
| Cúspide | 163.576 | sin medir (muestra Store API: 1.000/1.000 ISBN-13; no es conteo final) |
| Dexter | 8.739 | sin medir |
| Rouge | 4.474 | sin medir |
| Cristóbal Colón | 4.456 | sin medir |
| Juleriaque | 3.673 | sin medir |
| Moov | 3.286 | sin medir |
| Beauty24 | 2.734 | sin medir |
| Gaming City | 1.414 | sin medir |
| Puma | 1.346 | sin medir |
| Garmin | 868 | sin medir |
| Portsaid | 862 | sin medir |
| Kosiuko | 737 | sin medir |
| Sweet | 706 | sin medir |
| Lutz Ferrando | 414 | sin medir |
| Bowen | 400 | sin medir |
| Hipermascotas | 375 | sin medir |
| Legacy | 330 | sin medir |
| Old Bridge | 318 | sin medir |
| Wanama | 308 | sin medir |
| Dionisio Díaz | 234 | sin medir |
| Havaianas | 104 | sin medir |
| Parfumerie | sin dato | sin medir |

No se inventa el EAN válido de una tienda que no se scrapeó.

## Fase A — Fravega funcionando

Estado:

- loader genérico, JSONL EAN-válidos, gate `solo_validos` y carga local OK:
  93.828 precios, 6 tiendas activas en copia DB;
- GitHub Actions recibe **403** del GraphQL de Fravega; la IP de Actions está
  bloqueada. No es Chile, no es CORS y no es el loader;
- Fravega quedó en sombra y el matrix en 5 tiendas.

Para dejarla operativa hay que elegir vía de ejecución:

1. **Self-hosted runner en la PC de Mendoza (recomendado)**. La PC ya scrapea
   bien Fravega. El job Fravega corre ahí y sube el JSONL como artifact; el
   publicador sigue en GitHub. Requiere instalar el runner, PC encendida a la
   hora de la tarea. No hay runner registrado hoy.
2. **Worker proxy**. Agregar ruta restringida POST `/api/v2` al Worker de
   Cloudflare y usarla desde Actions. Queda siempre encendido, pero hay que
   desplegar/probar el Worker; hoy solo proxya Átomo.
3. Publicador local que suba JSONL a release/asset y dispare la carga. Más
   piezas y PC encendida; menos limpio que el runner.

No hacer: commitear un JSONL estático de 43 MB (se queda viejo), scrapear la
web de Maps, ni seguir reintentando la misma IP de GitHub.

**Gate de salida Fravega:** ejecución diaria sin 403; artifact JSONL; gate OK;
load 93.828 ofertas EAN-válidas; app/API muestran Fravega; rollback a sombra
documentado.

## Fase B — Mercado Libre

1. API oficial con OAuth/app; sin token `GET /sites/MLA/search` da 403.
2. Probe de atributos (`GTIN`, `EAN`, vendors, variantes).
3. Scraper sombra y muestra 200–300.
4. Medir EAN válido/utilizable y dedupe por publicación.
5. Gate y, si corresponde, publicar solo EAN válidos; resolver acceso desde CI.

## Fase C — Cúspide

1. Es WooCommerce; Store API pública paginada.
2. SKU de libros = ISBN-13; aceptar ISBN 978/979 como GTIN-13.
3. Scraper sombra, dedupe, gate y luego publicar solo válidos.
4. Resolver acceso desde CI antes de activar.

## Fase D — Radar (después de B y C)

- Fuente abierta: OSM/Overpass (POIs, tipo, web, teléfono; ODbL con atribución).
- Google Places API solo como API oficial; no scrapear Maps web. Sus términos
  restringen guardar/exportar contenido fuera del servicio.
- Pipeline: POI → normalizar dominio → detectar plataforma (WooCommerce, VTEX,
  Tiendanube, Shopify, etc.) → probar catálogo → ficha candidata → aviso
  Telegram/app → aprobación humana → scraper sombra → gate.
- La automatización puede descubrir y clasificar; no publica sola una tienda.

## Fase E — Rust

Recién después de radar estable: evaluar Tauri 2 + Rust reemplazando Electron,
portando API/SQLite; no es parte de esta etapa.
