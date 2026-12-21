# 03 — Datos y scrapers

## Supermercados

| Super | Código / fuente | Archivo de catálogo | Estado local (21/12) |
|---|---|---|---|
| VEA | `VEA/VEA.py`, `VEA_promotions.py`; VTEX con segmento/localidad | `VEA/vea_catalogo_v4.jsonl` (19,4 MB) | 13/12; `vea_session.json` presente |
| COTO | `COTO/COTO.py`; API pública Constructor (`ac.cnstrc.com`), browse por `group_id`, raíz `categoria` | `COTO/coto_catalogo_v1.jsonl` (12,4 MB) | 13/12; `.estado.json` del 16/12; ver incidente abajo |
| Jumbo | `JUMBO/Jumbo.py`, `Jumbo_promotions.py` | `JUMBO/jumbo_catalogo_v1.jsonl` (6,1 MB) | 16/12; `jumbo_session.json` presente |
| Carrefour | `CARREFOUR/Carrefour.py`, `carrito.py`, `verificar_web.py`; GraphQL y sesión de sucursal | `CARREFOUR/carrefour_catalogo_v1.jsonl` (9,9 MB) + promociones | 16/12 |
| Átomo | `ATOMO/Atomo.py`; Worker/cola de reintentos | `ATOMO/atomo_catalogo_v1.jsonl` (1,4 MB) | 16/12; Actions actualizó a las 07:10 UTC del 21/12 (commit `2e7c86a`) pero el archivo local no se descargó |

Los catálogos locales están desactualizados respecto del Release público. La fuente vigente para el paquete es el Release de GitHub, no la copia local.

## Base local al 21/12

Lectura de solo lectura de `db/marketmax.db` (296 MB; última escritura 16/12 19:11):

| Tabla | Filas |
|---|---:|
| `products` | 105.200 |
| `store_prices` | 149.159 |
| `price_history` | 947.843 |
| `sepa_checks` | 54.723 |
| `stores` | 5 |
| `users` | 2 |
| `watchlist` | 13 |

Stock local por super (filas con `available=1`):

| Super | Con stock / filas |
|---|---:|
| Átomo | 3.394 / 3.603 |
| Carrefour | 7.742 / 33.407 |
| COTO | 38.265 / 39.321 |
| Jumbo | 18.816 / 21.679 |
| VEA | 7.042 / 51.149 |

El paquete vigente `version.json` dice **51.986 productos**, fecha de datos **2026-12-20**, generado **2026-12-21T00:53:30Z**. No confundir las 105.200 filas crudas de la base local con los 51.986 productos publicados.

## SEPA y calidad

- `sepa_checks` es la tabla nueva del chequeo SEPA; `db/esquema.py` migra automáticamente.
- El catálogo Carrefour ahora lee `IsAvailable` con sesión de sucursal, por eso el stock puede ser menor que el catálogo general.
- La regla de redondeo de centavos, productos sin nombre, cuarentena y revisión de EAN están explicadas en las notas históricas `docs/archivo/ESTADO/`.
- El monitor local usa `monitor/precios_base.json`, `monitor/estado.json` y `monitor/cambios.jsonl`; no tocar esos archivos al ordenar.

## Incidente de COTO

El 20/12 apareció en la web de COTO un aviso de:

> «actividades inusuales que podrían afectar la seguridad informática… suspendimos preventivamente… compras online».

No hay prueba de que MarketMax fuera la causa. Lo investigado:

- El scraper nuevo consulta **GET de solo lectura** a `ac.cnstrc.com` (Constructor), no al sistema de compras.
- Una corrida completa consultó **1.027 páginas** en unos 21 s con 12 conexiones en paralelo.
- El scraper viejo hacía unas 60 páginas por pasada con hasta 3 reintentos por corrida.
- No se hizo login, carrito, compra, POST de escritura ni se accedió a cuentas de COTO.
- El aviso es de seguridad informática, no de rate limiting. La causa no la sabemos.

**Precaución vigente:** no mandar más tráfico a COTO sin aclaración. No se desactivaron el monitor local ni el workflow `Actualizar precios`. Ver [[07-Operacion-local]] y [[13-Pendientes]].
