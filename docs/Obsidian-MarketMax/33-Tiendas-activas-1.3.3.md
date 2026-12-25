# 33 — Selector «Tiendas activas» (1.3.3)

## Cambio

- La leyenda «Supermercados a tener en cuenta:» se reemplazó por un botón **«Tiendas activas»** con contador `activas/total`.
- Al pulsar abre un diálogo con el catálogo de tiendas:
  - buscador propio, sin tildes, por nombre o id;
  - tarjetas de tienda en grilla, con avatar de color, nombre y cantidad de productos;
  - cada tarjeta es un switch on/off;
  - barra superior con **Activar todos** y **Desactivar todos**.
- La cantidad de productos se pide a `/api/health` (`total` por tienda). Si falla o no hay dato, la tarjeta muestra «Sin dato».
- El formato reutiliza radios, bordes, sombras y colores del programa; funciona en tema claro y oscuro.

## Selección vacía

Ahora **se puede desactivar todas**:

- `supersExplicitos` distingue “nunca elegí” (todas activas) de “elegí cero” (`[]`).
- Con cero activas, las consultas envían `supers=__ninguna__`; el adaptador local y el servidor no encuentran ofertas.
- Los botones «Activar todos» y «Desactivar todos» cambian el estado de todas las tiendas; el botón muestra `0/5`.
- Si se elige una tienda en el selector de caídas, se activa automáticamente.
- `localStorage.mm_supers` conserva la selección anterior.

## Prueba UI (mock)

- Botón visible: **Tiendas activas · 5/5**; texto viejo «Supermercados a tener en cuenta:» ausente.
- Diálogo abierto: 5 tarjetas; ejemplo: «Átomo · 83 productos».
- Buscador: 5 → 1 tarjeta; búsqueda inexistente: 0 tarjetas y mensaje vacío.
- Toggle tarjeta: 5 → 4 activas, botón 4/5; segundo clic vuelve a 5.
- Desactivar todos: 0 activas; `tiendasActivasEfectivas() = 0`; `supersDeLaConsulta() = "__ninguna__"`; sin errores de página.
- Activar todos: vuelve a 5/5.
- `node --check mm-mejoras.js`: OK.

## Publicación

| Edición | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente 1.3.3 | `dist/electron/MarketMax-1.3.3-portable.exe` | 119.190.479 | `5244fa9d795a3675b274adbb68291a99dbfd044cea7f511445a4bc4ccf471485` |
| Developer 1.3.3 | `dist/electron/MarketMax-Developer-1.3.3-portable.exe` | 121.109.339 | `74c6c43ac80c86ebdb92a6f4adeec5c1d11b8441662f920dd35922c9c2316d56` |

Código y documentación de 1.3.3 commiteados juntos.

## No hecho todavía

- **No se agregó ninguna tienda nueva** ni se implementó el refactor SQLite/FTS.
- Este cambio solo reemplaza la leyenda y deja lista la UI para el catálogo futuro.
