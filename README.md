# MarketMax

Comparador de precios de cinco supermercados argentinos: **VEA, COTO, Jumbo, Carrefour y Átomo**.

La documentación activa está en la bóveda Obsidian:

> **[docs/Obsidian-MarketMax/00-Inicio.md](docs/Obsidian-MarketMax/00-Inicio.md)**

## Estado operativo (actualizado 1.3.0)

- **Carpeta activa:** `D:\Escritorio\Workstation\MARKETMAX`. Accesos directos en `D:\Escritorio\Workstation`.
- **App:** Electron 1.3.2; solo se conservan `dist/electron/MarketMax-1.3.2-portable.exe` y `MarketMax-Developer-1.3.2-portable.exe`.
- **Publicar app + limpiar EXE viejos:** `python utils/publicar_app.py` (ubica el Release de app por `app-update.json`, verifica hashes, sube y poda).
- **Auditar limpieza:** `python utils/limpiar_exes_viejos.py --dry-run`.
- **Catálogo con fotos y caídas por tienda:** Release `datos-2026-12-22-fotos2-caidas`, versión `2026-12-22-d9ee9e7063`, 51.853/51.853 productos con foto.
- **Bitácora 1.3.0:** [nota 26](docs/Obsidian-MarketMax/26-Bitacora-1.3.0.md).
- **Cuentas centrales 1.3.1:** [nota 27](docs/Obsidian-MarketMax/27-Cuentas-centrales-1.3.1.md).
- **Carrito y tiendas 1.3.2:** [nota 28](docs/Obsidian-MarketMax/28-Carrito-y-tiendas-1.3.2.md).
- **Carrito y envío a tiendas:** [nota 25](docs/Obsidian-MarketMax/25-Carrito-orden-y-envio-a-tiendas.md).
- **Infraestructura, límites y plan Android:** [nota 24](docs/Obsidian-MarketMax/24-Escalabilidad-talones-de-Aquiles-y-Android.md).
- **Mudanza y limpieza:** [nota 23](docs/Obsidian-MarketMax/23-Mudanza-Workstation-y-limpieza.md).

## Cómo usarlo

- **App local:** `dist/paquete-juanserra/MarketMax.exe`.
- **Actualizar una carpeta existente sin perder cuentas:** extraer
  `dist/Actualizacion-MarketMax-2026-12-20.zip` sobre la carpeta activa. Ese ZIP no contiene `cuentas.json`.
- **Paquete local completo:** `dist/Carpeta-MarketMax-2026-12-20.zip`. Es privado: contiene cuentas semilla. No compartir.
- **Restablecer contraseña local:** `dist/Restablecer-contrasena-juanserra.cmd`.
- **App pública:** descargar `marketmax-paquete.zip` del Release
  [`datos-2026-12-20`](https://github.com/Jhonn1305/marketmax/releases/tag/datos-2026-12-20).
  Es un catálogo web limpio sin EXE, cuentas ni tokens.

## Estructura

| Carpeta | Contenido |
|---|---|
| `app/public/` | Página (`index.html`), copia de ajuste (`index-copia.html`) y adaptador (`modo-local.js`) |
| `cliente/` | Servidor local y gestión de cuentas |
| `VEA/`, `COTO/`, `JUMBO/`, `CARREFOUR/`, `ATOMO/` | Scrapers y catálogos locales |
| `db/` | Base SQLite activa, historial, SEPA y scripts de carga |
| `utils/`, `scripts/`, `monitor/`, `worker/` | Construcción, operación, monitor y Worker de Telegram |
| `tests/` | Pruebas y fixtures |
| `dist/` | Paquetes y carpeta de trabajo vigentes |
| `docs/` | Bóveda Obsidian, capturas y archivo histórico |
| `respaldos/db/` | Backup de la base del 16/12 |

El detalle de cada archivo y los cambios recientes están en
[docs/Obsidian-MarketMax/11-Mapa-de-carpetas.md](docs/Obsidian-MarketMax/11-Mapa-de-carpetas.md).

## Verificación

```powershell
D:\Python\python.exe tests\prueba_cuentas_local.py
D:\Python\python.exe tests\prueba_cuentas_reales.py
```

Ambas pruebas pasaron el 21/12 después del barrido. Ver
[docs/Obsidian-MarketMax/09-Pruebas-y-verificacion.md](docs/Obsidian-MarketMax/09-Pruebas-y-verificacion.md).

## Seguridad

- No subir a Git `cuentas.json`, `acceso.txt`, `.env`, tokens ni URLs privadas.
- No compartir el ZIP local completo; para terceros usar el asset público limpio.
- El historial de Git fue reescrito por una clave filtrada. Queda un riesgo residual de caché en GitHub; leer
  [docs/Obsidian-MarketMax/08-Seguridad-y-privacidad.md](docs/Obsidian-MarketMax/08-Seguridad-y-privacidad.md).

## Estado

- Interfaz fusionada promovida y publicada.
- Paquete vigente: `2026-12-20`, `app_version` `3a036ff9ddd5ed94`, 51.986 productos.
- COTO tiene su servicio de compras suspendido por un aviso de seguridad; no hay prueba de relación con MarketMax. No enviar más tráfico a COTO sin aclaración.
- **Electron 1.2.1** está compilado en dos portables: `dist/electron/MarketMax-1.2.1-portable.exe` (cliente) y `dist/electron/MarketMax-Developer-1.2.1-portable.exe` (Developer). Ver [arreglos 1.2.1](docs/Obsidian-MarketMax/21-Arreglos-1.2.1.md). Accesos directos en `D:\Escritorio`.
- **Catálogo con fotos completo (22/12/2026):** Release `datos-2026-12-22-fotos2`, `2026-12-22-213d9f1877`; 51.853/51.853 productos con foto. Ver [nota 22](docs/Obsidian-MarketMax/22-Fotos-catalogo-completo.md).
- Pendientes de UI pedidos tras 1.1.4 (paginación, dropdown de exclusivos, fila de categorías, hero, slider, modo oscuro, modal): [bitácora 19](docs/Obsidian-MarketMax/19-Bitacora-pendientes-1.1.4.md).
- **Publicado en `datos-2026-12-21`**: EXE 1.1.3, `app-update.json`, catálogo con imágenes `2026-12-21-d236b6c7b2`, delta e historial. Worker con sync y repo privado `Jhonn1305/marketmax-sync`; agente maestro programado cada 5 minutos. Ver [diseño de datos portables](docs/Obsidian-MarketMax/15-Datos-portables-y-sincronizacion.md).
- Android/Play Store solo está documentado; no hay proyecto Android. El flujo Telegram → página tampoco está implementado.
