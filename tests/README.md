# Tests y diagnósticos

Scripts sueltos que se usaron para descubrir cómo funciona VEA y COTO, y para
diagnosticar precios raros. **No forman parte del pipeline** — eso está en
`VEA/`, `COTO/` y `db/`.

La mayoría se escribió para una pregunta puntual y ya cumplió su función. Se
guardan porque documentan *cómo* se descubrió el comportamiento de las APIs.

## Regla para agregar cosas acá

Si escribís un script para averiguar algo, va en la subcarpeta que corresponde y
sumás una línea en este README con la pregunta que responde. Si el script pasó a
ser parte del funcionamiento normal, subilo a `VEA/`, `COTO/` o `db/`.

---

## `tests/vea/` — API de VEA

Preguntas que respondieron estos scripts, agrupadas por tema:

### Cómo obtener descuentos (el hallazgo principal)

| Archivo | Para qué sirvió |
|---|---|
| `test_search_promotions.py` | Primer intento contra `/_v/search-promotions`. Resolvió el formato del POST `{seller, skus}`. |
| `test_search_promotions_get.py` | Confirmó que GET devuelve **405**: sólo acepta POST. |
| `test_search_promotions_post.py` | Probó el body sin `seller` → **404 not_found**. |
| `test_promotions_batch.py` | Midió el tamaño máximo de lote (2000). Arriba de 3000 da 504. |
| `test_batch_size.py` | Variante del anterior, afinando el límite. |

### Por qué el precio de la web no coincidía

| Archivo | Para qué sirvió |
|---|---|
| `test_teasers.py` | `teasers` del `commertialOffer` venía **vacío** siempre → el descuento no está ahí. |
| `decode_segment.py` | Decodificó el JWT `vtex_segment`. Ahí están `channel: 34` y el `regionId`. |
| `vea_region.py`, `vea_region_probe.py` | Buscaron cómo se obtiene el `regionId` de la URL. |
| `vea_region_final.py` | La versión que funcionó: regionId desde el segmento. |
| `vea_region_multi.py` | Comparó varias regiones contra el mismo producto. |
| `vea_session_region.py` | Región sacada desde una sesión logueada. |
| `test_region_price.py` | **Clave**: el `Price` del `catalog_system` no cambia con ni sin `regionId`. |
| `test_simulacion_logged.py` | Simulación de carrito logueada. Devolvió el `Price` base, sin descuentos. |
| `test_descuento.py`, `test_descuento_v2.py` | Dos enfoques de extraer el descuento del HTML. No prosperaron. |

### Diagnóstico de un producto puntual

Estos se usaron cuando un precio no cerraba. Todos reciben un `productId`/`ean`
y comparan el JSONL contra VEA en vivo.

| Archivo | Para qué sirvió |
|---|---|
| `debug_precio_9743.py` | Caso 9743: precio distinto entre SSR y API. |
| `debug_promo_producto.py` | Muestra JSONL vs `catalog_system` fresco de un producto. |
| `debug_teasers_ssr.py` | Buscó `teasers` en el HTML server-side. |
| `diag_10.py` | Volcado de 10 productos con `Price` y `ListPrice`. |
| `diag_items.py` | Detectó que un producto multi-SKU guardaba `price` de un item y `item_id` de otro. |

### Experimentos con otros métodos

| Archivo | Para qué sirvió |
|---|---|
| `captura_red_vea.py` | Capturó el tráfico del navegador para ver qué pedía la web. |
| `captura_teaser.py` | Lo mismo, apuntando a los `teaser`. |
| `probe2.py`, `probe_vea_velocidad.py` | Midieron latencia para elegir `MAX_WORKERS`. |
| `benchmark_workers_vea.py` | Comparó 8/16/32/64 workers. Ganó 32 (7,68 s para 51 páginas). |
| `bruteforce.py` | Intentó adivinar el endpoint de promos antes de encontrarlo. |
| `debug_bloqueo_ip_vea.py` | Diagnosticó un bloqueo por exceso de requests. |
| `test_vea_masivo.py`, `test_vea_precio.py`, `test_alfajor_proceso.py` | Pruebas de volumen con un producto de referencia. |

---

## `tests/coto/` — API de COTO

COTO usa Oracle Endeca. Las claves se arman con navegación, no con una API simple.

| Archivo | Para qué sirvió |
|---|---|
| `probe_coto_api.py` | Encontró el endpoint `browse`. |
| `probe_coto_estructura.py` (y `2`, `3`) | Describieron la forma del JSON de respuesta. |
| `probe_coto_navs.py` | Mapeó los filtros de navegación (`navs`). |
| `probe_coto_tree.py` | Árbol de categorías. |
| `Verificacion_coto.py` (y `_amplia`, `_diversa`) | Compararon precios scrapeados contra la web real. |
| `coto_stats.py` | Estadísticas del catálogo (cuántos con precio, con stock). |
| `Disponibilidadjson.py` | Revisó el campo de disponibilidad. |

---

## `tests/db/` — base de datos y validación

| Archivo | Para qué sirvió |
|---|---|
| `test_un_producto.py` | Flujo completo de un EAN: JSONL → base. |
| `test_simulation_api.py` | Comparó la simulación de carrito contra la base. |
| `debug_comparativo.py`, `debug_html.py` | Volcado de la comparación VEA/COTO. |
| `debug_tostador.py`, `debug_tostador_final.py`, `test_tostada.py` | Caso tostador Ilko: precio base 14990, promo -25%. |
| `debug_vea.py`, `debug_vino.py`, `debug_alfajor.py`, `debug_blocks.py` | Casos puntuales de productos con precio raro. |
| `debug_curl_profundo.py`, `test_curl_10.py`, `test_curl_cffi.py`, `test_curl_logged.py` | Compararon `urllib`, `curl_cffi` y sesión logueada. |
| `test_concurrency.py`, `test_thread_limit.py` | Cuántos workers aguanta VEA antes de bloquear. |
| `test_isearch_stock.py`, `test_carrito_stock.py` | Stock real vs el que informa la API. |
| `test_region_bug.py` | Reprodujo un bug de precios con `regionId`. |
| `test_discount_playwright.py`, `test_tostadora_playwright.py`, `test_playwright.py` | Intentos con navegador real. Descartados por lentos. |
| `test_urllib_headers.py`, `test_html_extract.py` | Qué headers hacen falta y cómo parsear el HTML. |
| `hunt_prices.py`, `hunt_favinco.py` | Buscaron productos por marca/precio. |
| `buscar_descuento.py`, `buscar_etiqueta.py`, `buscar_etiqueta_curl.py` | Localizaron el descuento en el HTML antes de encontrar el endpoint. |

---

## `tests/mantenimiento/` — bugs resueltos

Scripts usados durante la corrección de precios acumulados (promos aplicadas
varias veces) y del problema de productos que desaparecían del catálogo.

| Archivo | Para qué sirvió |
|---|---|
| `probe_params.py` | **El hallazgo**: sin cookie `vtex_segment`, VEA devuelve `$1000`/sin stock; con ella, `$990`/con stock. |
| `probe_providencia.py` | Comparó el HTML del producto contra la API. |
| `probe_isearch.py` | Verificó que la búsqueda devuelve el precio que pinta la web. |
| `compare_indices.py`, `compare_indices2.py` | `catalog_system` vs `intelligent-search`, producto por producto. |
| `probe_scrape.py`, `probe_fase_a.py`, `probe_fase_a2.py` | Demostraron que la fase A ve los productos sin stock pero la fase C los filtra. |
| `refetch_flagged.py` | Reconsultó los 68 flaggeados contra VEA y les recuperó el precio. |
| `restore_flagged.py` | Restauró precios que se habían borrado por error. |
| `verify_base.py`, `verify_db.py`, `check_prices.py` | Verificaciones de precios base y estado de la base. |
| `test_recovery.py` | **Test de regresión**: quita productos del JSONL y confirma que `load.py` los recupera de VEA. |
| `test_recovery_setup.py` | Prepara el estado para el test anterior. |
| `cleanup_test_user.py`, `cleanup_all_tests.py` | Borran usuarios de prueba de la base. |

---

## Cómo correr un test

Casi todos se ejecutan igual, desde la raíz del proyecto:

```powershell
D:\Python\python.exe tests\vea\test_region_price.py
D:\Python\python.exe tests\mantenimiento\verify_db.py
```

Algunos necesitan argumentos (productId, EAN). Se ven al principio del archivo.

**Ojo:** los de `tests/vea/` consultan VEA en vivo. Algunos hacen muchos requests
y pueden disparar un bloqueo temporal de IP.
