# 22 — Fotos del catálogo: cobertura completa

> Release **`datos-2026-12-22-fotos2`** publicado. Catálogo `2026-12-22-213d9f1877`.

## Resultado

| | Antes | Después |
|---|---:|---:|
| Productos con foto | 23.740 / 51.853 (45,8%) | **51.853 / 51.853 (100%)** |
| Ofertas disponibles con producto con foto | 42.061 / 70.430 (59,7%) | **70.430 / 70.430 (100%)** |
| COTO | 21,9% por ganador | **100%** |
| Átomo | 50,8% por ganador | **100%** |
| VEA | 89,5% por ganador | **100%** |
| Jumbo / Carrefour | 100% | **100%** |

La cobertura se mide por producto con oferta disponible, no por ganador: una foto sirve para todas las tiendas que ofrecen ese EAN.

## Por qué faltaban

- **COTO:** `COTO.py::_imagen` solo miraba `images`, `media` y `multimedia`. Constructor devuelve `image_url`, `product_large_image_url` y `product_medium_image_url` como campos escalares. Se corrigió el helper. Además, `build_paquete.py` ahora completa desde el link `R-<record_id>` la URL oficial del CDN `static.cotodigital3.com.ar`; eso completó **26.467** productos sin depender de la tienda, que devuelve 503 en la ficha HTML. Otros **1.644** compartían foto por EAN con VEA/Jumbo/Átomo.
- **Átomo:** el regex anterior esperaba `data-src="..."` sin espacios. PrestaShop manda la foto real en `data-full-size-image-url = "..."`; el regex agarraba un logo/default posterior. Corregido en `Atomo.py`: el JSONL pasó de 91 fotos (varias placeholder) a **3.263 de 3.340** productos con foto real. Las 77 restantes no tienen foto en el listado y no hay oferta disponible que quede sin foto en el catálogo publicado.
- **VEA:** dos productos no estaban en el JSONL (`Mix De Pimientos Y Cebolla` y `Galletas De Miel X 1 Kg.`). Se obtuvieron por su API oficial de catálogo y se fijaron en `build_paquete.py` para que no se pierdan en próximas compilaciones.
- **Carrefour y Jumbo:** ya tenían 100%; no necesitaron cambios.

## Publicación

- Tag: `datos-2026-12-22-fotos2`.
- `catalogo_version`: `2026-12-22-213d9f1877`.
- Snapshot: 3.758.119 bytes; SHA-256 `262ebd1be5a1c31af5e7e8c4808e75591ca0066ff88cdc2c6aaadb4007f35068`; verificado contra `catalogo-manifiesto.json`.
- Delta: **2 cambios** desde `datos-2026-12-22-fotos` (`2026-12-22-94824f1ddc`). Clientes en el catálogo original `e42ad2cb05` descargan snapshot; los que ya tomaron el Release de fotos reciben el delta de 2.
- Reconstruido y preservado el historial completo (10 shards, 73.511 EANs).

## Para futuras corridas

- `COTO.py` y `Atomo.py` corregidos.
- `utils/build_paquete.py` agrega fallback COTO por link y las dos fotos extra de VEA.
- `ATOMO/atomo_catalogo_v1.jsonl` actualizado con las fotos reales.
