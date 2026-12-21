# 02 — Página y tarjetas

## Fusión visual

La página principal nace de una fusión de patrones visuales, sin copiar código, logos, fotos ni fuentes ajenas:

- **PreciosLibres:** base de comercio limpio, tarjetas blancas, precio destacado, descuento y botón verde.
- **RadarLibre:** cabecera azul oscuro, buscador protagonista, acento amarillo y contadores.
- **SoloPrecio:** etiquetas de oferta, buscador redondeado y descubrimiento simple.

## Estructura visible

- Cabecera fija azul con marca MarketMax, localidad, ingreso/cierre y carrito.
- Hero oscuro con titular, propuesta y cuatro estadísticas.
- Buscador, selector de categorías y botón Gestionar.
- Chips de categorías (se cargan desde `/api/categories`).
- Pestañas Comparador, Inventario e Historial.
- Grilla de tarjetas: 4 columnas en escritorio, 2 en móvil.
- Cada tarjeta tiene icono de categoría, descuento, favorito, campanita, marca, nombre, supermercado, oferta, precio, disponibilidad, **Agregar**, **Ver más** y **Ver tienda ↗**.
- Toggle **Ver como tabla** para la vista comparativa completa.

Las fotos de producto no están en el catálogo actual. Se usan iconos/emojis por categoría como marcador visual, sin descargar imágenes de terceros.

## Cambios funcionales del 20/12

- **Ver más:** se corrigió el adaptador para que `/api/history/<ean>` y `/api/product_links/<ean>` sean públicos de solo lectura. Antes pedían sesión y el gráfico fallaba con `currentHistoryData is not iterable`. Además, la página normaliza el historial si la API devuelve un error.
- **Ver tienda ↗:** agregado en cada tarjeta; abre en pestaña nueva el link del supermercado con el mejor precio. Usa `rel="noopener noreferrer"`.
- **Texto de ahorro:** reemplazado `-76% vs. 2º` por `-76% más barato`.
- **Móvil:** se agregó `meta viewport`; a 390 px no hay desbordamiento horizontal y las tarjetas quedan en dos columnas.

## Cómo está implementado

- La mayor parte del tema está en un `<style id="mm-copia-tema">` al final del `<head>` (secciones de cabecera, hero, búsqueda, chips, grilla, tabla y responsive).
- La capa de tarjetas está en un `<script>` al final del `<body>`: `mmRenderCards`, `mmCardAdd`, `mmCardDetalle`, `initCopiaUI`, categorías y toggle de vista.
- `loadProducts` guarda `window.__mmUltimosDatos = data` y llama a `window.mmRenderCards(data)`.
- Favoritos y campanita usan las mismas clases y funciones originales; el contador del carrito se sincroniza con `#cart-count`.
- **No se reescribió** la lógica de cuentas, compras, inventario, alertas ni historial.

## Archivos

- `app/public/index.html` — producción.
- `app/public/index-copia.html` — copia de ajuste; al 21/12 idéntica.
- `app/public/modo-local.js` — adaptador; rutas públicas de historial y links moved antes del control de sesión.
- `docs/capturas/` y `docs/Obsidian-MarketMax/Adjuntos/` — capturas de escritorio y móvil.

![[Adjuntos/copia-escritorio.png]]

![[Adjuntos/copia-movil-tarjetas.png]]
