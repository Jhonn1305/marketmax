# 55 — Fravega: prueba con runner local, Cloudflare falla y rollback

## Resultado

Fravega **sigue en sombra**. Producción quedó restaurada en 5 tiendas; no se
dejó el paquete con Fravega vacía.

### Runner self-hosted (prueba) — funcionó

- Runner temporal `mm-test-mendoza` instalado solo para un workflow de prueba.
- Workflow `52237050585`: scrape + gate + artifact **OK**.
- Artifact: 9,9 MB zip; JSONL **93.905** filas EAN válidas.
- Gate fresco: `ok=true`; `productos=93.905`; `ofertas_raw=174.427`;
  `ean_validos_raw=0,5384`; `filtradas_fuera=80.522`; `ean_validos=1,0`.
- Runner dado de baja: desregistrado, carpeta/zip eliminados; `runners=[]`.

### Cloudflare Worker (prueba) — no sirve para scrape completo

- Se agregó ruta POST restringida `/proxy-fravega/<token>/api/v2`, secreto
  `FRAVEGA_PROXY_TOKEN`, y Smart Placement.
- Probe GitHub-hosted: **OK** (run `52237406282`, `total=7021`).
- Matriz productiva `52239780499`: Fravega falló a los 377s con HTTP 403;
  el job quedó verde por `continue-on-error`, no subió JSONL, pero el
  publicador generó paquete con `supers` incluyendo Fravega vacía.
- Prueba aislada completa por proxy con 4 workers (`52244023074`): falló al
  inicio con HTTP 403.
- Conclusión: la salida de Cloudflare también es bloqueada por Fravega al
  scrapear en volumen. Probe de una consulta no alcanza.

Rollback:

- `config/tiendas.json`: Fravega `modo: sombra`, `politica_ean: solo_validos`.
- Matrix de 5 tiendas restaurado; corrida `52242091549` **success**.
- Ruta Fravega quitada del Worker y redeployado el Worker original;
  `FRAVEGA_PROXY_TOKEN` y `FRAVEGA_PROXY_URL` borrados.
- `/salud` del Worker OK; bindings originales intactos (ATOMO_PROXY_TOKEN,
  GITHUB_TOKEN, SYNC_GITHUB_TOKEN, TELEGRAM_TOKEN).
- Workflows temporales y runner eliminados.

### Decisión pendiente

Para que Fravega funcione de verdad hay que ejecutar el scrapeo desde una IP
residencial/Argentina. La vía comprobada es **runner self-hosted permanente en
la PC de Mendoza** (solo el job Fravega). Requiere PC encendida a la hora de la
tarea. Cloudflare directo no sirve para el scrape completo.

Antes de reactivar: agregar guardia en el workflow para no publicar si un
catalogo público no llegó. Fravega `--workers` default ahora 4 (el test que
pasó usó 4; el intento con 6 falló).

## ISBN (por qué se excluía 978/979)

ISBN-13 es el número de libro; empieza con 978 o 979 y **es un GTIN-13 válido**
(el mismo código de barras EAN-13 del libro). El `is_valid_ean()` viejo lo
excluía por una decisión conservadora de comparador de productos, no porque el
código sea inválido. Para Cúspide (libros) hay que aceptar ISBN como GTIN.
