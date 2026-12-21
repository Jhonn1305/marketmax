# 01 — Arquitectura

## Flujo general

1. **Scrapers locales** en `VEA/`, `COTO/`, `JUMBO/`, `CARREFOUR/` y `ATOMO/` obtienen catálogos y promociones.
2. **Carga a base** con `db/load.py` y `db/esquema.py` (SQLite `db/marketmax.db`).
3. **GitHub Actions** ejecuta los scrapers y publica el catálogo limpio en el Release `datos-2026-12-20`.
4. **Paquete público** = `index.html` + `modo-local.js` + `datos.json` + `version.json`. Lo arma `utils/publicar_publico_limpio.py`.
5. **Paquete local** = EXE + página embebida + adaptador + cuentas. Lo arma `armar_paquete.py` y lo sirve `cliente/marketmax.py`.

## Capas y responsabilidades

| Capa | Archivo / carpeta | Responsabilidad |
|---|---|---|
| Página | `app/public/index.html` | Un solo HTML con CSS y JS inline: cabecera, hero, búsqueda, categorías, tarjetas, tabla, inventario, carrito, modales. |
| Copia de ajuste | `app/public/index-copia.html` | Copia de trabajo de la página. Al 21/12 es idéntica a `index.html`; si se ajusta una, copiar a la otra al promover. |
| Adaptador local | `app/public/modo-local.js` | Intercepta `/api/*` en el paquete sin servidor, lee `datos.json` y el estado de la cuenta. Las lecturas públicas de catálogo, historial y links no exigen sesión; lo privado queda detrás del login. |
| Servidor y cuentas | `cliente/marketmax.py` | Servidor local `127.0.0.1`, dueño de `cuentas.json`, login, sesiones, cambio/restablecimiento de contraseña, Worker de Telegram y embebido del HTML. |
| Armado local | `armar_paquete.py` | Compila el EXE, arma el paquete, incrusta datos y valida integridad. |
| Armado público | `utils/build_paquete.py`, `utils/publicar_publico_limpio.py` | Genera y publica el ZIP limpio; nunca debe incluir cuentas ni tokens. |
| Datos SQLite | `db/` | Esquema, carga, historial, SEPA, exportaciones. `db/esquema.py` migra tablas faltantes. |
| Scrapers | `VEA/`, `COTO/`, `JUMBO/`, `CARREFOUR/`, `ATOMO/` | Extracción y normalización por supermercado. |
| Worker | `worker/alertas/worker.js` | Endpoints de Telegram: ping de prueba y publicación de alertas por cuenta. |
| Operación local | `scripts/`, `monitor/`, tareas del Programador | Monitor horario, sincronización del Release, respaldos y viejos guardianes. |
| Pruebas | `tests/` | Pruebas de cuentas, pagos simulados de carrito, scrapers, SEPA, Worker y UI. |

## Endpoints relevantes

- **Públicos de catálogo:** `/api/products`, `/api/stats`, `/api/categories`, `/api/stores`, `/api/history/<ean>`, `/api/product_links/<ean>`.
- **De cuenta:** `/api/me`, `/api/login`, `/api/logout`, `/api/password`, `/api/watchlist`, `/api/cart`/estado de cuenta y endpoints asociados.
- **Administración local del EXE:** `/api/local/*` para login/logout, cambio de contraseña, ping de Telegram y restablecimiento.
- **Worker de Telegram:** `/probar` y `/alertas` (ver [[06-Telegram-Bot-ida-y-vuelta]]).

## Decisión de diseño vigente

La interfaz nueva es una **capa visual aditiva** sobre la página existente. Se conservaron los mismos IDs, handlers y funciones de cuentas, compras y almacenamiento. No se tocó el formato de `cuentas.json` ni el protocolo del EXE. Ver [[02-Pagina-y-tarjetas]].

## Paquetes

- **Local privado:** `dist/Carpeta-MarketMax-2026-12-20.zip`.
- **Actualización sin cuentas:** `dist/Actualizacion-MarketMax-2026-12-20.zip`.
- **Público:** asset `marketmax-paquete.zip` del Release `datos-2026-12-20`.
- Detalle y hashes en [[04-Paquetes-y-release]].
