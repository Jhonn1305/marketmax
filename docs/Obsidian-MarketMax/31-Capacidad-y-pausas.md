# 31 — Capacidad para sumar tiendas y detección de pausas

> Evaluación al 2026-12-25. Solo documentación: no se agregaron tiendas ni se cambió el pipeline.

## Base actual medida

- Release de catálogo vigente: `datos-2026-12-24`.
- `datos.json` descomprimido: **41.676.828 bytes** (≈39,7 MiB) para **51.348 productos**.
- Ofertas disponibles en SQLite de la PC maestra: **77.357** (5 tiendas).
- `marketmax-catalogo.zip`: **3.710.431 bytes**; delta diario: **1.056.976 bytes**; historial: 10 shards (~2,9 MB gz).
- La app portable carga todo `datos.json` en memoria y `buscar()` recorre todos los productos por cada consulta
  (`app/public/modo-local.js`, líneas 204-254). No hay índice invertido ni búsqueda server-side.
- El robot diario actual (`actualizar.yml`) corre 5 tiendas con `timeout-minutes: 90`.

## Escenarios con las tiendas de [[30-Regionalidad-tiendas-ComparaYa]]

Estimación **lineal** con `product_count` de ComparaYa, ofertas sin deduplicar EAN. El número real puede ser mayor
si nuestros scrapers capturan más que ComparaYa. No incluye fotos ni historial.

| Escenario | Ofertas totales | Veces actual | `datos.json` est. | Zip est. | Delta est. |
|---|---:|---:|---:|---:|---:|
| Actual, 5 tiendas | 77.357 | 1,0x | 39,7 MiB | 3,5 MiB | 1,0 MiB |
| + 21 P0 nuevas, sin Fravega/Cúspide | 109.462 | 1,4x | 56,2 MiB | 5,0 MiB | 1,4 MiB |
| + 21 P0 nuevas completas | 507.310 | 6,6x | 260,7 MiB | 23,2 MiB | 6,6 MiB |
| + P1 Liontech | 508.259 | 6,6x | 261,1 MiB | 23,2 MiB | 6,6 MiB |
| + P2 (106 tiendas) | 729.508 | 9,4x | 374,8 MiB | 33,4 MiB | 9,5 MiB |
| + P3 (124 tiendas), todo | 1.355.825 | 17,5x | 696,6 MiB | 62,0 MiB | 17,7 MiB |

**Hallazgo clave:** Fravega (234.272 ofertas) y Cúspide (163.576) son **92,5% de las ofertas nuevas P0**.
Sin esas dos, P0 suma ~32 mil ofertas y apenas 1,4x la base actual. No son supermercados: libros y
electrodomésticos cambian el alcance del producto.

## ¿Tenemos capacidad? Semáforo

| Alcance | Veredicto | Motivo |
|---|---|---|
| P0 sin Fravega/Cúspide: 19 tiendas, ~109k ofertas | **Probable con prueba piloto** | 1,4x JSON; el robot y la búsqueda lineal todavía pueden. Medir tiempos y memoria. |
| P0/P1 completo: 27 tiendas, ~508k ofertas | **No recomendado sin cambios** | 261 MiB JSON; 6,6x búsqueda lineal; UI con 27+ tiendas; robot y fotos. |
| Hasta P2: 133 tiendas, ~730k ofertas | **Requiere rediseño** | 375 MiB JSON; 9,4x búsqueda; 10x deltas; 133 scrapers. |
| Todas: 257 tiendas, ~1,36M ofertas | **No cabe en la arquitectura actual** | 697 MiB JSON; 17,5x; búsqueda lineal ~17x; 254 scrapers; memoria y parseo. |

No hay tope duro en GitHub para pasar 62 MiB por asset (límite 2 GiB por archivo). El cuello no es el
almacenamiento de GitHub: es RAM/parseo/búsqueda en la app, tiempo de scraping, mantenimiento y UI.

## Cuellos por capa

1. **Datos en el cliente.** `datos.json` entero se descarga y parsea. Con ~500k ofertas son ~260 MiB;
   en memoria suele multiplicar. `buscar()` itera todos los productos; la búsqueda aproximada hace una
   segunda pasada con distancia de edición. Riesgo de cuelgue/tecleo lento.
2. **Snapshots y deltas.** Pasar de 3,5 MiB a 23–62 MiB por snapshot y 6,6–17,7 MiB por delta diario.
   GitHub no es CDN; subir/bajar decenas de MiB por día para cada cliente no escala a muchos usuarios.
3. **Historial.** Los 10 shards ya pesan ~2,9 MB gz; crecen con catálogo y se cargan al abrir "Ver más".
   Escalando linealmente, decenas de MiB por consulta.
4. **Scrapers.** Los 5 actuales usan implementaciones específicas (VTEX/API/Constructor). 254 tiendas
   nuevas exigen 254 adaptadores, reintentos, anti-bot y monitoreo. `actualizar.yml` tiene timeout 90 min.
5. **UI.** La leyenda "Supermercados a tener en cuenta" y las columnas de comparación crecen con las
   tiendas. 254 chips/columnas no sirven; hay que separar descubrir tiendas de comparar tiendas activas
   y limitar cuántas compiten por pantalla.
6. **Modelo de producto.** El catálogo actual compara por EAN de supermercado. Libros, ropa, tecnología:
   variantes, talles/colores, ISBN/sin EAN, sellers, stock y categorías distintas. Hace falta un modelo
   de oferta más general o limitar tiendas con producto comparable.
7. **Fotos.** Ya son hotlinks. Multiplicar tiendas multiplica CDNs, URLs rotas, CORS/hotlink y tamaño visual.
8. **Cuentas/sync/Telegram.** No es el cuello por cantidad de tiendas; sí por cantidad de usuarios y
   eventos. Worker gratuito: 100k req/día; el maestro actual es de un solo punto.

## Orden recomendado

1. **No cargar todo.** Probar un lote chico de P0 locales (por ejemplo 4–8 con catálogo limpio y EAN),
   midiendo JSON, tiempo de búsqueda, RAM, tamaño de delta y duración de scrape.
2. **Recién después** separar carga por tienda/categoría, lazy load y un índice de búsqueda precalculado
   (trigram/invertido) o búsqueda server-side. Mover snapshots a R2/CDN y limitar tiendas activas en UI.
3. **Fravega y Cúspide** son decisión de producto: si entran, hay que tratar catálogo masivo/no-super;
   si el foco sigue siendo supermercado, no tienen prioridad.
4. **P2/P3 masivos** después del rediseño y de un scraper por lote, no todos en un único job.

## Detección de pausas/caídas

**Caso observado (Coto), 25/12/2026 06:04 ART:**

- `https://www.coto.com.ar/` por HTTP simple: **503**.
- Navegador: 200, título "Coto · Información importante para nuestros clientes".
- Texto: "Volvemos el 25 de Diciembre a las 18 h." y "Pausa programada del servicio de compras online:
  desde el 24 de Diciembre a las 18 h hasta el 25 de Diciembre a las 18 h."
- Estado a documentar: `PAUSED_PROGRAMMED`, reanudar **25/12/2026 18:00 ART**. No tratarlo como "0 productos".
- Hipótesis de Hiper Libertad: cerrado en Mendoza/adquirido por La Anónima. Queda **sin verificar**; su dominio
  redirige a La Anónima. No usarlo como fuente hasta confirmar identidad.

### Diseño propuesto para el pipeline (no implementado)

1. Antes de scrapear, hacer probe a home + endpoint de producto > un estado `store_status` en la base
   maestra `stores` o tabla nueva `store_status`.
2. Campos: `store_id`, `checked_at`, `http_status`, `estado` (`ok`, `paused`, `blocked`, `error`,
   `schema_changed`, `empty`), `pause_until`, `evidence_url`, `snippet`, `last_good_at`,
   `consecutive_failures`, `offers_last_good`.
3. `paused` exige aviso explícito: patrones como `pausa programada`, `volvemos el`, `receso`,
   `cerrado por vacaciones`, `mantenimiento`, `servicio de compras online ... hasta`. Parsear fecha si existe.
   `503` o un catálogo vacío **no** alcanzan para declarar pausa.
4. No pisar el último catálogo bueno. Guardar `last_good_at` y excluir la tienda de comparaciones o
   marcarla "sin datos por pausa"; no borrar precios ni generar falsos "sin oferta".
5. Reintentar el probe; cuando vuelva, exigir catálogo > umbral (p.ej. 50% del último bueno) antes de
   publicar el snapshot nuevo. Alertar si `pause_until` pasó y sigue caída, o si hay N fallos seguidos.
6. Usar HTTP primero; si devuelve 403/429/200 raro, reintentar con Playwright (como se hizo con Coto).
   Separar `blocked` de `paused` y `schema_changed`.
7. Registrar el evento en el reporte diario/Telegram, sin tocar los productos activos.

Implementar esto antes de sumar tiendas evita confundir un fin de semana largo con un catálogo perdido.
