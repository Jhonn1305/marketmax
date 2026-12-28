# 32 — Plan de crecimiento: refactor, tamaños y orden de ingreso

> **Actualizado 28/12/2026:** orden vigente en [[54-Plan-corregido-y-conteos-EAN]]: Fravega funcionando → Mercado Libre → Cúspide; no agregar otras; radar y Rust después. Los conteos de “Ofertas” no son EAN válidos.

> Planificación al 2026-12-25. **No se agregó ninguna tienda ni se cambió la app.** Base: [[30-Regionalidad-tiendas-ComparaYa]] y [[31-Capacidad-y-pausas]].

## Qué es refactor

Refactor es **cambiar cómo está organizado el sistema por dentro sin cambiar lo que ve el usuario**. No es reescribir todo ni cambiar funciones. Ejemplos:

- pasar de un `datos.json` gigante cargado entero a consultar solo la tienda/categoría activa;
- cambiar la búsqueda que recorre todos los productos por un índice;
- unificar scrapers distintos detrás de un contrato común;
- agregar estado de tienda (`ok`, `paused`, `blocked`) sin tocar el catálogo visible.

Objetivo: que sumar una tienda no obligue a cargar todas las demás ni a mantener 258 scrapers copiados.

## Base medida (2026-12-24)

- 5 tiendas; 51.348 productos; 77.357 ofertas.
- `datos.json` descomprimido: 41,7 MB (≈39,7 MiB); zip 3,7 MB; delta diario 1,06 MB.
- La app carga y parsea todo el JSON; `buscar()` recorre todos los productos en cada consulta.
- `app/server.js` ya tiene una API de catálogo sobre SQLite (`better-sqlite3`), pero el portable usa el adaptador local con JSON.
- Scrapers actuales: 5; `actualizar.yml` tiene timeout 90 min.

## Tamaño por tienda

**Definición usada:** `tamano_ofertas` = `product_count` de ComparaYa. Para las 5 ya integradas uso la cantidad real de ofertas disponibles en SQLite de MarketMax. Para Parfumerie no hay dato: va al final hasta medirla. No es EAN único: puede haber repetidos o solapamiento entre tiendas.

Archivo completo, 258 filas: `docs/comparaya/tamano-tiendas-2026-12-25.csv` (incluye estimación lineal de JSON y gzip).

### Ranking global: primeras 15

| # | Tienda | Ofertas | Grupo |
|---:|---|---:|---|
| 1 | Fravega | 234.272 | P0 local+envío |
| 2 | Mercado Libre | 202.921 | P3 sin evidencia |
| 3 | Cúspide | 163.576 | P0 local+envío |
| 4 | Provincia Compras | 81.539 | P3 sin evidencia |
| 5 | SBS Librerías | 67.605 | P2 envío sin local |
| 6 | OnCity | 50.128 | P3 sin evidencia |
| 7 | Eneba | 48.546 | P3 sin evidencia |
| 8 | Coto Digital | 38.619 | P0 ya integrada |
| 9 | Easy | 26.348 | P3 sin evidencia |
| 10 | Jumbo | 19.395 | P0 ya integrada |
| 11 | Farmacity | 16.268 | P3 sin evidencia |
| 12 | Yenny El Ateneo | 13.093 | P3 sin evidencia |
| 13 | Newsport | 9.481 | P2 envío sin local |
| 14 | Kinderland | 8.930 | P2 envío sin local |
| 15 | FarmaOnline | 8.785 | P2 envío sin local |

Mercado Libre, Provincia Compras, OnCity, Eneba y Easy están en P3 (sin evidencia local/envío revisada); no entran en la cola hasta revisión. SBS, Newsport, Kinderland y FarmaOnline están en P2: envío sin local.

### Cola propuesta: P0 nuevas, de mayor a menor

Las 5 actuales ya están. Esta es la cola para agregar de a una:

| Orden | Tienda | Ofertas | Categoría |
|---:|---|---:|---|
| 1 | Fravega | 234.272 | Tecnología / electrodomésticos |
| 2 | Cúspide | 163.576 | Libros |
| 3 | Dexter | 8.739 | Moda / calzado |
| 4 | Rouge | 4.474 | Perfumería / cosmética |
| 5 | Cristóbal Colón | 4.456 | Moda / calzado |
| 6 | Juleriaque | 3.673 | Perfumería / cosmética |
| 7 | Moov | 3.286 | Moda / calzado |
| 8 | Beauty24 | 2.734 | Perfumería / cosmética |
| 9 | Gaming City | 1.414 | Tecnología / gaming |
| 10 | Puma | 1.346 | Deportes / moda |
| 11 | Garmin | 868 | Tecnología / wearables |
| 12 | Portsaid | 862 | Moda / calzado |
| 13 | Kosiuko | 737 | Moda / calzado |
| 14 | Sweet | 706 | Moda / calzado |
| 15 | Lutz Ferrando | 414 | Óptica |
| 16 | Bowen | 400 | Moda / calzado |
| 17 | Hipermascotas | 375 | Mascotas |
| 18 | Legacy | 330 | Moda / calzado |
| 19 | Old Bridge | 318 | Moda / calzado |
| 20 | Wanama | 308 | Moda / calzado |
| 21 | Dionisio Díaz | 234 | Neumáticos |
| 22 | Havaianas | 104 | Moda / calzado |
| 23 | Parfumerie | sin dato | Perfumería / cosmética |

**Advertencia:** Fravega + Cúspide = 397.848 ofertas, 92,5% de la cola P0 nueva. Son libros/tecnología, no supermercados. Si MarketMax sigue siendo comparador de supermercado, hay que decidir si entran; si entran, son la primera prueba de carga real.

## Opciones para RAM, parseo y búsqueda

| Opción | Qué resuelve | Pro | Contra | Veredicto |
|---|---|---|---|---|
| **1. Shards por tienda + carga de tiendas activas** | Datos: no cargar las 258; cada tienda = archivo aparte; el cliente carga solo activas | Menos RAM; conserva offline; encaja con checkboxes de tiendas | Una tienda gigante (Fravega ≈120 MiB JSON est.) sigue siendo mucho; comparar requiere fusionar activas; UI debe limitar activas | **Base necesaria**, no suficiente sola para empezar por Fravega |
| **2. Índice de búsqueda precalculado** (trigram/invertido o MiniSearch/FlexSearch offline) | Elimina el recorrido lineal de `buscar()` | Búsqueda rápida; offline; se puede construir por tienda | Índice ocupa espacio; hay que construirlo y versionarlo; no reduce el parseo del catálogo si se carga todo | **Complemento obligatorio** |
| **3. SQLite local + FTS5 en backend** (reusar/portar `app/server.js`, que ya usa better-sqlite3) | Búsqueda, filtro, orden y paginado en SQL; el renderer no recibe millones de objetos | Aguanta tiendas grandes; no parsea JSON gigante; API actual se puede mantener; offline; FTS5 | Refactor real: empaquetar DB, migraciones, endpoints locales, actualizaciones/deltas | **Recomendada para empezar por las más grandes** |
| **4. Búsqueda online Worker/D1/R2** | Consultas server-side; escala a móvil y muchos usuarios | Cliente liviano; escalable | Pierde offline; cuotas/costos; auth/CORS; más infraestructura | Para web/móvil futuro, no para el portable ya |
| **5. Recortar alcance/categorías** (solo supermercado o rubros relevantes) | Evita el 92,5% del peso de Fravega/Cúspide | Inmediato y barato | Decisión de producto; no sirve si se quiere comparador general | Plan B si el foco sigue siendo supermercado |
| **6. Snapshots R2/CDN + shards de distribución** | Descarga y rate limits; no RAM local | Menos dependencia de GitHub; CDN; assets por tienda | No arregla parseo/búsqueda; suma infraestructura | **Complemento de distribución** |

### Lectura corta

- **Shards por tienda + índice** sirve para las tiendas chicas/medianas, pero Fravega (~120 MiB de JSON estimado) y Cúspide (~84 MiB) siguen pesando en un renderer que las parsee enteras.
- **SQLite/FTS local** es la opción más coherente con “empezar por la más grande”: 234k ofertas no tiene por qué vivir como objetos JS.
- **Opciones 3 + 1 + 6** juntas: SQLite/FTS para consultar, fuentes por tienda para actualizar, R2 para distribuir.
- **Opción 4** recién cuando exista web/móvil; no es el primer paso para el portable.

## Opciones para scrapeo

1. **Contrato único de scraper**: `detectar_plataforma`, `listar_productos`, `mapear_producto`, `verificar`. Adaptadores genéricos por plataforma (VTEX, Tiendanube, Shopify, WooCommerce, API propia) y custom solo cuando haga falta. Hoy son 5 implementaciones particulares.
2. **Un job por tienda**: matriz/lotes en Actions o ejecución local; timeout por tienda; reintentos con backoff; no un único job de 254 tiendas. `actualizar.yml` tiene 90 min para 5.
3. **Incremental**: descubrir catálogo completo una vez; después actualizar precios/stock de los EAN conocidos. Un scrape completo de Fravega cada día no es lo mismo que refrescar 234k precios existentes.
4. **Probe de estado antes de scrapear** (ver [[31-Capacidad-y-pausas]]): pausa explícita → no tocar último catálogo bueno; bloquear/errar ≠ catálogo vacío.
5. **Cuotas y respeto**: concurrencia por dominio, User-Agent, cache, no bypass de anti-bot; preferir API/feed oficial si existe.
6. **QA por tienda**: cobertura esperada vs. `product_count`, EAN utilizable, fotos, tiempo, tasa de error; un 0% de productos no se publica sin explicación.

## Plan consolidado

### Fase 0 — Esta etapa (documentación)

- Lista de 258 filas priorizada.
- Tamaño de cada tienda en `tamano-tiendas-2026-12-25.csv`.
- Cola P0 de mayor a menor.
- Sin cambios de app.

### Fase 1 — Refactor mínimo antes de agregar la primera

1. **Modelo de tienda/datos**: catálogo por tienda + manifiesto con tamaño, hash, estado.
2. **Backend de búsqueda local**: SQLite/FTS5 (opción 3); conservar el contrato `/api/products`, `/api/product_links`, `/api/stores` para no reescribir toda la UI.
3. **Límite de tiendas activas**: comparar solo tiendas activas; búsqueda sobre catálogo activo; UI con selector/buscador de tiendas. No 258 columnas.
4. **Estado/pausas** + adaptador de scraper + job por tienda.
5. **Distribución**: snapshots/deltas por tienda; R2/CDN cuando el tamaño lo justifique.

**Gate de salida:** búsqueda y arranque medidos con baseline; agregar una tienda no bloquea la app ni obliga a cargar las demás.

### Fase 2 — Ingreso uno por uno, mayor a menor

Orden P0: **Fravega → Cúspide → Dexter → Rouge → Cristóbal Colón → Juleriaque → Moov → Beauty24 → Gaming City → Puma → Garmin → Portsaid → Kosiuko → Sweet → Lutz Ferrando → Bowen → Hipermascotas → Legacy → Old Bridge → Wanama → Dionisio Díaz → Havaianas → Parfumerie**.

Para cada tienda:

1. Implementar/adaptar scraper y verificar muestra.
2. Descargar catálogo a un shard/DB; medir ofertas, JSON/DB, gzip, tiempo de scrape y p95 de búsqueda.
3. QA de EAN, fotos, duplicados y nombres.
4. Recién con el gate verde, pasar a la siguiente.

**Gate por tienda (propuesta a calibrar):** cobertura dentro de ±10% del tamaño esperado o diferencia documentada; 0 errores de parseo; búsqueda p95 < 300 ms; sin aumento de arranque/RAM por encima del baseline acordado. Si falla, no se agrega la siguiente.

### Fase 3 — Después de P0

- P1 Liontech cuando se confirme envío.
- P2 (106) y P3 (122) solo después de revisión manual y de que la cola P0 esté estable.
- La tabla global ya tiene el orden de tamaño para todo; no autoriza P2/P3 por sí sola.

## Decisiones pendientes

1. ¿Aprobamos **SQLite/FTS local** (recomendado) o primero shards JSON + índice?
2. ¿MarketMax sigue siendo de **supermercado/productos comparables** o pasa a comparador general? Esto define si Fravega/Cúspide entran primero o se excluyen.
3. ¿Se agrega R2/CDN ahora o después del primer refactor?

No se implementó el refactor ni se agregó Fravega/Cúspide ni ninguna tienda nueva en esta etapa.
