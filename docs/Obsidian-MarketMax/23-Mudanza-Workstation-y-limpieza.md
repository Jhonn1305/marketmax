# 23 — Mudanza a Workstation, Git y limpieza de EXE

## Ruta nueva

La carpeta activa pasó de `D:\Escritorio\MARKETMAX` a:

`D:\Escritorio\Workstation\MARKETMAX`

La ruta vieja ya no existe. El proyecto, `dist`, cuentas, documentación y el paquete legacy `dist\paquete-juanserra` viajaron dentro de Workstation.

## Qué se actualizó

- Accesos directos: `D:\Escritorio\Workstation\MarketMax.lnk` y `MarketMax Developer.lnk` apuntan a los portables 1.2.1 de la ruta nueva.
- Tarea programada `MarketMax-SyncOutbox`: `D:\Python\pythonw.exe` con argumento `D:\Escritorio\Workstation\MARKETMAX\utils\sync_master.py`; estado `Ready`.
- Scripts de trabajo del repositorio `D:\Juan\ChatsDeepseek` (build, tests, inyectores, publicación): ruta nueva.
- Scripts y tests activos del proyecto: 107 archivos actualizados con la ruta nueva. Se dejaron las notas históricas de `docs/archivo`.
- Repositorio Git: `master` estaba en `1e6add0` con datos viejos; se alineó con `origin/master` (`6825dd4`). Antes de pisar diferencias locales se respaldaron los 16 archivos modificados en `D:\Juan\ChatsDeepseek\respaldo-repo-movido-2026-12-22`.
- Sin cambios en Worker, GitHub Releases ni `%APPDATA%\MarketMax`: no viven dentro de la carpeta movida.

## Limpieza de EXE (hecha y automatizada)

Se conservan solo los nombres que figuran en `dist\electron\app-update.json`:

- `MarketMax-1.2.1-portable.exe`
- `MarketMax-Developer-1.2.1-portable.exe`

Resultado del primer barrido:

- `dist\electron`: 18 EXE viejos borrados; **2.062,3 MB** liberados.
- `marketmax-electron-build\dist-client`: 9 EXE viejos; **1.022,9 MB**.
- `marketmax-electron-build\dist-developer`: 9 EXE viejos; **1.039,4 MB**.
- Release de app `datos-2026-12-21`: 14 assets EXE viejos borrados; **1.604,0 MB** liberados. Quedaron solo los dos portables 1.2.1 y `app-update.json`.
- Total local: **4.124,6 MB**. Total GitHub: **1.604,0 MB**.

### Cómo queda como proceso

1. Al preparar build (`preparar_electron.py`), se borran los portables de `dist-client` y `dist-developer` que no sean de la versión actual.
2. Al publicar, usar:

   ```powershell
   & 'D:\Python\python.exe' 'D:\Escritorio\Workstation\MARKETMAX\utils\publicar_app.py'
   ```

   El publicador ubica el Release de app por su asset `app-update.json` —no por `/releases/latest`, porque los Releases diarios de datos son posteriores—, verifica SHA-256 y tamaño contra el manifiesto local, sube cliente y Developer, y sube el manifiesto al final. Después llama a la limpieza.
3. Limpieza manual o auditoría:

   ```powershell
   & 'D:\Python\python.exe' 'D:\Escritorio\Workstation\MARKETMAX\utils\limpiar_exes_viejos.py' --dry-run
   ```

   Sin `--dry-run` borra. Opcionalmente `--dirs <carpeta>` incluye directorios de build extra. `--no-remote` limita a disco.
4. Se eliminaron también los EXE viejos del Release de app. No se tocaron los assets de datos (`marketmax-paquete.zip`, catálogo, manifiestos) de ese Release.

Verificación posterior: la limpieza en seco devolvió **0 EXE viejos**; los dos accesos directos resuelven a archivos existentes; la tarea programada apunta a la ruta nueva; `git status` queda limpio salvo archivos no versionados de trabajo.
