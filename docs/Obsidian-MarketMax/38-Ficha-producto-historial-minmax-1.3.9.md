# 38 — Ficha de producto y trayectoria mínimo/máximo (1.3.9)

## Tarjeta

- Se elimino el menu **Más** y el boton **Ver detalle**. Queda **Agregar** + **Ir a tienda**.
- Toda la tarjeta abre la ficha del producto: click en cualquier zona no interactiva.
  La tarjeta tiene `tabindex="0"`; Enter/Espacio tambien abre.
- Los botones, estrella, campana y link de tienda no disparan el modal.
- El link de tienda ahora esta visible en la tarjeta, no escondido en un menu.

## Ficha (antiguo "Ver más")

- Mismo lenguaje visual que la app: dialogo redondeado, cabecera con **foto**, marca, titulo,
  resumen de mejor precio y cantidad de tiendas, cuerpo con scroll.
- Se mantiene la foto del producto; si no hay imagen, icono de respaldo.
- El modal conserva los periodos 7/30/90/custom y el switch de precio manual.
- "Precios por tienda" reemplaza la tabla vieja de metricas: Variacion, Minimo, Maximo,
  Precio actual e Ir a tienda. Los encabezados de tienda ya no usan los bloques de color
  de cada marca; todos usan el mismo estilo del programa. Los links de tienda tambien.

## Grafico de historial

No hay promedio. Para cada fecha se calcula:

- **Mas barato**: minimo de las ofertas disponibles ese dia; linea azul solida, 3 px,
  puntos grandes. Es la serie mas destacada.
- **Mas caro**: maximo de las ofertas disponibles ese dia; linea ambar punteada, 2 px.
  Destacada pero menos visible que la minima.
- **Resto de tiendas**: una linea fina por super, con el color de su tienda al 20 % de opacidad.
- Si el producto manual esta activo, se agrega una serie punteada violeta.
- Tooltip al pasar mouse/tocar: fecha y precios de esa fecha, ordenados
  Mas barato, Mas caro, manual, tiendas.
- Sin historial en el rango: se muestra "No hay historial para este periodo."
- Tema claro/oscuro adaptado en ejes y grilla.

## Como se obtuvo la referencia

- `D:\Escritorio\Nuevo Documento de texto.txt` llego con **0 bytes**. Se uso el HTML real de
  `https://comparaya.net/p/notebook-hp-pavilion-celeron-n200`.
- Esa pagina usa `ProductGroup` con `hasVariant` (RAM 4GB/8GB), URLs con `?ram=...`,
  un precio "desde" por variante y un historial "de todas las versiones".
  Detalle y plan de variantes en [[37-Matching-sin-EAN-1.3.8]].

## Pruebas (navegador, catalogo real + historial real de Sancor Bebe 2)

- 4 tarjetas; 0 menus `mm-card-menu`; 4 links de tienda visibles; 0 botones "Ver detalle".
- Click en nombre de Sancor abre `#details-modal`; brand `SANCOR BEBE`;
  summary `Desde $2.099 · 2 tiendas`; imagen `naturalWidth=1000`.
- Chart con series `store` (COTO, VEA, Carrefour), `max` y `min`;
  25 puntos con datos en las series principales; 31 dias en historial.
- Tabla: 5 filas (Variacion, Minimo, Maximo, Precio actual, Ir a tienda).
- Link Coto en modal: fondo blanco, texto azul, sin text-shadow ni caja de marca.
- `node --check mm-mejoras.js`: OK; sin errores de pagina.
- No se regeneraron datos: el historial ya existe en shards de Electron.

## Publicacion

| Edicion | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente 1.3.9 | `dist/electron/MarketMax-1.3.9-portable.exe` | 119.196.605 | `0320b5d6b2fbd69bdb11cff42aa287848f5b9ae348798ae09584767cdefd158a` |
| Developer 1.3.9 | `dist/electron/MarketMax-Developer-1.3.9-portable.exe` | 121.122.123 | `fd1329fb50c5c76764554e7528d3bce2d043527454795abd0e59e112a8174c8d` |

Se podaron los EXE 1.3.8. No se implemento todavia el agrupamiento de variantes ni el matching.

## Poda local completada (26/12/2026)

- La app 1.3.7 se cerro y ya no habia procesos MarketMax.
- `limpiar_exes_viejos.py --no-remote` borro 5 EXE viejos de `dist/electron`
  (1.3.7, 1.3.8 y Developer 1.3.6/1.3.7/1.3.8): 573,9 MB.
- Quedan solo `MarketMax-1.3.9-portable.exe` y `MarketMax-Developer-1.3.9-portable.exe`.
  Los accesos directos apuntan a 1.3.9. El Release remoto tambien tiene solo 1.3.9.
