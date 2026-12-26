# 46 — 1.5.2: bug de tarjetas cuando la respuesta llega tarde

## Caso que quedaba

El fix 1.5.1 limpiaba `#mm-cards` solo si `esTabla()` era verdadero al llegar
`mmRenderCards`. Quedaba una carrera:

1. estás en vista tabla y cambiás categoría/filtro;
2. el `loadProducts` de tabla sigue en vuelo;
3. cambiás a tarjetas antes de que responda;
4. la respuesta llega con `esTabla()` ya falso: el render base pinta 50
   `article.mm-card` directo en `#mm-cards.mm-secciones` (flex column);
5. se ven grandes hasta que `cargarSecciones()` reemplaza por las 3 secciones.

Por eso pasaba de forma intermitente, sobre todo primeras veces al cambiar
filtro y enseguida vista.

## Fix

En `window.mmRenderCards` (overlay) se reemplaza siempre el contenido por
`<div class="mm-cards-empty">Cargando tarjetas…</div>` inmediatamente después de
llamar al render base, **sin importar la vista actual**. Después:

- si `esTabla()`: se marca stale y no se cargan secciones;
- si tarjetas: `cargarSecciones()` reemplaza el placeholder al terminar.

Así ninguna respuesta de tabla puede dejar 50 tarjetas planas visibles en la
vista de tarjetas.

## Prueba

Playwright con `test-real-data-136`:

- se simula respuesta tardía en tarjetas llamando `mmRenderCards(últimosDatos)`
  con el contenedor en secciones: queda `cards=0`, `placeholder=true`,
  `kids=1`, clase `mm-cards mm-secciones`;
- luego: 3 secciones, 36 tarjetas, sin errores;
- filtro en tabla (`Almacén`): 0 tarjetas viejas, placeholder;
- volver a tarjetas: 3 secciones normales.

## Publicación

Versión 1.5.2 publicada:

- Cliente: 120.667.402 bytes, SHA-256
  `59138ede45a25ed3b5e840d71cc8680aafa68a145ea6df863a5f22c289796b4f`.
- Developer: 122.594.770 bytes, SHA-256
  `e01b8ec3fb853a4bccf1941d1d8fb9593012200fa16458f6ffc209284b00a4b0`.
- Los EXE locales 1.5.0/1.5.1 se podaron en esta publicación.
