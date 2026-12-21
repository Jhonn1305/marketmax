# MarketMax — inicio

> Corte de estado: **21/12/2026**. Este vault reemplaza como referencia activa a las notas viejas de `docs/archivo/ESTADO/` y al vault de `docs/archivo/vault-2026-12-16/`.

## Qué es MarketMax

MarketMax es un comparador de precios de supermercados argentinos. Compara **VEA, COTO, Jumbo, Carrefour y Átomo**. Tiene dos formatos:

- **Paquete local para Windows:** EXE + página + `cuentas.json`. Da cuentas locales, favoritos, listas, carrito, compras, alertas e inventario.
- **Paquete público limpio:** página + adaptador + `datos.json`. No incluye EXE, cuentas, accesos ni secretos. Se publica como asset de GitHub Releases.

## Estado en una vista

- La **interfaz nueva** ya está promovida a `app/public/index.html` y publicada en el Release. Es una fusión visual de PreciosLibres, RadarLibre y SoloPrecio.
- El **paquete local vigente** es `dist/Carpeta-MarketMax-2026-12-20.zip`; la actualización sin cuentas es `dist/Actualizacion-MarketMax-2026-12-20.zip`.
- La **base local** (`db/marketmax.db`) es anterior al último Release: leer [[03-Datos-y-scrapers]] antes de usarla como fuente de verdad.
- **COTO** avisó el 20/12 que suspendía preventivamente sus compras online por actividades inusuales. No hay prueba de que MarketMax fuera la causa. Ver [[03-Datos-y-scrapers#Incidente de COTO]].
- Se limpió una clave pública de Google Maps de una captura de Carrefour en el historial de Git. Ver [[08-Seguridad-y-privacidad]].
- **Electron 1.1.3** está compilado en dos portables (cliente y Developer). Incluye tabla corregida, búsqueda paginada de actualizaciones, outbox conectado al Worker y al agente maestro, catálogo liviano con 17.059 imágenes reales y deltas. Publicado en `datos-2026-12-21`. Ver [[18-Catalogo-incremental-y-autoactualizador]] y [[17-Electron-portable-1.0.0]].
- Telegram puede recibir mensajes de vuelta; todavía no hay implementación. Ver [[06-Telegram-Bot-ida-y-vuelta]].

## Mapa del vault

- [[01-Arquitectura]] — piezas, flujo y responsabilidades.
- [[02-Pagina-y-tarjetas]] — interfaz fusionada, botones y correcciones.
- [[03-Datos-y-scrapers]] — supermercados, base local, Release, COTO.
- [[04-Paquetes-y-release]] — ZIP, hashes, GitHub y CI.
- [[05-Cuentas-alertas-y-respaldo]] — cuentas, contraseñas, alertas y respaldos.
- [[06-Telegram-Bot-ida-y-vuelta]] — qué se puede hacer y cómo.
- [[07-Operacion-local]] — tareas, puertos, procesos y rutas.
- [[08-Seguridad-y-privacidad]] — auditoría y riesgos abiertos.
- [[09-Pruebas-y-verificacion]] — pruebas ejecutadas y límites.
- [[10-Electron-propuesta]] — viabilidad y alcance.
- [[11-Mapa-de-carpetas]] — qué es cada carpeta después del barrido.
- [[12-Cambios-2026-12-21]] — cambios de limpieza y documentación.
- [[13-Pendientes]] — decisiones y tareas abiertas.
- [[14-Requisitos-Android-y-Play-Store]] — requisitos de Play Store; solo documentados, no implementados.
- [[15-Datos-portables-y-sincronizacion]] — catálogo incremental, historial bajo demanda y outbox de cuentas para Electron portable.
- [[16-Revision-ratoneando-go]] — revisión del repo MIT de comparación de precios.
- [[17-Electron-portable-1.0.0]] — implementación actual: portable cliente + Developer, splash, accesos directos y límites.
- [[18-Catalogo-incremental-y-autoactualizador]] — 1.1.0: deltas, historial bajo demanda, imágenes, tema, autoactualizador y outbox local.

## Regla de mantenimiento

Al cambiar algo, actualizar **la nota del tema** y, si corresponde, [[13-Pendientes]]. No volver a crear un estado monolítico. Las notas se enlazan con `[[...]]`; las capturas están en `Adjuntos/`.

## Archivo histórico

- `docs/archivo/ESTADO/` — 85 notas del estado fragmentado anterior (hasta 16/12).
- `docs/archivo/vault-2026-12-16/` — vault anterior (6 notas).
- `docs/archivo/README-2026-11-23.md` — README viejo.
- Cuarentena borrada el 21/12 después de respaldarla y correr las pruebas. Manifiesto archivado en `docs/archivo/cuarentena-2026-12-21/`.
