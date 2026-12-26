# 42 — Fase 2: registry, manifiesto y job por tienda

## Estado

Fase 1 (SQLite/FTS local) cerrada en 1.5.0. Fase 2 arrancada; **no se agregó
Fravega**. Este bloque prepara las tiendas activas y el trabajo por tienda.

## Hecho

### Registry

- `config/tiendas.json` (schema 1) es la lista operativa de las 5 tiendas actuales:
  `vea`, `coto`, `jumbo`, `carrefour`, `atomo`.
- Campos: `id`, `nombre`, `color`, `orden`, `activo`, `etapas` del scraper.
- `utils/tiendas.py` carga, valida ids únicos y resuelve etapas por tienda.
- Una tienda `activo:false` queda **pausada**: no corre `job_tienda`.

### Manifiesto por tienda

`catalogo-manifiesto.json` ahora trae `stores_schema: 1` y `stores: [...]`:

```json
{"id":"vea","nombre":"VEA","color":"#6fbf73","orden":10,"activo":true,
 "estado":"ok","fecha":"2026-12-25","puntos":205008,
 "productos":6473,"ofertas":6473,
 "etapas":["vea_catalogo","vea_promos"]}
```

- `estado`: `ok` / `atrasada` / `sin_datos` / `pausada`.
- `productos`: productos con stock y precio > 0 en esa tienda.
- `ofertas`: filas de `store_prices` de esa tienda.
- Se arma desde el mismo snapshot que la DB; no hace otra consulta.
- `generar_artefactos()` y `publicar_artefactos()` no cambian nombres ni assets;
  el campo extra es compatible con clientes 1.5.0.

### Job scoped

`utils/job_tienda.py`:

```powershell
python -u utils\job_tienda.py --listar
python -u utils\job_tienda.py --tienda coto
python -u utils\job_tienda.py --tienda coto --con-carga
```

- `--tienda coto` corre solo `coto` vía `utils/cadena.py --solo coto`
  (reintentos y check de catálogo incluidos).
- VEA/Jumbo corren sus dos etapas (catálogo + promos).
- `--con-carga` corre después `db/load.py` (global: comparaciones/quarantine
  cruzan tiendas) y `utils/informe.py`; `--sin-informe` lo saltea.
- `--tienda todas` delega a `utils/cadena.py` sin cambios.
- Cada ejecución deja `logs/tiendas/<tienda>-<fecha>.json` con pasos, códigos,
  duraciones y `ok`.
- `actualizar.yml` agrega input `tienda` (choice, default `todas`):
  - `todas` o schedule -> mismo `python -u utils/cadena.py` de siempre;
  - una tienda -> `job_tienda --tienda <sid> --con-carga` (o sin carga si
    `solo_scraping=true`).
- `concurrency` sigue siendo un solo grupo: no hay writes paralelos.
- Disparo real validado: run `51933256272`, `tienda=coto`, `solo_scraping=true`:
  **success** en 42 s. Pasos de SEPA/historial/paquete/commit quedaron `skipped`
  por `solo_scraping`; solo corrió el job scoped y el resumen de catálogos.
- Próximo: matriz con un solo write serializado; recién después assets por tienda.

## Pruebas

`tests/probar_tiendas_fase2.py`:

- 5 tiendas, ids únicos, activas, todas las etapas existen en `cadena.ETAPAS`;
- `_resumen_tiendas` sintético: estado, puntos, productos, ofertas, etapas;
- `--listar` devuelve las 5; `--tienda fravega` devuelve código 2.
- `generar_artefactos()` con datos reales 25/12: `stores_schema=1`, 5 tiendas,
  estados `ok`, conteos correctos (VEA 6.473, COTO 38.005, etc.).

## Próximo

1. Probar el disparo real de `job_tienda` en Actions y pasar a matriz con un
   solo write serializado.
2. Asset/versión por tienda (o DB particionada) para que sumar tienda no baje
   todo el catálogo.
3. Recién después: `fravega` en sombra (sin activar en DB/UI).
