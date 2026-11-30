# Tests y diagnósticos

Scripts sueltos que se usaron para descubrir cómo funciona VEA y COTO, y para
diagnosticar precios raros. **No forman parte del pipeline** — eso está en
`VEA/`, `COTO/` y `db/`.

> **Consolidado el 30/11/2026.** Había 88 scripts con mucha repetición
> (variantes del mismo experimento). Quedaron 46, agrupados. El histórico
> completo está en `D:\Backups\marketmax_tests_2026-11-30_1419.zip`.

## Herramientas de uso diario (viven en `scripts/`)

Estas **no** son tests: son lo que se usa cuando algo no cuadra.

| Herramienta | Para qué |
|---|---|
| `scripts/verificar_base.py` | Estado de la base o de un EAN puntual. `--buscar <texto>` busca por nombre. |
| `scripts/reconsultar_flags.py` | Vuelve a preguntarle a VEA por los productos marcados "Flag:". Sin `--aplicar` no toca nada. |
| `scripts/sonda_vtex.py` | Sonda genérica para cualquier VTEX (VEA, Jumbo, Carrefour). Subcomandos: `info`, `contar`, `segmento`, `promos`, `bloqueo`. |

## Regla para agregar cosas acá

Si escribís un script para averiguar algo, va en la subcarpeta que corresponde y
sumás una línea en este README con la pregunta que responde. Si el script pasó a
ser parte del funcionamiento normal, subilo a `VEA/`, `COTO/`, `db/` o `scripts/`.

**Antes de crear uno nuevo, fijate si `scripts/sonda_vtex.py` ya lo cubre.**

---

## `tests/vea/` — API de VEA (14)

### Consolidados

| Archivo | Absorbe a | Qué hace |
|---|---|---|
| `vea_probe.py` | `vea_region_final`, `vea_region_multi`, `decode_segment`, `probe2` | `region` obtiene el regionId, `segmento` decodifica la cookie, `contar` compara los dos índices. |

### Hallazgos que siguen vivos

| Archivo | Para qué sirvió |
|---|---|
| `test_promotions_batch.py` | **El base**: body exacto `{"seller","skus"}` del POST a `/_v/search-promotions`, y cómo parsear `promotions.generic.promotions[skuId]` con `effectiveDiscount`. GET devuelve 405. |
| `debug_promo_producto.py` | La herramienta de diagnóstico: JSONL vs `catalog_system` en vivo vs promo de ese SKU. |
| `test_teasers.py` | `teasers` del `commertialOffer` venía **vacío** siempre → el descuento no está ahí. |
| `debug_precio_9743.py` | Patrón para buscar `"price":` en el HTML SSR con contexto. Útil como plantilla. |
| `debug_bloqueo_ip_vea.py` | Heurística de bloqueo por tamaño del HTML. **Base del detector de `sonda_vtex.py`.** |
| `bruteforce.py` | `find_max(fn, start, limit, pause)`: búsqueda exponencial + binaria. Sirve para cualquier techo de concurrencia. |
| `test_simulacion_logged.py` | Simulación de carrito con sesión. Da `priceTags` y el % de descuento real. |
| `test_vea_masivo.py` | Búsqueda por término mostrando `unitMultiplier`, `Price`, `ListPrice`, `spotPrice`, `Installments`. |

### Diagnóstico puntual

| Archivo | Para qué |
|---|---|
| `debug_precio_9743.py` | Caso 9743: precio distinto entre SSR y API. |
| `debug_promo_producto.py` | Muestra JSONL vs `catalog_system` fresco. |

---

## `tests/coto/` — API de COTO (3)

COTO usa Oracle Endeca. Las claves se arman con navegación, no con una API simple.

| Archivo | Para qué sirvió |
|---|---|
| `probe_coto_estructura3.py` | Aísla un record real por EAN del JSON de Endeca. **El más útil del grupo.** |
| `coto_stats.py` | Estadísticas del JSONL: total, con precio, con stock, prefijos de EAN, min/med/max. |
| `Verificacion_coto_diversa.py` | Semántica de stock por búsquedas `Ntt` (no depende de navs reasignados). |

> **Ojo:** `N-m17c6b` hoy es "Comidas Congeladas". Cualquier script que navegue
> por navs fijos está roto. Por eso el scraper pide el catálogo sin categoría.

---

## `tests/db/` — base de datos y validación (23)

| Archivo | Para qué sirvió |
|---|---|
| `test_region_bug.py` | Reprodujo el bug de precios con `regionId`. |
| `test_concurrency.py`, `test_thread_limit.py` | Cuántos workers aguanta VEA antes de bloquear. `test_thread_limit` hace búsqueda binaria del techo. |
| `test_curl_cffi.py`, `test_curl_logged.py`, `test_urllib_headers.py` | Compararon `urllib`, `curl_cffi` y sesión logueada. **Base para Carrefour.** |
| `test_isearch_stock.py`, `test_carrito_stock.py` | Stock real vs el que informa la API. |
| `test_un_producto.py` | ⚠️ Flujo completo de un EAN. **ESCRIBE en el JSONL y en la base** — no correr contra producción. |
| `test_simulation_api.py`, `debug_comparativo.py` | Comparación VEA/COTO. |
| `debug_html.py`, `test_html_extract.py` | Cómo parsear el HTML del producto. |
| `debug_vea.py`, `debug_vino.py`, `debug_alfajor.py`, `debug_blocks.py`, `test_tostada.py` | Casos puntuales de productos con precio raro. |
| `hunt_prices.py`, `hunt_favinco.py` | Buscaron productos por marca/precio. |
| `buscar_descuento.py`, `buscar_etiqueta_curl.py` | Localizaron el descuento en el HTML antes de encontrar el endpoint. |
| `test_curl_logged.py`, `debug_curl_profundo.py` | Comparación de profundidad con distintos clientes. |

---

## `tests/mantenimiento/` — operación (6)

| Archivo | Para qué sirvió |
|---|---|
| `probe_providencia.py` | Compara HTML del producto (JSON-LD, `__STATE__`) vs API. Plantilla para scrapear HTML. |
| `probe_fase_a2.py` | Demostró que la fase A ve los productos sin stock y la fase C los filtra. |
| `compare_indices.py` | `catalog_system` vs `intelligent-search`, producto por producto. |
| `cleanup_all_tests.py` | Borra usuarios de prueba. |
| `test_recovery.py` | **Test de regresión**: quita productos del JSONL y confirma que `load.py` los recupera. ⚠️ Toca el JSONL real. |
| `verify_base.py` | Consulta VEA en vivo por productId (lo que no da el JSONL). |

---

## Para los supermercados que faltan

| Supermercado | Motor | Qué usar |
|---|---|---|
| **Jumbo** | VTEX, sin anti-bot | `scripts/sonda_vtex.py info/contar`. Para el scraper: `VEA.py` casi sin cambios (dominio y `sc`). |
| **Carrefour** | VTEX + Cloudflare Turnstile | `sonda_vtex.py bloqueo --impersonate chrome`. Lógica de `test_curl_cffi.py`. **Saltear la categoría "Test Category" (id 1).** |
| **Átomo** | PrestaShop | No es VTEX. Usar el patrón de `probe_providencia.py` (JSON-LD) y `debug_precio_9743.py` (regex sobre HTML). |

## Cómo correr un test

Casi todos se ejecutan igual, desde la raíz del proyecto:

```powershell
D:\Python\python.exe scripts\sonda_vtex.py info --dominio www.jumbo.com.ar
D:\Python\python.exe tests\vea\vea_probe.py segmento
D:\Python\python.exe tests\mantenimiento\verify_base.py
```

**Ojo:** los de `tests/vea/` consultan VEA en vivo. Algunos hacen muchos requests
y pueden disparar un bloqueo temporal de IP.
