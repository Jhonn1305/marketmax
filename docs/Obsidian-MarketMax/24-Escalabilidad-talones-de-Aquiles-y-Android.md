# 24 — Infraestructura: límites, talones de Aquiles y camino a Android

> Documento de trabajo al 22/12/2026. Las propuestas de esta nota **no están implementadas**: son el plan para cuando pasemos de uso familiar a cientos/miles de usuarios o a Android.

## 1. Infraestructura actual

| Pieza | Dónde vive | Para qué sirve |
|---|---|---|
| Repo y Releases | GitHub `Jhonn1305/marketmax` | Código, catálogo diario, portables y `app-update.json` |
| App cliente | Windows, Electron 1.2.1 | UI, catálogo local, carrito, cuentas locales, outbox |
| App Developer | Windows, Electron 1.2.1 | Igual que cliente + herramientas de revisión |
| Escritorio | `%APPDATA%\MarketMax` en cada PC | Datos locales, caché, cuentas, outbox |
| Automatización | GitHub Actions | Scrapers diarios y cola de Átomo |
| API de alertas/sync | Cloudflare Worker `marketmax-alertas...workers.dev` | Telegram, confirmación de versiones, buzón de sync |
| Buzón de sync | Repo privado `Jhonn1305/marketmax-sync` | Archivos `sync/<user>/<event_id>.json` |
| PC maestra | Windows 11, tarea `MarketMax-SyncOutbox` cada 5 min | Aplica eventos a SQLite, manda alertas, confirma y borra del buzón |

No hay servidor propio, base central de usuarios, CDN propio, KV ni D1. No hay soporte Android.

### Volumen actual

- 51.853 productos.
- 70.430 ofertas disponibles.
- 73.511 EANs en historial.
- Snapshot de catálogo: ~3,76 MB; deltas diarios normales: cientos de KB.
- Último catálogo: `2026-12-22-213d9f1877` (Release `datos-2026-12-22-fotos2`), 100% de productos con URL de foto.
- Portables: cliente ~119 MB; Developer ~121 MB.

## 2. Límites medidos/documentados

### GitHub

| Recurso | Límite | Cómo nos afecta |
|---|---|---|
| API sin token | 60 requests/hora por IP | Cada app consulta `/releases/latest` al arrancar y cada 6 h por actualizaciones. Muchos clientes detrás de una misma IP pueden recibir 403 temporal. |
| API con token | 5.000 requests/hora por token | Lo usa el Worker para sync y el script maestro; cada push/pull puede gastar varias llamadas. |
| Asset de Release | 2 GiB por archivo | El portable de 119 MB está lejos. No hay tope total documentado, pero conviene podar. |
| Descarga de assets | Sin límite duro publicado; uso razonable | Cada primer arranque baja snapshot; cada actualización de app baja ~119 MB. No es CDN garantizado. |
| Repo de sync | Recomendado ~1 GB; máximo duro 5 GB | Cada evento es un archivo; el maestro lo borra al confirmar. Si la PC está apagada, se acumula. |
| Actions | 6 h por job | Nuestros workflows tienen timeout 90 min (diario) y 20 min (Átomo). En repo público, runners estándar no gastan minutos gratis. Horarios pueden demorarse; workflows programados pueden desactivarse por inactividad de 60 días. |

El repo de la app y el de sync son públicos/privados respectivamente; el público se puede consultar sin token, el privado necesita `SYNC_GITHUB_TOKEN` (solo en Worker).

### Cloudflare Worker

- Plan gratuito: **100.000 requests/día**, **10 ms de CPU por invocación**, 128 MB de memoria; sin KV/D1 bindings hoy.
- Un cliente con cambios permanentes descarga su outbox cada **120 s**: hasta 720 requests/día en el peor caso. 100.000/día da para ~138 clientes en ese peor caso, menos el maestro y las confirmaciones.
- El token de GitHub del Worker (5.000/h) puede ser cuello antes que el límite diario del Worker.
- Sin cola durable: si un push falla después de aceptar eventos o el Worker se cae, el reintento depende del outbox del cliente. Falta idempotencia fuerte y TTL global.

### PC maestra y sincronización

- La PC de casa debe estar prendida y con internet. Si no, no hay alertas Telegram ni ack de eventos.
- El cliente encola hasta 5.000 eventos (coalescidos por entidad).
- El maestro corre cada 5 min con `pythonw.exe`; no hay HA, ni monitoreo de “último ack” visible para el usuario.
- Conflicto entre dos dispositivos: el modelo actual es cola de eventos + última escritura; no hay resolución de conflictos ni control de versiones por entidad.

### Scrapers y datos

- COTO devuelve 503 en ficha HTML; se usan links/Constructor/CDN. No hay contrato con Constructor ni garantía de imagen.
- Átomo bloquea IPs de datacenter sin túnel; el barrido usa 2 hilos y pausas.
- VEA/Jumbo dependen de VTEX; Carrefour de su API. Cambios de endpoints, anti-bot o cuotas rompen la corrida.
- Fotos: 100% con URL al 22/12, pero son hotlinks a CDN de tiendas. Pueden vencer, cambiar de dominio o devolver 404; no hay proxy de imágenes ni respaldo propio.
- Datos de precios son scrapeados: pueden tener errores, faltantes o quedar viejos si un scraper falla. GitHub Actions registra la corrida, pero no hay alerta de cobertura en tiempo real.

## 3. Talones de Aquiles

1. **PC maestra única:** un apagón o corte de internet detiene sync y alertas. Un solo punto de falla.
2. **GitHub API sin token en clientes:** 60/h por IP. Una familia con varios equipos o una oficina puede agotar el cupo. Los releases assets no tienen el mismo límite, pero siempre se consulta la API primero.
3. **Manifiesto en GitHub:** dependemos de disponibilidad y rate limit de GitHub para el primer fetch. No hay CDN/caché propia.
4. **Buzón en repo privado:** sirve para decenas de usuarios, no para miles. Commits por evento, tamaño del repo, tokens, latencia de GitHub.
5. **Worker sin almacenamiento propio:** no hay KV/D1/Queues ni idempotencia durable; la lógica de sync vive en GitHub + Worker + PC.
6. **Auto-update pesado:** cada versión de app baja ~119 MB completos. No hay actualización diferencial (blockmap).
7. **EXE sin firma Authenticode:** SmartScreen advierte al compartir. No sirve para Android; en Windows es deuda de confianza.
8. **Seguridad y cuentas:** cuentas locales dentro de cada instalación; no hay identidad central, recuperación de cuenta en la nube ni revocación de sesiones. Tokens de GitHub/Telegram/Worker son secretos de operación; no deben viajar al cliente.
9. **Monitoreo escaso:** sin métricas de uso, latencia, fallos de sync, tamaño de outbox, alertas de cupo. No hay presupuesto de cuota.
10. **Sin Android:** Electron no corre en Android; el backend es un `.exe` de Windows que sirve la página por HTTP local. Todo el modelo de datos local, updater y outbox está atado a Windows.
11. **Imágenes hotlink:** dependemos de CDNs de terceros; no hay fallback propio ni caché de miniaturas.
12. **Operación de scraping frágil:** COTO/Átomo bloquean, el catálogo puede degradarse sin que el usuario lo note.

## 4. Sugerencias priorizadas

### P0 — antes de crecer a cientos de usuarios

- **Manifiesto fuera de GitHub:** publicar `app-update.json` y `catalogo-manifiesto.json` (y snapshot/delta) en Cloudflare R2 o en una ruta del Worker con caché. El cliente consulta un dominio propio, sin API de GitHub y sin 60/h.
- **Cachear el snapshot en CDN:** R2 + Cache Rules/etag; snapshots inmutables con hash; URLs largas por versión.
- **Reemplazar la PC maestra por Workers/D1/Queues/Cron Triggers:** eventos de sync en D1; procesamiento con Queue o cron; alertas Telegram desde Worker; ack idempotente; TTL y limpieza. La PC maestra deja de ser obligatoria.
- **Token de GitHub del Worker con presupuesto:** medir llamadas por push/pull; si el Worker deja de usar GitHub para sync, el límite desaparece.
- **Idempotencia y reintentos:** `event_id` único por evento, deduplicación, backoff, DLQ y monitor de outbox. 
- **Firma Authenticode** y release con hash firmado; el update nunca debe aceptar un EXE sin verificar.

### P1 — operación sostenible

- **Actualización diferencial del portable** (electron-updater/blockmap) o runtime más liviano; publicar solo cliente y Developer actual (ya automatizado).
- **Monitoreo:** uptime del Worker, última ejecución de sync, eventos pendientes, tasa de error de cada scraper, cobertura de fotos/precios, 429 de APIs.
- **Alertas de operación:** Telegram/Slack al fallar scraper, cobertura < umbral, Worker 5xx o PC maestra sin ack.
- **Proxy de imágenes en R2:** copiar miniaturas o servir como cache con fallback; no depender del CDN de tienda a largo plazo. Revisar términos de uso y derechos de imagen.
- **Rate limiting y CORS** en endpoints del Worker; no exponer tokens; separar auth de usuarios de tokens de servicio.
- **Tests de contrato** para la API de sync y para el manifiesto público.
- **Presupuesto de datos:** borrar deltas viejos (> N días), conservar snapshot actual y últimos 2–3 deltas; el cliente ya cae a snapshot si no coincide.
- **Registro de decisiones:** cambios de modelo de sync, costos y límites por versión.

### P2 — calidad y producto

- **Historial y alertas server-side** para todos los usuarios; evaluar en Worker/Queue en vez de la PC.
- **Telemetría opt-in** y reportes de error con consentimiento; no enviar datos personales.
- **Backups de D1/Worker** y prueba de restauración.
- **Pruebas de carga** del sync (1k eventos) y de descarga concurrente del manifiesto.
- **Separar catálogo público de datos de usuario:** catálogo en R2; API de usuario en Worker.

## 5. Android: qué hay que cambiar

### Bloqueos actuales

- Electron no empaqueta Android. El `.exe` no es reutilizable.
- `MarketMax.exe` de backend + `app/public` por servidor local + adaptador `modo-local.js` son un diseño Windows/escritorio.
- El updater descarga EXE y usa PowerShell para reemplazar el archivo.
- `%APPDATA%`, tareas programadas, PowerShell y el outbox local tienen equivalentes Android distintos.
- Las cuentas y la sesión viven dentro de `cuentas.json` local; no hay login central ni sincronización multi-dispositivo real.

### Fases recomendadas

0. **Preparar el backend:** API REST/JSON de catálogo, auth, usuario, listas, alertas y sync en Worker (D1 + Queues/R2). No depender de la PC maestra.
1. **Catálogo:** manifest + snapshot/delta en R2, con el mismo hash/versionado; imagen vía proxy/CDN propio. El cliente Android solo baja JSON y fotos.
2. **App Android:**
   - Opción rápida: **Capacitor o WebView** reutilizando la UI web actual, con almacenamiento SQLite/Room o IndexedDB nativo, WorkManager para sync y FCM para alertas. Menor tiempo; cuidar rendimiento y tienda.
   - Opción estratégica: **Flutter o React Native** con UI nativa; más trabajo, mejor control en tienda, accesibilidad y rendimiento. 
   - Recomendación: validar API y servidor primero; un prototipo Capacitor sirve para validar producto. No usar Electron.
3. **Almacenamiento local:** SQLite/Room con outbox; cifrar tokens con Android Keystore; no guardar contraseñas; offline-first con last-write-wins documentado o CRDT si hay multi-dispositivo real.
4. **Background:** WorkManager para reintentos y refresh; no depender de proceso vivo. Android puede cortar trabajos; el servidor debe mandar push FCM para alertas.
5. **Distribución:** AAB firmado con Play Console; `versionCode` monotónico; migraciones de DB; políticas de datos y privacidad; probar tamaño de descarga y límites de Play.
6. **Updater:** en Play, actualizaciones por Play; fuera de Play, APK con firma y verificación de hash. No reutilizar el updater PowerShell del EXE.
7. **UI/UX:** touch, pantallas chicas, scroll, fuentes, categorías, carrito y Gestionar; revisar el mismo backlog de accesibilidad/contraste ya hecho para escritorio.
8. **Seguridad:** auth con tokens de vida corta + refresh, scopes, rate limits por usuario/IP, CORS, protección de abuso y auditoría de tokens. 

### Límites Android a vigilar

- Tamaño de descarga en Play; no meter 119 MB de Electron ni catálogo completo en el APK/AAB. Bundles iniciales chicos; bajar catálogo en runtime.
- Restricciones de background/jobs; push obligatorio para avisos oportunos.
- Consumo de datos por imágenes; usar caché, miniaturas y WebP/AVIF si el CDN lo permite.
- Política de Play sobre datos, publicidad, permisos y pagos si se monetiza.
- No puede consultar `releases/latest` de GitHub sin API/rate limit; usar endpoints propios en Cloudflare.

## 6. Resumen ejecutivo

- **Capacidad actual:** uso familiar/decenas de usuarios; el primer cuello es GitHub API sin token (60/h/IP). El segundo, Worker 100k/día y token GitHub 5k/h.
- **Antes de cientos/miles:** manifiesto en CDN propia (R2), sync en D1/Queues, eliminar PC maestra, monitoreo, firma de app.
- **Android:** no es port directo; requiere tratar el catálogo como datos descargables, la sincronización como API cloud y la app como cliente offline-first. Empezar por API + backend, luego Capacitor si validamos rápido o Flutter para producto a largo plazo.
