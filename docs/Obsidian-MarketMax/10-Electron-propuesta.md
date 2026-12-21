# 10 — Electron: viabilidad y propuesta

> **Actualización 21/12:** la primera versión portable 1.0.0 (cliente + Developer) ya está implementada. Ver [[17-Electron-portable-1.0.0]]. Este documento conserva el diseño; autoactualizador, deltas diarios y outbox de sincronización siguen pendientes.

## Respuesta corta

**Sí, se puede.** El frontend actual es un HTML autocontenido y ya existe un backend local que habla HTTP con `127.0.0.1`. Electron puede abrir una `BrowserWindow` sobre ese servidor. **Todavía no está implementado ni empaquetado.**

## Dos alcances posibles

### A. App pública «solo catálogo» — recomendada para empezar

- Electron incluye `index.html` ya armado con `datos.json` y `modo-local.js`.
- Un proceso principal mínimo sirve los archivos por loopback/custom protocol y abre la ventana.
- Sin cuentas, sin `cuentas.json`, sin EXE de Python, sin Worker. Funciona como invitado.
- Menor peso y menor superficie de ataque. Es el equivalente a convertir el paquete público limpio en app de escritorio.
- Se puede hacer una UI de ventana con marco propio, menú mínimo, icono, pantalla de carga y auto-update.

### B. App local completa con cuentas

- Electron lanza o incorpora el backend actual (`cliente/marketmax.py` / `MarketMax.exe`) y abre la URL local en la ventana.
- Conserva cuentas, inventario, carrito, compras, alertas y respaldo.
- Hay que resolver bien: puerto dinámico de loopback, cierre del backend al cerrar la ventana, ruta de `cuentas.json`, instancia única, migración de datos y firma del binario.
- Se puede reutilizar el servidor actual al principio; no conviene reescribir cuentas y almacenamiento en la primera versión.

## Decisiones tomadas por el usuario (21/12)

- Electron **reemplaza todo el EXE local**, con cuentas incluidas. No es solo la app pública sin cuentas.
- Habrá **dos ediciones** desde el mismo código: **MarketMax Developer** (permisos y visualizaciones extra) y **MarketMax** (cliente).
- **Sin certificado de código**: se acepta la advertencia de SmartScreen.
- Se reutilizan nombre e icono MarketMax.
- **Portable con autoactualizador**: decide el usuario. Queda descartado el instalador como formato principal.
- El autoactualizador necesita **escribir, sobrescribir, borrar y renombrar archivos dentro de su propia carpeta**. No debe tocar datos de la cuenta ni otras rutas.
- **Developer incluye todas las herramientas de `D:\Escritorio\Herramientas Marketmax\`**. Ver detalle abajo.
- **Android/Play Store solo se documenta**, no se implementa ahora. Ver [[14-Requisitos-Android-y-Play-Store]].
- La **versión de la app Electron** es independiente de la versión del catálogo (`app_version`/`fecha_datos`). Ejemplo: app `1.0.0`; datos `2026-12-20`.

Para reemplazar el EXE hay que mantener el backend de cuentas/datos como **sidecar oculto** (Python o Node). Electron pone la ventana; el backend sigue siendo el dueño de `cuentas.json` y SQLite. No conviene reescribir cuentas y almacenamiento en la primera etapa.

## Recomendación de alcance

El primer prototipo debe ser el **cliente completo** con el backend actual como sidecar y una sola ventana Electron. Developer reutiliza el mismo motor con un perfil/flag que habilita diagnósticos y vistas extra. El formato decidido es **portable**; un instalador per-user queda como salida opcional futura.

El prototipo **no está implementado todavía**.

## Autoactualizador portable decidido

1. Publicar versión y manifiesto firmado en GitHub Releases (o encolarla en el Worker).
2. Descargar a una carpeta temporal dentro del directorio de la app.
3. Verificar SHA-256 y firma Ed25519 propia; la firma de actualización es gratuita.
4. Al reiniciar, un actualizador externo renombra la carpeta actual a `anterior`, mueve la nueva a `actual` y relanza. Si falla, hace rollback.
5. Los datos de cuenta viven aparte (`%APPDATA%\MarketMax`); nunca se borran en una actualización.
6. El autoactualizador solo puede operar dentro de la carpeta de la app. No debe recibir rutas arbitrarias desde la cola.
7. Confirmación: estado local (`pendiente`, `descargando`, `verificado`, `instalado`, `fallo`) y POST autenticado al Worker. La cola puede esperar a que el cliente esté encendido. No requiere que la PC del desarrollador esté prendida.

Los datos y el historial de la app portable **no viajan dentro de la app**. El diseño de catálogo incremental, historial bajo demanda y sincronización de favoritos/alertas/listas está en [[15-Datos-portables-y-sincronizacion]].

## Herramientas de `D:\Escritorio\Herramientas Marketmax\`

Inventario al 21/12 (4 archivos, 23,3 MB):

| Archivo | Qué es | Observación |
|---|---|---|
| `Revisar productos MarketMax.html` | Visor estático generado el 02/12; muestra productos con stock y precio por super para revisar nombres | 9,5 MB; semilla 20261202 |
| `Revisar productos invalidos MarketMax.html` | Visor estático generado el 14/12; 42.076 productos marcados por `products.quarantine_reason` para decidir si ocultar o comprar | 14,8 MB |
| `MarketMax.lnk` | Acceso directo | Apunta a `MARKETMAX\dist\paquete\MarketMax.html`, que se movió a cuarentena en el barrido; al implementar Developer hay que re.apuntarlo o regenerarlo |
| `Ver monitor de precios.lnk` | Acceso directo | Apunta a `MARKETMAX\monitor\Ver monitor.bat` |

Developer debe incluir en su panel estas utilidades de revisión y monitoreo. Lo ideal es que el panel las regenere desde la base y las muestre integradas, no que dependa de los HTML estáticos gigantes. El acceso directo roto no se tocó en el barrido.

## Empaquetado y distribución

- Herramienta: `electron-builder` (NSIS instalador o portable `.exe`).
- Windows va a mostrar advertencia de SmartScreen si el ejecutable no está firmado. Para una entrega seria hace falta un **certificado de código**; no se puede evitar con Electron.
- Autoactualización: `electron-updater` contra GitHub Releases, o reutilizar el sincronizador actual del paquete público.
- La versión de la app Electron y `app_version` del catálogo son conceptos distintos.
- El paquete pesa más que el ZIP público actual por el runtime de Chromium/Electron.

## Seguridad mínima de la ventana

- `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`.
- Preload pequeño con APIs explícitas; no exponer `ipcRenderer` crudo.
- Bloquear navegación y ventanas nuevas fuera de la app; abrir links externos con `shell.openExternal`.
- CSP; sin `remote`; sin contenido remoto ejecutando Node.
- Servidor solo en `127.0.0.1`, puerto aleatorio, cierre al salir y sin exponer el puerto a LAN.
- No incluir `cuentas.json`, `acceso.txt`, tokens ni secretos en el paquete público.

## Qué falta decidir antes de codificar

1. Cerrar lista de permisos/vistas del panel Developer (incluye monitor, logs y revisores).
2. Formato de versión de app: se propone `1.0.0` para cliente y `1.0.0-dev` o build `developer` para Developer.

Portable y autoactualizador quedaron decididos; falta implementar.
