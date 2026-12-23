# 27 — Cuentas centrales y etiqueta «Todos» (1.3.1)

> App publicada: **1.3.1**. Release de app `datos-2026-12-21`. Worker `marketmax-alertas` desplegado con el alta de cuentas.

## Cambios

- Dropdown de caídas: la opción vacía ahora dice **«Todos»** (antes «Entre todos los supermercados»).
- Las cuentas creadas en un portable dejan de ser solo locales:
  1. `MarketMax.exe` local crea la cuenta en `cuentas.json` y genera un código `usuario-<aleatorio>`.
  2. El código se guarda en `config.accesos[usuario]` del propio `cuentas.json`.
  3. El backend llama `POST /cuentas/registrar` del Worker con `{usuario, codigo}`. El Worker guarda **solo el SHA-256** del secreto en `usuarios_alertas.json` del repo público. Nunca guarda el código.
  4. La cuenta ya puede subir alertas y hacer `/sync/push` al Worker.
  5. `sync_master.py` lee el padrón remoto (`usuarios_alertas.json`) y crea la fila en `users` de SQLite con un hash de contraseña no utilizable (`!cuenta-local`). El login remoto de esa cuenta no se inventa: la contraseña vive en el portable.
  6. El maestro usa `todas:true` en `/sync/pull` y `/sync/ack` con el código maestro (`juanserra`, configurable `SYNC_MASTER_USERS` en el Worker). Así retira eventos de cuentas nuevas sin necesitar sus códigos. Los eventos se aplican a `sync_state`/SQLite y se crea el usuario si falta.
- Migración de cuentas ya logueadas: al abrir 1.3.1, `leer_estado` genera el código faltante y reintenta el alta; también lo hace en el próximo login. Si el Worker no está accesible, queda `remoto_pendiente` y se reintenta.
- Nombres de usuario nuevos: solo `[a-z0-9._]` (sin guion) para que el parser de códigos `usuario-secreto` del Worker no se confunda. La UI muestra el error correspondiente.

## Verificación

- Worker desplegado; bindings secretos conservados: `GITHUB_TOKEN`, `SYNC_GITHUB_TOKEN`, `TELEGRAM_TOKEN`, `ATOMO_PROXY_TOKEN`.
- Alta directa de prueba en Worker: 200. `/sync/push`: aceptado. `sync_master.py` contra copia temporal de SQLite: `1 eventos aplicados, 1 espejados, 1 confirmados`; usuario nuevo con `access_hash` no nulo; `sync_state.favoritos` guardado. Cuenta de prueba eliminada del padrón público y DB temporal borrada.
- Alta local desde `MarketMax.exe` reconstruido: 200; `config.accesos` tiene el código; `remoto_pendiente` quedó en `false`; el usuario apareció en `usuarios_alertas.json`. También se limpió la cuenta de prueba.
- El Worker conserva los mismos endpoints anteriores; no se tocaron los datos de usuarios reales.

## Límite conocido

- Si se elige un usuario que ya existe en el Worker con otro código, el alta remota devuelve 409 y la cuenta queda local con `remoto_pendiente`; hay que elegir otro nombre. 
- Android y la exportación de carrito siguen fuera de esta entrega.
- Firma Authenticode: no es pago único. Un certificado OV/EV se compra por año y hay que renovarlo; Azure Trusted Signing es suscripción mensual. El sellado de tiempo mantiene válidas las firmas de instaladores ya publicados aunque venza el certificado, pero cada EXE nuevo necesita un certificado vigente para firmarse.
