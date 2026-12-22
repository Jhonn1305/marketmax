# 13 — Pendientes y decisiones

## Seguridad

- Pedir a **GitHub Support** la purga de la caché del commit viejo `3a9d239…`; las 2 alertas de secret scanning siguen abiertas.
- Confirmar si **Chrome Remote Desktop** y **Hamachi** se siguen usando; si no, desactivarlos.
- Decidir si se cambia el script semanal `Mantenimiento Disco C` por uno no interactivo y con código de salida limpio.
- Evaluar activar branch protection y Dependabot en GitHub (hoy desactivado).

## COTO

- Decidir si se pausan el **monitor local** y el workflow **Actualizar precios** mientras COTO aclara la suspensión. Al cierre del 21/12 seguían programados.
- No consultar COTO «solo para probar». Esperar comunicación oficial.
- Si se retoma el scraper, bajar concurrencia (por ejemplo 2–4) y rate limit.

## Datos y operación

- La base local está atrasada (última escritura 16/12) frente al Release de datos del 20/12. Decidir si se sincroniza.
- Volver a ejecutar CI de Windows después de las últimas correcciones y del barrido.
- El envío diario real de una alerta de Telegram no está probado extremo a extremo.

## Electron

- Alcance decidido: reemplaza todo el EXE local; cuentas incluidas; dos ediciones, Developer y cliente; nombre e icono actuales; sin firma de código.
- **Hecho 21/12 (1.0.0):** portable cliente y Developer, accesos directos, panel Developer con monitor y revisores, carpeta original de herramientas borrada, UI nueva y splash. Ver [[17-Electron-portable-1.0.0]].
- **Hecho 21/12 (1.1.0):** tarjetas por categorías, leyenda de tiendas escalable, tema claro/oscuro, imágenes remotas lazy, autoactualizador portable Ed25519, snapshot liviano, deltas, historial bajo demanda y arranque con caché. Ver [[18-Catalogo-incremental-y-autoactualizador]].
- **Hecho 21/12 (1.1.1):** fix de la vista tabla: las secciones de tarjetas se ocultan al activarla; verificado en cliente empaquetado (26 filas visibles, paginador activo, 0 errores).
- **Hecho 21/12 (1.1.2):** el autoactualizador busca el manifiesto firmado en los últimos Releases, no solo en el último, para sobrevivir a Releases diarios de datos sin `app-update.json`. Publicado en `datos-2026-12-21`.
- **Hecho 21/12 (1.1.3):** outbox del cliente → Worker → repo privado `Jhonn1305/marketmax-sync` → `utils/sync_master.py` → SQLite → ack. Tarea `MarketMax-SyncOutbox` cada 5 minutos. Búsqueda de actualizaciones paginada hasta 500 Releases.
- **Hecho 21/12 (1.1.4):** cambio tabla/tarjetas sin requests (0,2–0,3 s medidos), color de tienda en tarjetas y filas de tabla, VEA `#ff0100` sobre `#fff800` en tabla/Abrir/cabecera de Ver más, y sombras más marcadas.
- **Hecho 21/12 (1.1.6):** cierre con la X corregido (ya no lo bloquea el `beforeunload` del carrito); botón Salir agregado en la cinta superior; cleanup explícito del backend y del servidor local.
- **Hecho 21/12 (1.1.3):** publicados EXE 1.1.3, `app-update.json`, catálogo con imágenes reales `2026-12-21-d236b6c7b2`, delta de 17.059 cambios y los 10 fragmentos de historial.
- **Hecho 21/12:** generador y cambios de build commiteados/pusheados a `master`. El próximo Release diario ya puede publicar catálogo incremental.
- **Pendiente (imágenes):** VEA y Jumbo cubren 17.059 productos (32,9 %). Carrefour, COTO y Átomo siguen sin URLs de imagen.
- **Hecho 22/12 (1.2.0):** resueltos los 10 puntos de [[19-Bitacora-pendientes-1.1.4]]: paginación, dropdown de exclusivos, fila de categorías, hero, slider, modo oscuro, scroll modal y ayuda de fecha. Ver [[20-Resolucion-bitacora-1.2.0]].
- La versión de la app Electron será independiente de `app_version`/`fecha_datos` del catálogo.

## Android / Play Store

- Solo se documentan requisitos en [[14-Requisitos-Android-y-Play-Store]]; **no hay implementación**.
- Play Store exige pago único de USD 25 y Android nativo/Capacitor/PWA; Electron no se puede subir.
- No se empezó la adaptación Android.

## Telegram de vuelta

- Definir si se implementa webhook o polling.
- Falta crear en el Worker la cola de mensajes, la vinculación `chat_id ↔ cuenta`, la validación de secreto y el polling autenticado en la página/EXE. Ver [[06-Telegram-Bot-ida-y-vuelta]].

## Limpieza

- La cuarentena fue borrada el 21/12 siguiendo el procedimiento: respaldo temporal, borrado de originales, pruebas de cuentas OK y borrado del respaldo. El manifiesto quedó en `docs/archivo/cuarentena-2026-12-21/`.
- Decidir si se debe actualizar el snapshot público viejo `dist/marketmax-paquete.zip` o reemplazar su test por el flujo actual.
- No hay commit/push de la limpieza ni de estas notas todavía.
