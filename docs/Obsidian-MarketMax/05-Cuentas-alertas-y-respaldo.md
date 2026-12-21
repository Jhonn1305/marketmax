# 05 — Cuentas, alertas y respaldo

## Cuentas locales

- El dueño de las cuentas es el servidor local del EXE; la página no guarda contraseñas.
- `cuentas.json` viaja junto al EXE en el paquete privado. Las claves se guardan con **scrypt + sal**. Las sesiones y los estados por cuenta (favoritos, listas, alertas, locales, precios manuales, inventario, carrito, compras y bandeja) viven en ese archivo.
- El invitado ve y compara el catálogo, pero no recibe colecciones privadas ni guarda compras.
- El servidor atiende solo en `127.0.0.1`. La página usa el adaptador local en el paquete sin servidor.
- El cambio de contraseña está en **Gestionar → Configuración**.
- Si se perdió la contraseña, `dist/Restablecer-contrasena-juanserra.cmd` abre una página local para fijar una nueva. Al 21/12 apunta primero a `D:\Escritorio\Carpeta-MarketMax-2026-12-20`; si no existe, a la carpeta 2026-12-17 y por último a `dist/paquete-juanserra`.

### Regla de actualización

Usar **`Actualizacion-MarketMax-2026-12-20.zip`** sobre la carpeta activa: no contiene `cuentas.json`. Extraer el paquete completo en una carpeta nueva deja las cuentas semilla y puede hacer que la contraseña personalizada no coincida. Eso ocurrió el 20/12 con `Carpeta-MarketMax-2026-12-20`.

## Alertas y Telegram

- **Campanita:** favoritos y avisos por cuenta; `toggleCampana` sincroniza con el Worker.
- **Worker:** `worker/alertas/worker.js`; rutas `/probar` y `/alertas`. El EXE lee URL y códigos desde `cuentas.json`; nunca se embeben en el HTML público.
- **Prueba de ping:** Configuración → botón de Telegram; probado con respuesta `200 ok=true pong=true`.
- **Avisos de rotura:** `utils/avisar_roturas.py` y `utils/enviar_telegram.py`; los mensajes largos se parten por líneas en partes de 3900 caracteres para respetar el límite de Telegram.
- **Estado:** la campanita y el ping existen; el envío diario con una alerta real de bajada no quedó verificado extremo a extremo.
- El flujo de ida y vuelta (Telegram → página) está analizado en [[06-Telegram-Bot-ida-y-vuelta]]; **no está implementado**.

## Respaldos y archivos sensibles

| Elemento | Ubicación | Nota |
|---|---|---|
| Base activa | `db/marketmax.db` | 296 MB; incluye WAL/SHM. No borrar ni llevarla sin cerrar |
| Backup de base | `respaldos/db/marketmax_backup_20261216.db` | 261,6 MB; se movió fuera de `db/` para ordenar |
| Historial exportado | `db/historial-exportado/` | 17 archivos, ~4,5 MB |
| Historial comprimido | `db/history/price_history.jsonl.gz` | ~4,8 MB |
| Stash viejo rescatado | `D:\Juan\ChatsDeepseek\MARKETMAX-stash-local-logs-2026-12-16.patch` | Parche de logs; el stash se quitó al limpiar el historial |
| Paquete de mamá | `PARA_MAMA_MARKETMAX/` | 2 archivos; no se tocó |
| Paquete de raderlycampos | `para_raderlycampos/` | 3 archivos; no se tocó |

**Nunca compartir:** `dist/Carpeta-MarketMax-2026-12-20.zip`, `cuentas.json`, `acceso.txt`, `.env`, `cloudflare_token.txt`, `cron_job_token.txt`, URLs con tokens ni copias de la base. El público limpio es solo el asset `marketmax-paquete.zip` del Release.
