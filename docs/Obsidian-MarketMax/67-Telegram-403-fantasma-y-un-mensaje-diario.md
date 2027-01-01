# 67 — Telegram: 403 fantasma y un solo mensaje diario

## Por qué seguía el 403

La nota 66 corrigió cron-job.org, pero `avisar_roturas.py` seguía mandando el
error viejo:

- la matriz ejecuta `avisar_roturas.py` (paso 7) **antes** de
  `combinar_reportes_matriz.py`;
- `etapas_fallidas()` buscaba `logs/cadena_<YYYY-MM-DD>.json` (no existe);
- si no existía, tomaba el último `cadena_*.json` de cualquier fecha;
- ese archivo era `cadena_20261229_111759.json`, con la falla Fravega 403 del
  workflow viejo; por eso el mensaje se repetía aunque la matriz terminara OK.

Fix: `etapas_fallidas()` ahora solo acepta diagnósticos de HOY
(`cadena_YYYYMMDD*` o `cadena_YYYY-MM-DD*`). Si no hay, devuelve vacío.

## Por qué había varios mensajes por día

1. La matriz tenía `schedule` de GitHub (se disparaba tarde, ~18:50 UTC) además
   del cron-job.org de las 11:17 UTC.
2. `enviar_telegram.py` volvía a mandar el resumen en cada corrida; no había
   memoria de "ya enviado hoy".
3. `avisar_roturas.py` podía mandar otro mensaje separado.

Fix:

- Se quitó el `schedule` de `.github/workflows/actualizar_matriz.yml`. Queda
  solo `workflow_dispatch`, disparado por cron-job.org a las 11:17 UTC
  (08:17 Argentina).
- `logs/telegram_envio_diario.json` guarda por fecha los chats ya avisados.
  `enviar_telegram.py` saltea un chat si ya se le mandó un mensaje ese día.
  Solo marca el chat si el envío fue exitoso. El archivo no está ignorado, así
  que el commit de la matriz lo conserva para la corrida siguiente.
- `avisar_roturas.py` también consulta y marca ese estado: si el resumen ya
  salió ese día, no manda un segundo aviso.

Resultado: un mensaje por chat y por día, a la mañana (11:17 UTC). Corridas
manuales extra no duplican mensajes.

## Pruebas

- Dos ejecuciones seguidas de `enviar_telegram.main()` en memoria: un solo
  envío; la segunda imprime “ya enviado hoy -> se saltea”.
- Diagnóstico fallido de 2026-12-29 + diagnóstico sano de hoy: no toma el
  viejo.
- `tests/probar_telegram_actions.py`: Todo bien.
- YAML: `actualizar_matriz.yml` quedó solo con `workflow_dispatch`.
