# 18 — Catálogo incremental, caché y autoactualizador 1.1.x

> Implementado el 21/12 sobre Electron 1.1.x. **1.1.1 corrige la vista tabla**. **1.1.3 conecta outbox → Worker → agente maestro**, pagina la búsqueda de actualizaciones hasta 500 Releases y publica el primer catálogo con imágenes reales (VEA + Jumbo). El agente maestro `utils/sync_master.py` corre cada 5 minutos por la tarea `MarketMax-SyncOutbox`.

> **Publicado el 21/12 en el Release `datos-2026-12-21`:** EXE 1.1.1 y 1.1.2 (cliente + Developer), `app-update.json` apuntando a **1.1.2**, `marketmax-catalogo.zip`, `historial-0..9.json.gz` y `catalogo-manifiesto.json`. El Worker `marketmax-alertas` fue redesplegado con `/actualizaciones/confirmar` y respondió `{"ok":true,...}` a una confirmación autenticada. El catálogo publicado es `2026-12-21-6224cc2abf` (2,99 MB, 10 fragmentos, sin delta inicial).

> **Actualización posterior del 21/12:** se publicaron EXE **1.1.3**, `app-update.json` 1.1.3, el catálogo con imágenes `2026-12-21-d236b6c7b2` (3,46 MB) y un delta de 1,92 MB con 17.059 cambios. El Worker ahora tiene `/sync/push`, `/sync/pull`, `/sync/ack` y el secreto `SYNC_GITHUB_TOKEN`; el buzón vive en el repo privado `Jhonn1305/marketmax-sync`. Prueba real: evento creado por el cliente 1.1.3 → Worker → `sync_master.py` → `sync_state` en `db/marketmax.db` → ack; la cola local quedó en 0.

> **1.1.4 (21/12):** cambio tabla/tarjetas sin red (0 requests; ~0,2–0,3 s medido en la prueba). Tarjetas y filas de tabla llevan el color de la tienda ganadora de la leyenda (borde superior/barra lateral, tinte y pill). VEA usa exactamente letras `#ff0100` y fondo `#fff800` en tabla, botón Abrir de Ver más y cabecera VEA de Ver más. Sombras más marcadas en tarjetas, tablas, encabezado, filtros, categorías y pestañas.

> **1.1.5 (21/12):** solo cambia el subtítulo de «Solo en este supermercado» a «No aparece en otra tienda.». El resto de pedidos posteriores a 1.1.4 quedó como pendiente en [[19-Bitacora-pendientes-1.1.4]].

> **1.1.6 (21/12):** corrige el cierre. El `beforeunload` de la página bloqueaba la X cuando había productos en el carrito (el carrito ya se autoguarda). Ahora Electron ignora ese bloqueo y el cierre de ventana hace cleanup explícito con `app.exit(0)`. Se agregó botón **Salir** en la cinta superior (cliente y Developer).

> **1.2.0 (22/12):** resuelve los 10 puntos de [[19-Bitacora-pendientes-1.1.4]] y consolida las carpetas del Escritorio. Ver [[20-Resolucion-bitacora-1.2.0]].

**1.1.2** mejora la búsqueda de actualizaciones: revisa los últimos Releases y elige el manifiesto firmado más nuevo, en vez de depender de que el Release diario de datos tenga copiado `app-update.json`. Sirve para que un Release de datos nuevo no deje ciego al actualizador.

## Entregables 1.1.0

| Edición | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente 1.1.1 | `dist/electron/MarketMax-1.1.1-portable.exe` | 119.175.901 | `5d2619e73949ae7e8dc02e1462ab51c9d08816ca69e8756b59f53662aeabf4c1` |
| Developer 1.1.1 | `dist/electron/MarketMax-Developer-1.1.1-portable.exe` | 121.097.186 | `c54a64a88fc777be8dc7ae5220c8157414e9a00be88ca93ef923d3e83fb08785` |
| Cliente 1.1.2 | `dist/electron/MarketMax-1.1.2-portable.exe` | 119.176.919 | `082194c2a5f1786891034381ab57d686fa366ffbdacdc135a22b78e16c831396` |
| Developer 1.1.2 | `dist/electron/MarketMax-Developer-1.1.2-portable.exe` | 121.099.272 | `59543372475d354ffdcf14a1e3b2d98e7f8f6791980c6f8ee12b97ff5d0a203b` |
| Cliente 1.1.3 | `dist/electron/MarketMax-1.1.3-portable.exe` | 119.177.790 | `c44ecedcd69a498cc1f7d4d1a35415aa51170a99777d1f8a3cefb19ad631cf16` |
| Developer 1.1.3 | `dist/electron/MarketMax-Developer-1.1.3-portable.exe` | 121.099.195 | `2d1e6f8badfb059e8c3fa15cb962d11650cb8b71879514f651c8beb04c5a780c` |
| Cliente 1.1.4 | `dist/electron/MarketMax-1.1.4-portable.exe` | 119.177.195 | `08e9c79dc429bf5481fe15195fadad5a4391292c76890882d391f334b88ed13c` |
| Developer 1.1.4 | `dist/electron/MarketMax-Developer-1.1.4-portable.exe` | 121.098.225 | `ec109724b6c66ddace73dcb2f3e7aa344db1ada6934573a3d0d3f63ccebe0b98` |
| Cliente 1.1.5 | `dist/electron/MarketMax-1.1.5-portable.exe` | 119.178.491 | `8bd148ac0c3e056a98b2d4e144074bc857c39ff0a26ce2cc8af8190819f78abf` |
| Developer 1.1.5 | `dist/electron/MarketMax-Developer-1.1.5-portable.exe` | 121.097.958 | `a882c71024481e48f60ff029b00677db00ba6c03f6648b5d5f0438b01fd109a7` |
| Cliente 1.1.6 | `dist/electron/MarketMax-1.1.6-portable.exe` | 119.177.133 | `307899f19bcc6d7cf261021ef0219ef44546993cd8fbde808c07a6450bb8b035` |
| Developer 1.1.6 | `dist/electron/MarketMax-Developer-1.1.6-portable.exe` | 121.101.335 | `02231bffbdb5775e4ce27316c9b5f7d6b1b476ce8fa5fa40c79968c89c7424c3` |

Los accesos directos `MarketMax.lnk` y `MarketMax Developer.lnk` apuntan a estos EXE. Siguen sin firma Authenticode (SmartScreen puede advertir).

Los EXE 1.1.0 anteriores quedan en la carpeta `dist/electron/` como respaldo. El manifiesto `app-update.json` fue regenerado y firmado para 1.1.1.

`dist/electron/app-update.json` es el manifiesto Ed25519 de esta versión. La clave pública está embebida en `electron/updater.js`; la privada queda fuera del repo y no debe publicarse ni commitearse. Si se pierde, no se pueden firmar actualizaciones con la misma identidad.

## Catálogo liviano y deltas

`utils/catalogo_electron.py` produce, en cada corrida de `utils/build_paquete.py`:

- `marketmax-catalogo.zip`: snapshot para Electron sin `historial`, sin perfiles y sin accesos. Lleva `schema: 2` y `catalogo_version`.
- `historial-0.json.gz` a `historial-9.json.gz`: historial agrupado por primera cifra del EAN. Se baja un solo fragmento al abrir una ficha y se cachea 24 h.
- `catalogo-delta-AAAA-MM-DD.json.gz`: si existe un Release anterior con manifiesto, incluye solo productos/precios modificados, bajas y metadatos.
- `catalogo-manifiesto.json`: hashes SHA-256, tamaños, versión anterior/siguiente y nombres de assets. El cliente verifica todo antes de aplicar.

El paquete histórico `marketmax-paquete.zip` sigue publicándose para la PC de mamá y clientes anteriores. El catálogo nuevo no lleva `perfiles`, `accesos` ni sesiones.

Si el delta falla, el cliente baja el snapshot completo. Si no hay red, usa la última caché. Si el Release no tiene manifiesto nuevo, mantiene el formato anterior. El primer arranque con una Release ya publicada puede descargar el snapshot completo una vez.

Los resúmenes `caidas` por ventana (1/7/15/30/60/90 días) y `caida` (30 días) viajan en cada producto. Así la sección «Cayó el precio» funciona sin descargar el historial completo.

## Arranque y caché

- La ventana principal abre en cuanto responde el servidor local; el EXE de cuentas sigue arrancando en paralelo. Las llamadas de sesión esperan a que esté listo, sin bloquear la navegación.
- `%APPDATA%\MarketMax\cache\datos.json` es la caché local. La semilla del portable tiene 1.500 productos y se reemplaza al bajar el catálogo real.
- `%APPDATA%\MarketMax\cache\historial\shard-N.json.gz` guarda solo los fragmentos pedidos, con vencimiento de 24 h.
- La caché HTTP de Chromium está limitada a 256 MiB para las imágenes remotas.

Prueba: el cliente empaquetado abrió la ventana principal entre 5 y 7 s con arranque en frío; el desarrollo sin empaquetar abrió en unos 2 s. El splash se muestra mientras tanto.

## Imágenes de productos

El frontend acepta `image_url` por producto o por precio, solo con `https://`. Usa `IntersectionObserver` con margen de 320 px, `loading="lazy"`, `decoding="async"`, `referrerpolicy="no-referrer"`, cola de 4 descargas y emoji de respaldo si el CDN falla. No descarga galerías ni baja imágenes al catálogo.

Los scrapers de VEA, Jumbo, Carrefour, COTO y Átomo intentan guardar la URL remota si la tienda la publica. `utils/build_paquete.py` la copia al snapshot. **El catálogo publicado todavía no trae URLs reales**: se verán cuando corra el próximo scraping completo. La prueba visual usó URLs sintéticas; no son fotos reales de catálogo.

No hay Worker proxy de imágenes. Si una tienda bloquea hotlink, la tarjeta cae al emoji. Un proxy con caché/redimensionado queda como mejora futura.

## Autoactualizador portable

1. `electron/main.js` consulta el último Release y busca `app-update.json`.
2. Verifica la firma Ed25519 y que la versión sea mayor. Pide confirmación al usuario.
3. Descarga el EXE de su edición a `%APPDATA%\MarketMax\updates`, verifica SHA-256 y tamaño.
4. Lanza un PowerShell oculto que espera el cierre, copia el EXE actual a `.anterior`, reemplaza y relanza. Si falla, restaura `.anterior`.
5. Los datos de cuenta viven en `%APPDATA%\MarketMax\data`; no se tocan.

Para preparar una versión nueva:

```powershell
node electron/publish-update.js --dir dist/electron --version 1.1.0 --notes "..." --key <ruta-a-ed25519-private.pem>
```

Ese comando solo escribe el manifiesto; publicar los EXE y `app-update.json` en GitHub Releases es un paso manual del responsable. La clave privada no está en el repo.

### Confirmación al Worker

`worker/alertas/worker.js` incorpora `POST /actualizaciones/confirmar`. Valida `usuario` + código de acceso con el mismo esquema de alertas y guarda estados `pendiente`, `descargando`, `verificado`, `instalado` y `fallo` en `actualizaciones_confirmadas.json`.

El cliente encola esas confirmaciones en `data/update-confirmations.json` y reintenta con backoff. El Worker desplegado **todavía no tiene este endpoint** hasta que se vuelva a pegar/desplegar el `worker.js`; mientras tanto la cola queda pendiente en disco. No se perdió ningún dato.

## Outbox de cuentas

`electron/outbox.js` intercepta el `PUT /api/local/state` exitoso: compara el estado anterior y el nuevo, y encola solo las claves cambiadas en `data/outbox/sync.json`. Reemplaza eventos pendientes del mismo campo, conserva `event_id`, `device_id`, hashes y fecha, y tiene tope de 5.000 eventos.

**Conectado en 1.1.3:** el cliente envía los lotes a `POST /sync/push`. El Worker valida `usuario` + código y guarda un archivo por evento en el repositorio privado `Jhonn1305/marketmax-sync`. `utils/sync_master.py` (tarea `MarketMax-SyncOutbox`, cada 5 minutos) hace `/sync/pull`, aplica a SQLite y confirma con `/sync/ack`. La cola local borra solo los `event_id` aceptados por el Worker; el maestro es idempotente y conserva un registro en `sync_events`.

Claves espejadas además de `sync_state`: `favoritos` reconstruye `watchlist` preservando notas/fechas; `alertas` reconstruye `notificaciones` activas preservando umbrales. El resto del estado de la app (carrito, listas vacías, manuales, locales, compras, bandeja, configuración) queda en `sync_state`.

Prueba real: evento del cliente 1.1.3 llegó al Worker, fue aplicado por `sync_master.py` en `db/marketmax.db`, se confirmó y desapareció del buzón.

## Interfaz 1.1.0

- Tarjetas en tres secciones verticales: «Más barato que en otro lado», «Cayó el precio» y «Solo en este supermercado».
- Se quitaron las cuatro pestañas Diferencia/Empates/Exclusivos/Caídas. Sus umbrales siguen accesibles dentro de cada sección; «Ver en tabla» conserva el listado completo.
- Selector de tienda para exclusivos, con opción «Todas las tiendas».
- Leyenda de tiendas rehecha con checkbox, avatar de color, nombre y fecha; preparada para decenas de tiendas.
- Menú «Más» por tarjeta: Agregar, Ver detalle, Ir a la tienda. Inventario: acciones secundarias dentro de «Más acciones».
- Carrito, encabezado, modales y tabla con la misma paleta; VEA usa amarillo suave con texto azul en vez de verde/rojo con contorno.
- Interruptor claro/oscuro a la izquierda de Región, guardado en `localStorage`.
- En listas, el nombre del producto es más grande que el selector de tienda.
- La frase «Cinco supermercados» se reemplazó por «Todos tus supermercados» y el contador se llena desde los datos.

## Pruebas ejecutadas

- `test_ui_mock.py`: tres secciones, 5 tiendas, 0 pestañas viejas, cambio de tema, selector de exclusivos, carrito, tabla, móvil 390 px sin overflow, imágenes lazy (3 cargadas al acercarse), 0 errores de página.
- Snapshot de prueba: 54.299 productos → 3,45 MB de `marketmax-catalogo.zip`; 10 fragmentos de historial de 2,07 MB; delta de prueba aplicado en Node con resultado idéntico al snapshot esperado.
- Firma Ed25519: manifiesto válido; alterar la versión hace fallar la verificación.
- Outbox: 2 cambios encolados, coalescencia del mismo campo y confirmación por ID.
- Cliente 1.1.0 empaquetado sin red: abre, muestra 3 secciones, APIs de preload presentes, login modal visible, 0 errores de página.

Capturas: ![[electron-1.1.0-claro.png]] · ![[electron-1.1.0-oscuro.png]] · ![[electron-1.1.0-carrito.png]] · ![[electron-1.1.0-movil.png]] · ![[electron-1.1.0-empaquetado.png]] · ![[electron-1.1.1-tabla.png]] · ![[electron-1.1.4-tarjetas.png]]

Las capturas claras/OSCURAS con fotos usan URLs sintéticas de prueba para validar la carga; no son el catálogo real.

## Pendiente real

1. **Hecho 21/12:** publicados EXE 1.1.3, manifiesto de app, catálogo con imágenes y delta en `datos-2026-12-21`.
2. **Hecho 21/12:** Worker redesplegado con confirmaciones y sincronización; repo privado `Jhonn1305/marketmax-sync`; tarea maestra cada 5 minutos.
3. **Hecho 21/12 (parcial):** VEA y Jumbo aportaron 17.059 URLs de imagen reales que cubren 32,9 % del catálogo publicado. Carrefour, COTO y Átomo siguen sin imagen hasta su scraping.
4. **Hecho 21/12:** generador y cambios de build commiteados/pusheados a `master` para que el próximo Release diario los publique automáticamente.
5. Firmar código (opcional, pago) para evitar SmartScreen.
