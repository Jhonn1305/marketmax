# 53 — Loader genérico y Fravega en sombra (bloqueo CI 403)

## Estado

El loader genérico quedó implementado. Fravega **sigue en sombra**: no está
publicada, el matrix diario sigue con 5 tiendas.

Se intentó activar Fravega con EAN válidos:

1. gate `politica_ean: solo_validos` aprobado;
2. promoción aplicada y carga local en copia DB verificada: 93.828 precios
   Fravega, 6 tiendas activas;
3. workflow manual `52230672465` en Actions: el scraper Fravega falló con
   **HTTP 403 Forbidden** desde IP de GitHub; no generó JSONL/artifact;
4. se canceló el run y se revirtió la activación para no publicar Fravega vacía.

## Decisión EAN y números

Solo se publicarían EAN válidos para el loader: 8/12/13/14 dígitos, sin ISBN
978/979. Los sin EAN quedan en `sombra/fravega/datos.json.gz`.

- candidato total: 174.405;
- JSONL solo EAN válidos: **93.828** (`FRAVEGA/fravega_catalogo_v1.jsonl`);
- fuera: 80.577 = 79.156 sin EAN + 1.421 con formato inválido/ISBN;
- gate con `solo_validos`: `productos` 93.828, `ean_validos` 1,0;
  `ean_validos_raw` 0,538; `filtradas_fuera` 80.577.

El número 95.249 anterior usaba `^\d{8,14}$`; no coincidía con
`is_valid_ean()` del loader.

## Loader genérico

`db/load.py`:

- `TIENDAS` (dataclass) define archivo, mínimo, campos de precio, link y SKU.
- Carga tiendas activas con `modo: publicado` según config.
- `normalizar_oferta()` convierte el JSONL de cualquier scraper a dict común.
- `rows` es lista de dicts; `ofertas` va por tienda y los precios se arman por
  tienda, no con tuplas posicionales gigantes.
- Sweep de faltantes, disponibilidad e historial son genéricos.
- `sincronizar_tiendas()` actualiza `stores` desde config (la fila Fravega queda
  activa=0 mientras esté en sombra).
- `MM_TIENDAS_CONFIG` permite config temporal para pruebas.

Paridad con 5 tiendas (mismos JSONL/DB): viejo y nuevo dieron 136.548 productos,
85.241 baneados, 173.241 precios y 69.745 filas de historia.

## Archivos tocados que quedan listos

- `FRAVEGA/Fravega.py`: exporta JSONL de EAN válidos (`--jsonl`; default fuera
  de `--rango`). `FRAVEGA/*.jsonl` está en `.gitignore` (43 MB): debe viajar
  como artifact.
- `utils/gate_sombra.py`: `politica_ean: solo_validos`; filtra ofertas y reporta
  métricas crudas. Regla EAN igual al loader.
- `config/tiendas.json`: Fravega en `modo: sombra` con
  `politica_ean: solo_validos`.
- `utils/build_paquete.py`: `DOCS` sale de tiendas públicas de config, no lista
  fija; JSONL Fravega incluido en scan de imágenes cuando exista.
- Tests: `tests/probar_tiendas_fase2.py`, `probar_gate_sombra.py`,
  `probar_loader_generico.py`.
- `utils/verificar_catalogo.py` y matrix vuelven a 5 tiendas; cuando se active
  Fravega hay que volver a agregarlos.

## Chequeo cruzado de nombres

Heurístico existente solo **VEA vs COTO**: mismo EAN pero nombres sin 2 palabras
comunes (o 1 + misma medida) => `Sin confirmar (nombres distintos entre supers)`.
Detecta EAN mal asociados entre esas dos tiendas. Fravega no participa.

## Desaparecidos

Antes, si un producto no estaba en ningún JSONL, se reconsultaba VEA y podía
marcarse inexistente. Con una tienda nueva de exclusivos eso es peligroso si su
scraper falla: sus productos no están en `vigentes` y podrían quedar en
cuarentena aunque la tienda solo fallara.

El loader genérico ahora exige que **todas las tiendas que antes tenían el
producto hayan respondido bien**, y `vigentes` es la unión de todas las tiendas
cargadas.

## Cómo reactivar Fravega

Primero resolver el scraping desde CI:

- correr Fravega localmente (funciona desde la PC actual/Mendoza) y publicar el
  JSONL como artifact o commit/asset;
- agregar ruta Fravega al Worker/proxy (hoy el Worker solo proxya Atomo), o
- self-hosted runner en red argentina/Mendoza.

Después:

1. `config`: `modo: publicado` (mantener `politica_ean: solo_validos`).
2. re-agregar `fravega` al matrix y `utils/verificar_catalogo.py` (mínimo 5.000).
3. actualizar tests que esperan 5 públicas/Fravega sombra.
4. correr gate y verificar artifact/DB/paquete en Actions.

No hay enriquecimiento EAN automático todavía; los 80.577 quedan en sombra.
