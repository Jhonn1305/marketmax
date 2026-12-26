# 43 — 1.5.1: buscador de tiendas, bug de tarjetas y Ejemplo real

## Buscador en modal Exclusivo

- `mm-excl-dialog` ahora tiene `input#mm-excl-buscar` (search, focus al abrir).
- Filtra las tiendas por nombre o id, sin tildes; alcanza con partes del texto
  (ej. `coto`, `atomo`).
- Si no hay coincidencias: `No hay tiendas que coincidan con “…”`.
- Al abrir se limpia y se enfoca. La lista se re-renderiza sin tocar el input.
- Reusa el estilo `.mm-tiendas-search`; se agrega `.mm-excl-search` para el padding.

## Bug visual lista -> tarjetas

Causa: al filtrar en vista tabla, `mmRenderCards` de base escribía 50
`article.mm-card` dentro de `#mm-cards`, que seguía teniendo la clase
`.mm-secciones` (flex column) de la vista tarjetas. Al volver a tarjetas, esos
hijos directos quedaban estirados a ancho completo hasta que `cargarSecciones()`
traía las 3 secciones.

Fix: en `window.mmRenderCards`, cuando `esTabla()`, se reemplaza el contenido
por `<div class="mm-cards-empty">Cargando tarjetas…</div>` antes de marcar
stale. La vista tarjetas ya no muestra tarjetas viejas gigantes; muestra
placeholder hasta que llegan diff/caída/exclusivo.

Verificado: en tabla tras filtro `Almacén`, `#mm-cards` tiene 0 hijos `.mm-card`
y 1 placeholder. Al volver a tarjetas queda placeholder; al cargar: 3 secciones,
36 tarjetas. Sin errores de página.

## Ejemplo real

- Antes elegía la fila con más ofertas disponibles.
- Ahora `renderHeroPreview` usa `window.__mmHeroDiffRow` (primera fila de la
  vista `diff`) y la guarda en cada render de `diff`; en otras vistas mantiene
  esa fila. Es el #1 de **Más barato que en otro lado**.
- Verificado: EAN `7795254526460` (`Rúcula Por U`) es primera fila diff y hero.
- Al cambiar a Caída el hero sigue igual; sin errores.

## Archivos

- Overlay: `D:\Juan\ChatsDeepseek\mm-mejoras.js` y `mm-mejoras.css`.
- Base: `app/public/index.html` (y `index-copia.html`) para hero y wrapper.
- Inyectado con `inject_mejoras.py`; probado en sitio real estático con
  `test-real-data-136` y Playwright.

## Publicación 1.5.1

- Release de app: assets `MarketMax-1.5.1-portable.exe`,
  `MarketMax-Developer-1.5.1-portable.exe`, `app-update.json`.
- Cliente: 120.665.856 bytes, SHA-256 `93fdf6b5aab128a699687c7e25a7babe46cf44a3c60bf683ecb1364e59f76e43`.
- Developer: 122.593.544 bytes, SHA-256 `2347b85e21cf97e755c245d3fdfa600a34fcc964c0ffa3e94eb014189b743ea9`.
- La limpieza local de los EXE 1.5.0 quedó pendiente: `MarketMax-1.5.0-portable.exe`
  estaba en uso por una instancia abierta. No se forzó el cierre.
