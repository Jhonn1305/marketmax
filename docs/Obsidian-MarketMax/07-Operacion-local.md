# 07 — Operación local

## Tareas programadas (estado al cierre del 21/12)

| Tarea | Estado | Última / próxima | Observación |
|---|---|---|---|
| `MarketMax - Monitor` | Ready | última 04:01, resultado 0; próxima 05:01 | Corre cada hora al minuto :01. En las corridas posteriores al aviso de COTO consultadas registró «Ningún súper cumple su intervalo de espera»; no scrapeó COTO en esas corridas |
| `MarketMax - Sincronizar` | Ready | última 16/12 19:12, resultado 0 | Tarea manual; sin próxima fecha |
| `MarketMax - Actualizar` | Disabled | última 10/12 06:30, resultado 0 | Desactivada |
| `MarketMax - Guardian` | Disabled | última 16/12 19:22, resultado 267014 | Desactivada |
| `MarketMax - Ventana Atomo` | Disabled | última 14/12 | Desactivada |
| `Mantenimiento Disco C` | Ready | última 20/12 13:06, resultado **255**; próxima 27/12 12:00 | Tarea ajena a MarketMax; nivel más alto; ver abajo |

## `resultado 255` de Mantenimiento Disco C

- `255` = `0xFF`, un fallo genérico del proceso. En este caso el script termina con `timeout` y `exit` sin fijar un código de éxito.
- Usa `choice`, `timeout` y `pause`, pensados para consola interactiva; en una tarea programada sin consola esos comandos pueden fallar o devolver un código no cero.
- El registro operativo del Programador de tareas está desactivado; no se pudo ver la línea exacta.
- **Edge no está instalado**, así que la rama que descarga/ejecuta EdgeRemover con `iex irm` no se ejecutó en esa corrida. El resultado no implica compromiso.
- No se modificó el script ni la tarea. Si se quiere evitar el código, hay que hacer una versión no interactiva con `exit /b 0` y validar antes de programarla.

## Próximas ejecuciones a vigilar

- **Monitor local:** cada hora al minuto :01.
- **GitHub `Actualizar precios`:** `11:17 UTC` = **08:17** hora argentina; puede volver a scrapear COTO.
- **GitHub `Átomo (reintentos horarios)`:** cada hora al minuto :00; el 21/12 actualizó el catálogo de Átomo (commit de datos `2e7c86a`).

COTO: no se desactivaron monitor ni workflow. La recomendación de seguridad es pausar el tráfico de COTO hasta que el servicio aclare el incidente.

## Servicios y puertos locales (último chequeo)

- MarketMax local: solo `127.0.0.1` (puerto observado `55356` en una corrida de prueba).
- DeepSeek Harness: `127.0.0.1:50070`.
- OmniRoute: `127.0.0.1:20128`, `127.0.0.1:20131`, `127.0.0.1:20132`; antes de la auditoría escuchaba en `0.0.0.0:20128`. Se cambió `OMNIROUTE_SERVER_HOST=127.0.0.1`; la IP de LAN ya no responde.
- No hay `cloudflared` ni `ngrok` corriendo. La URL vieja `trycloudflare.com` ya no resuelve.

## Rutas de trabajo

- App vigente: `dist/paquete-juanserra/MarketMax.exe`.
- **Consolidado 22/12:** la copia activa quedó en `dist/paquete-juanserra/`; se borraron las carpetas de prueba y la carpeta legacy del Escritorio. Respaldo chico en `respaldos/carpetas-consolidadas-2026-12-22/`. Ver [[20-Resolucion-bitacora-1.2.0]].
- Restablecer contraseña: `dist/Restablecer-contrasena-juanserra.cmd`.
- Logs locales actuales que quedaron: `logs/ultima_corrida.json`, `logs/paquete_publicado.json`, `logs/ultimo_paquete.zip` (caché del sincronizador). El resto se movió a cuarentena.
- Monitor: `monitor/estado.json`, `precios_base.json`, `cambios.jsonl`, `monitor.html` y `seguimiento-2026-12-*.log`.

## Estado de datos local

La base y los JSONL locales quedaron atrás respecto del Release: la base se escribió por última vez el 16/12 y el Release de datos es del 20/12. El paquete local se armó con los datos del Release; el monitor local no implica que la base esté sincronizada. Antes de sacar cifras, leer [[03-Datos-y-scrapers]].
