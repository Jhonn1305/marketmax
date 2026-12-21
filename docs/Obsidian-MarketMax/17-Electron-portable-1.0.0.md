# 17 — Electron portable 1.0.0 (implementado)

> **Estado: implementado el 21/12/2026. Superado por 1.1.0.** Esta nota conserva la entrega 1.0.0; los cambios de catálogo incremental, tema, imágenes, autoactualizador y 1.1.0 están en [[18-Catalogo-incremental-y-autoactualizador]].

## Entregables

Los ejecutables quedaron en `dist/electron/`:

| Edición | Archivo | Tamaño | SHA-256 |
|---|---|---:|---|
| Cliente | `MarketMax-1.0.0-portable.exe` | 119.150.986 bytes | `bbe8405ed8217b6cc40927a5440d6f69de1ee226f9722bd100005b4241aa350f` |
| Developer | `MarketMax-Developer-1.0.0-portable.exe` | 121.074.686 bytes | `41311a5866c0aad184b261159ddf1d6e33d350befc1d49929b154c671a24213f` |

Accesos directos creados en `D:\Escritorio\`:

- `MarketMax.lnk` → cliente.
- `MarketMax Developer.lnk` → Developer.

Ambos usan el icono propio incrustado en el ejecutable (M amarilla/azul; Developer tiene fondo azul y la marca DEV).

## Qué hay dentro

- **Electron 45.8.2**, ventana con `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, preload mínimo. Sin firma de código (no hay certificado).
- **Backend actual** `MarketMax.exe` como sidecar oculto. Sigue siendo el dueño de `cuentas.json`; no se reescribieron las cuentas.
- **Servidor local** en `127.0.0.1` (preferido `56201` cliente, `56211` Developer): sirve la página, el adaptador y `/datos.json`, y hace de proxy de `/api/local/*` hacia el EXE.
- **Datos de usuario:** `%APPDATA%\MarketMax\data\cuentas.json`. Las dos ediciones comparten esa carpeta y un lock evita abrirlas a la vez sobre las mismas cuentas. La semilla salió de la carpeta activa; se limpiaron sesiones.
- **Datos de catálogo:** `%APPDATA%\MarketMax\cache\datos.json`. El paquete trae una **muestra mínima de 1.500 productos** sin historial (~0,6 MB); al iniciar se consulta el último Release y se descarga el snapshot público completo si cambió. El ZIP pesa ~5,3 MB y se cachea por Release (no se descarga en cada apertura si los datos no cambiaron).
- **Splash:** ventana sin marco, barra de progreso real con estados («Abriendo tu cuenta…», «Descargando precios de hoy», «Acomodando la góndola…», «Conectando tu cuenta…»), frases tipo videojuego y consejos rotativos.

## Interfaz

- Inspirada en la composición de [CompraBien](https://comprabien.app/) analizada con REA: hero azul grande, buscador protagonista en forma de píldora, «Probá con…», tarjeta de **Ejemplo real** con comparación por supermercado y precio verde del mejor.
- Cabecera clara, acentos azul/verde, tabla con filas tipo tarjeta y columnas limpias; sin copiar código, logos ni imágenes de CompraBien.
- La vista de tarjetas y todos los controles anteriores siguen funcionando.
- Capturas: [[Adjuntos/electron-cliente-escritorio.png]], [[Adjuntos/electron-cliente-tabla.png]], [[Adjuntos/electron-cliente-movil.png]], [[Adjuntos/electron-splash.png]].

## Developer

- Botón flotante **🧰 Herramientas** y menú Herramientas.
- Panel con Monitor de precios, Revisar productos, Revisar productos inválidos, DevTools y Carpeta de datos.
- Se incluyeron las herramientas que estaban en `D:\Escritorio\Herramientas Marketmax\`:
  - `Revisar productos MarketMax.html` → `revisar-productos.html`.
  - `Revisar productos invalidos MarketMax.html` → `revisar-invalidos.html`.
  - `Ver monitor de precios.lnk` → `monitor.html` empaquetado.
  - `MarketMax.lnk` → botón/ventana principal de la app.
- La carpeta original `D:\Escritorio\Herramientas Marketmax\` fue **borrada** después de verificar el panel, el monitor y el revisor. Las herramientas siguen dentro del portable Developer.
- Capturas: [[Adjuntos/electron-developer-panel.png]], [[Adjuntos/electron-developer-monitor.png]], [[Adjuntos/electron-developer-revisar.png]].

## Pruebas realizadas

- Cliente portable: splash, carga offline con semilla, vista de tarjetas, tabla, móvil 390 px sin overflow.
- Descarga real desde el Release: `datos-2026-12-20`, `updatedAt 2026-12-21T00:53:42Z`, 5.289.808 bytes; snapshot cacheado correctamente.
- Developer portable: botón Developer visible; panel; monitor; revisor; ventanas abiertas.
- Login dentro de Electron con una cuenta de prueba temporal (scrypt): **OK**. La contraseña real del usuario no se tocó.
- Backend de cuentas existente: mismas rutas y datos; sin migración de formato.

## Pendiente / límites de esta versión

- El **autoactualizador de la app** y la cola de actualizaciones **no** están implementados todavía.
- La descarga actual es el **snapshot completo del Release** una vez por cambio de Release; **no** existen aún deltas diarios ni outbox de usuario hacia la base maestra. Ese es el siguiente paso descrito en [[15-Datos-portables-y-sincronizacion]].
- `MarketMax.exe` sigue existiendo como sidecar oculto; no se reescribió el backend de cuentas.
- El seed offline sólo tiene 1.500 productos; sin red no se puede ver el catálogo completo hasta la primera descarga.
- No hay firma Authenticode: Windows puede advertir en el primer inicio. La autenticidad del catálogo aún no usa firma Ed25519.
- No se reejecutó el CI de Windows después de estos cambios; las pruebas fueron locales.
- El código fuente Electron quedó en `electron/`; el taller de compilación y `node_modules` en `D:\Juan\ChatsDeepseek\marketmax-electron-build`.
- No hay commit ni push de estos cambios locales.
