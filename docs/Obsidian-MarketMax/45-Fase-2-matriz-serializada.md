# 45 — Fase 2: matriz local con carga serializada

`utils/matriz_tiendas.py` implementa la alternativa local permitida por el plan
(punto 2 de Opciones para scrapeo: matriz/lotes en Actions **o ejecución local**).

## Uso

```powershell
python -u utils\matriz_tiendas.py --dry-run
python -u utils\matriz_tiendas.py --paralelo 2
python -u utils\matriz_tiendas.py --tiendas coto,vea --sin-carga
```

- Toma solo tiendas `activo:true` y `modo:publicado` del registry.
- Corre `utils/job_tienda.py --tienda <sid>` en threads; cada scraper es un
  proceso aparte con su log `logs/tiendas/matriz-<sid>-<fecha>.out`.
- `--paralelo` (default 2) y `--timeout-min` (default 35) por tienda; timeout
  usa `taskkill /T /F` en Windows o kill en POSIX.
- Al terminar todos, corre **una sola carga** `db/load.py` en serie (salvo
  `--sin-carga`) y después `utils/informe.py` (salvo `--sin-informe`).
- Reporte `logs/tiendas/matriz-<fecha>.json` con códigos, duración, logs,
  timeouts y resultado de carga.
- `--dry-run` muestra plan sin scrapear.
- No modifica el workflow diario de Actions; sigue siendo la cadena actual.
  Tampoco hay dos writers: scrapers solo escriben JSONL, la DB se carga una vez.

## Pruebas

- `--dry-run`: `vea,coto,jumbo,carrefour,atomo`, paralelo 2, timeout 35.
- Matriz real de COTO con `--paralelo 1 --sin-carga`: `rc=0`, 126,1 s,
  reporte `logs/tiendas/matriz-20261226-081203.json`. No tocó la base.
- `tests/probar_tiendas_fase2.py`: incluye que `tiendas_publicadas()` devuelve
  las 5 y que dry-run lista carrefour/paralelo.

## Estado Fase 2

- Registry/estado: OK.
- Manifiesto por tienda: OK.
- Job scoped y disparo de una tienda en Actions: OK.
- Shards de ofertas por tienda: OK (DB global sigue siendo la fuente de app).
- Gate de sombra con umbrales/aislamiento: OK.
- Matriz local serializada: OK. Falta, si se quiere, llevarla a matriz de Actions
  y consumir los shards en la app; no bloquea el gate de Fravega.
- Fravega sigue sin agregarse.
