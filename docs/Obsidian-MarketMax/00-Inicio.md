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
- **Electron 1.2.1** está compilado en dos portables (cliente y Developer). Resuelve los 10 pendientes de [[19-Bitacora-pendientes-1.1.4]], consolida las carpetas del Escritorio y corrige sesión/autocompletado. Ver [[20-Resolucion-bitacora-1.2.0]] y [[21-Arreglos-1.2.1]].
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
- [[19-Bitacora-pendientes-1.1.4]] — pendientes pedidos tras 1.1.4: paginación, dropdown de exclusivos, fila de categorías, hero, modo oscuro, modales y más.
- [[20-Resolucion-bitacora-1.2.0]] — resolución de los 10 puntos en 1.2.0, pruebas y consolidación de carpetas del Escritorio.
- [[21-Arreglos-1.2.1]] — botón de sesión «Cerrar sesión», autocompletado por encima de categorías y nombres legibles.
- [[22-Fotos-catalogo-completo]] — COTO, Átomo y VEA completan fotos: 51.853/51.853 productos y 70.430/70.430 ofertas disponibles.
- [[23-Mudanza-Workstation-y-limpieza]] — ruta nueva, Git, tarea programada y poda automática de EXE viejos.
- [[24-Escalabilidad-talones-de-Aquiles-y-Android]] — límites, riesgos, propuestas cloud y plan de Android.
- [[25-Carrito-orden-y-envio-a-tiendas]] — cómo se arma el carrito actual y diseño de exportar/orden armada/envío a tiendas.
- [[26-Bitacora-1.3.0]] — título con dato curioso, capas, búsqueda/datos, registro, listas, filtro de tabla, caídas por tienda y autoactualización.
- [[27-Cuentas-centrales-1.3.1]] — etiqueta «Todos», alta central de cuentas en Worker/SQLite y estado de autenticación Authenticode.
- [[28-Carrito-y-tiendas-1.3.2]] — carrito con cierre/scroll, tarjetas con drag handle, flag de incorrecto y filtro real de tiendas.
- [[29-Tiendas-ComparaYa]] — relevamiento de las 254 tiendas visibles; Mendoza queda para después de confirmar el listado.
- [[30-Regionalidad-tiendas-ComparaYa]] — lista consolidada de 257 tiendas priorizadas por local y envío en Mendoza; revisión manual pendiente.
- [[31-Capacidad-y-pausas]] — cuánto aguanta la arquitectura actual al sumar tiendas; pausa de Coto y diseño de detección.
- [[32-Plan-crecimiento-refactor-tiendas]] — qué es refactor, opciones para RAM/búsqueda/scrapeo, tamaño de cada tienda y cola P0 de mayor a menor.
- [[33-Tiendas-activas-1.3.3]] — botón «Tiendas activas», ventana con catálogo, búsqueda y switches on/off; permite 0 activas.
- [[34-Pestanas-categorias-1.3.4]] — pestañas reales, cinta compacta, explorar categorías, inventario/detalle y arreglo de fotos.
- [[35-Ajustes-categorias-fotos-1.3.5]] — categorías solo en Comparador, nombres completos en Explorar y placeholder Atomo embebido.
- [[36-Fotos-Atomo-y-Tiendamia-1.3.6]] — fotos SVG embebidas visibles y Tiendamia agregada a la lista en revisión.
- [[37-Matching-sin-EAN-1.3.8]] — fix de tarjetas aplastadas y plan de identidad cross-store sin código de barras.
- [[38-Ficha-producto-historial-minmax-1.3.9]] — tarjeta abre ficha con foto, historial mínimo/máximo y tabla uniforme.
- [[39-Pantalla-completa-refactor-1.4.0]] — pantalla completa de filtros, paginadores arriba y preparación para el refactor.
- [[40-Imagenes-badges-selector-1.4.1]] — cola de imágenes, badges ordenados, selector exclusivo y avisos guía.
- [[41-Refactor-SQLite-FTS-1.5.0]] — Fase 1: SQLite/FTS local, proxy de catálogo y paridad; selector exclusivo en lista.
- [[42-Fase-2-registry-manifiesto-job-por-tienda]] — Fase 2 en curso: registry, manifiesto y job scoped por tienda.
- [[43-Buscador-tiendas-hero-y-bug-tarjetas-1.5.1]] — buscador en modal Exclusivo, fix de tarjetas y Ejemplo real #1 diff.
- [[44-Fase-2-shards-por-tienda-y-gate-sombra]] — shards de ofertas por tienda y gate de calidad para tienda en sombra.
- [[45-Fase-2-matriz-serializada]] — matriz local de scrapers y una sola carga de base.
- [[46-Fix-tarjetas-respuesta-tardia-1.5.2]] — segundo caso del bug de tarjetas al volver de lista.
- [[47-Fase-2-matriz-actions]] — matriz de scraping diaria en Actions con publicador serializado.
- [[48-App-consumo-shards-1.5.3]] — la app arma SQLite local desde base + shards por tienda.
- [[49-Fravega-sombra-scraper-y-gate]] — scraper GraphQL Fravega, candidato en sombra y gate que bloquea por EAN.
- [[50-Fravega-detalle-y-piloto-EAN]] — spike de detalle (0/300) y solapamiento real EAN de Fravega.
- [[51-UPCitemdb-prueba-muestra-5-tiendas]] — prueba ground truth con 30 productos de las 5 tiendas; falta key DEV para 300.
- [[52-Credenciales-API-Credential-Manager]] — almacenamiento de API keys: entorno, archivo o Windows Credential Manager.
- [[53-Loader-generico-y-Fravega-en-sombra]] — loader por tienda, gate EAN válidos y Fravega en sombra por 403 de CI.
- [[54-Plan-corregido-y-conteos-EAN]] — orden Fravega → Mercado Libre → Cúspide → radar → Rust; conteos EAN por tienda.
- [[55-Fravega-runner-vs-cloudflare]] — runner local OK (93.905), Cloudflare falla scrape completo; rollback y limpieza.
- [[56-Banco-prueba-Fravega-Cloudflare]] — medición: GitHub 403 desde request 1; PC vía Worker 400/400 OK; DO sam 403.
- [[57-Fravega-local-activa-en-app]] — runner local permanente, release con Fravega 93.903 productos y 6 tiendas.
- [[58-Fix-EAN-cruzado-Fravega-Traviata]] — Fravega declaró GTIN de galletitas en un colchón; se descartan ofertas >6x.
- [[59-Descuentos-Dto-y-Folios]] — descuentos numéricos como `23%Dto` (app 1.5.4); Folios corregido en nota 60.
- [[60-Folios-EAN-cruzado-y-acceso-directo]] — Folios es otro producto (imágenes); corte Fravega 3x; accesos a 1.5.4.
- [[61-Separar-EAN-cruzado-Fravega-HTH]] — no borrar: separar ofertas Fravega en producto FRV; caso HTH 5 L vs 1 kg.
- [[62-Matching-por-nombre-Fravega-cable-clavos]] — matching Fravega por nombre, sin umbral de precio; cable/clavos separados.
- [[63-Matcher-medidas-pack-Copa-Versalles]] — matching por volumen/peso/largo/pack; Copa 300 cc vs caja x24 296 ml.
- [[64-Separadores-Rivadavia-mismo-producto]] — mismo EAN/modelo/pack; empaque viejo vs nuevo; no separar.
- [[65-Pantalla-completa-click-abre-detalle]] — click/Enter en tarjeta de pantalla completa abre detalle; app 1.5.5.
- [[66-Telegram-fravega-403-cron-job-viejo]] — cron-job.org apuntaba a `actualizar.yml`; redirigido a la matriz.
- [[67-Telegram-403-fantasma-y-un-mensaje-diario]] — diagnóstico viejo reenviado; schedule tarde eliminado; dedupe por chat/día.
- [[68-Imagenes-tarjetas-Coto-y-timeout]] — prioridad no-Coto, timeout 45s, no quitar imagen ya cargada.

## Regla de mantenimiento

Al cambiar algo, actualizar **la nota del tema** y, si corresponde, [[13-Pendientes]]. No volver a crear un estado monolítico. Las notas se enlazan con `[[...]]`; las capturas están en `Adjuntos/`.

## Archivo histórico

- `docs/archivo/ESTADO/` — 85 notas del estado fragmentado anterior (hasta 16/12).
- `docs/archivo/vault-2026-12-16/` — vault anterior (6 notas).
- `docs/archivo/README-2026-11-23.md` — README viejo.
- Cuarentena borrada el 21/12 después de respaldarla y correr las pruebas. Manifiesto archivado en `docs/archivo/cuarentena-2026-12-21/`.
