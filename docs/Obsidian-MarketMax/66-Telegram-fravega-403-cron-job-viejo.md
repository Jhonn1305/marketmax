# 66 — Telegram: fravega 403 por cron-job apuntando al workflow viejo

## Diagnóstico

La alerta de Telegram (`fravega: HTTP Error 403: Forbidden`, stack de
`/opt/hostedtoolcache/...`) correspondía a la corrida
`52509084990` del 29/12 11:17 UTC: workflow viejo `actualizar.yml`, job Ubuntu
`actualizar`, actor `Jhonn1305`.

El disparador diario no es el cron de GitHub: es el job de cron-job.org
**9098274**, que apuntaba a:

`.../actions/workflows/447551753/dispatches` (`actualizar.yml`)

Ese workflow ejecuta `utils/cadena.py`. Al pasar Fravega de sombra a pública,
`cadena.py` la incluye; en Ubuntu Fravega responde 403. El job local de
Fravega solo corre en el runner Windows de la matriz.

## Fix

Se actualizó la URL del job de cron-job.org (PATCH) a:

`https://api.github.com/repos/Jhonn1305/marketmax/actions/workflows/469126491/dispatches`

`actualizar_matriz.yml`, workflow ID `469126491`.

- Horario: sin cambios, 11:17 UTC diario.
- Método/headers/body: sin cambios; body `{"ref": "master"}`.
- jobId `9098274`, habilitado; GET de verificación devuelve la URL nueva.
- El próximo `nextExecution` era `2026-12-30T11:17:00Z`.

No se tocó el runner Windows ni el flujo local de Fravega. El workflow viejo
`actualizar.yml` queda solo para dispatch manual.
