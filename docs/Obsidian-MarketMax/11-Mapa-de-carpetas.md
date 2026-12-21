# 11 — Mapa de carpetas después del barrido

## Tamaño

- Antes del barrido: ~1.107 MB y 4.950 archivos (sin `.git`).
- Después: **852,6 MB** y **727 archivos** (total con `.git`; 693 archivos y 740,8 MB sin `.git`).
- El manifiesto registra **162 entradas**: **156 a cuarentena (375,5 MB)** y **6 movimientos internos (262,1 MB)**, que incluyen el backup de base de 261,6 MB a `respaldos/db/` y los documentos a `docs/archivo/`.
- La cuarentena y su respaldo temporal se borraron el 21/12 después de respaldar, borrar, correr las pruebas y confirmar que pasaron. El manifiesto quedó en `docs/archivo/cuarentena-2026-12-21/`.
- Después se agregó Electron 1.0.0 en `electron/` y `dist/electron/` (dos portables, ~229 MB); el estado actual está en [[17-Electron-portable-1.0.0]]. El conteo de arriba corresponde al cierre del barrido.

## Raíz

| Elemento | Qué es | Estado |
|---|---|---|
| `README.md` | Guía corta actualizada | Nuevo 21/12 |
| `ESTADO_DEL_PROYECTO.md` | Puntero al vault | Actualizado |
| `.git/` | Repositorio local, historia reescrita | Se conserva; cambios de limpieza sin commit |
| `.github/workflows/` | `actualizar.yml`, `atomo_cola.yml`, `prueba-cuentas.yml` | Activos en GitHub |
| `app/public/` | Página + adaptador; `index.html` e `index-copia.html` | Activo |
| `cliente/` | Fuente del servidor local y cuentas | Activo |
| `VEA/`, `COTO/`, `JUMBO/`, `CARREFOUR/`, `ATOMO/` | Scrapers y catálogos locales | Activos; datos locales atrasados |
| `db/` | Base SQLite activa, historial y scripts de carga | Protegido |
| `utils/` | Construcción, envíos, sincronización, informes | Activo |
| `scripts/` | Tareas locales, guardianes, ventanas, diagnóstico | Activo |
| `monitor/` | Estado y logs del monitor local | Activo |
| `worker/alertas/` | Código y despliegue del Worker de Telegram | Activo |
| `tests/` | Pruebas actuales y fixtures | Activo; tests atados al paquete viejo archivados |
| `dist/` | Entregables vigentes y copia de trabajo | Ver abajo |
| `docs/` | Vault Obsidian, capturas y archivo histórico | Activo |
| `respaldos/db/` | Backup de base del 16/12 | Protegido |
| `logs/` | Estado actual y caché del sincronizador | 3 archivos |
| `PARA_MAMA_MARKETMAX/` | Entrega de mamá | No se tocó |
| `para_raderlycampos/` | Archivos de entrega de raderlycampos | No se tocó |
| `.dockerignore`, `Dockerfile` | Restos de la variante contenedor | Se conservan, no son la operación actual |
| `*.bat`, `*.json`, `*.txt` de configuración | Lanzadores, URLs, tokens y configuración local | Se conservan porque la operación los referencia; varios son secretos |

## `dist/`

| Elemento | Uso |
|---|---|
| `Carpeta-MarketMax-2026-12-20.zip` | Paquete local completo vigente (privado) |
| `Actualizacion-MarketMax-2026-12-20.zip` | Actualización sin cuentas |
| `paquete-juanserra/` | Carpeta de trabajo del paquete local vigente |
| `Restablecer-contrasena-juanserra.cmd` | Lanzador de restablecimiento local |
| `MarketMax.exe` | Copia actual del EXE para pruebas y compatibilidad de rutas |
| `version.json` | Metadatos del paquete |
| `marketmax-paquete.zip` | Snapshot público anterior usado por tests/sincronizador; no es el público vigente |

Los ZIP viejos, `dist/paquete/`, `dist/revision/`, `dist/MarketMax.html`, `dist/MarketMax.exe` original y `dist/respaldos/` se movieron a cuarentena. Después se restauró en `dist/MarketMax.exe` una copia actual para que `prueba_cuentas_local.py` siga funcionando.

## `docs/`

- `Obsidian-MarketMax/` — **vault activo**, con `.obsidian/`, `Adjuntos/` y estas notas.
- `capturas/` — capturas de escritorio y móvil de la página fusionada.
- `archivo/ESTADO/` — 85 notas del estado anterior.
- `archivo/vault-2026-12-16/` — vault anterior.
- `archivo/README-2026-11-23.md` — README anterior.
- `archivo/cuentas-packaging-2026-12-16.md` — borrador viejo.
- `archivo/ESTADO_DEL_PROYECTO-2026-12-16.md` — puntero anterior.

## Qué se movió a cuarentena (resumen por tipo)

- `.cuentas-revision/` (51,4 MB) — investigación vieja de cuentas.
- `build/` — intermedios de PyInstaller.
- `graphify-out/` — grafo generado para análisis.
- `app/node_modules/`, `app/server.js`, `app/package*.json`, `app/marketmax.db` — servidor Node legado.
- `exe/` y `MarketMax.exe` de la raíz — lanzador C# legado.
- `dist/paquete/` y tests de diagnóstico que lo referenciaban — snapshot de pruebas viejo.
- ZIP viejos de `dist/` y capturas `dist/revision/`.
- Logs locales anteriores al 17/12 (se conservaron `ultima_corrida.json`, `paquete_publicado.json` y `ultimo_paquete.zip`).
- `JUMBO/jumbo_antes_promos_viejas.jsonl`.
- `__pycache__/` de todo el proyecto.

La lista exacta, con bytes y motivos, está en `docs/archivo/cuarentena-2026-12-21/MANIFIESTO.json`. Los archivos originales de cuarentena ya no existen; el respaldo temporal también se borró tras las pruebas exitosas.
