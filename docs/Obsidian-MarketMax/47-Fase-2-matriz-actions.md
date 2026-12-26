# 47 — Fase 2: matriz de GitHub Actions serializada

`actualizar_matriz.yml` es ahora la corrida diaria (`cron 17 11 * * *`).
`actualizar.yml` queda como fallback manual.

## Diseño

- Job `scrape` con matrix de 5: VEA, COTO, Jumbo, Carrefour, Átomo.
  Cada uno corre `utils/job_tienda.py --tienda <sid>` y sube su JSONL como
  artifact `catalogo-tienda-<sid>` (retention 1 día).
- Job `publicar`, `needs: scrape`: baja todos los artifacts con
  `merge-multiple: true`, una sola vez corre `db/load.py` y `utils/informe.py`,
  luego SEPA/historial/paquete/avisos/Telegram/commit.
- Concurrency sigue en el grupo `actualizar`: un write serializado, nunca dos.
- `utils/combinar_reportes_matriz.py` arma el `logs/cadena_*.json` que espera
  `resumen_final.py` desde los reportes de tienda + códigos de carga/informe/visor.
- Los jobs de scrape tienen `continue-on-error` y los reportes permiten que el
  resumen marque fallos (Átomo sigue siendo el fallo esperado si bloqueara IP).

## Prueba real

- Run `51945559894`: **success**, 965 s.
- 5 jobs `scrape` success; `publicar` success; `Resumen final` success.
- Release `datos-2026-12-26` actualizado con:
  - `catalogo.db.gz` 13.883.185 B;
  - 5 assets `tienda-<sid>-precios.json.gz` (VEA 176.267, COTO 604.723,
    Jumbo 407.709, Carrefour 228.065, Átomo 112.043 B);
  - manifiesto `to_version` `2026-12-26-7e2f4848be`, 5 tiendas `ok`.

## Pendiente

- App todavía usa `catalogo.db.gz` global y no consume los shards.
- Fravega: sin scraper/datos sombra todavía. El gate genérico está listo.
