# 40 — Imágenes, badges, selector exclusivo y avisos (1.4.1)

## Imagenes: causa y arreglo

**Causa:** la cola de imágenes usaba un contador global (`imgActive`) y solo lo bajaba con
`load`/`error`. Si una tarjeta se reemplazaba mientras la imagen estaba cargando, el evento podía
no llegar nunca a la nueva vista: la ranura quedaba trabada. Al abrir pantalla completa se sumaban
400 imágenes a la cola y ninguna avanzaba hasta cerrar y reabrir la app.

Tambien habia `IntersectionObserver` reutilizado con nodos viejos y `loading="lazy"` que podia
retrasar la carga aun despues de decidir mostrarla.

**Arreglo en `mm-mejoras.js`:**

- Seguimiento por imagen (`MMD.imgLoading`), no por contador suelto.
- Poda de imágenes desconectadas/obsoletas antes de despachar.
- Timeout de 18 s por imagen.
- Reintento automático una vez con cache-buster (`_mmretry`).
- `loading='eager'` al iniciar; maximo 6 cargas simultaneas.
- Las imágenes del grid de pantalla completa tienen prioridad (`unshift` en la cola).
- Si falla definitivamente, se quita la imagen rota; la tarjeta mantiene el icono de respaldo.
- No se agrego botón de refresco: se corrigio la causa. Cerrar/reabrir ya no debería ser necesario
  para destrabar la cola.

## Pantalla completa: colores y paridad

- Causa: las tarjetas fuera de `.mm-seccion` no recibian las reglas de tienda (borde superior,
  fondo de media, pill y punto de color). Ahora esas reglas se aplican con
  `:is(.mm-seccion, .mm-focus-grid)`.
- Probado claro y oscuro: el `.mm-card` del grid tiene el mismo `border-top-color`,
  fondo de `.mm-store-pill` y color del dot que la tarjeta principal para la misma tienda.
- Badges de tarjeta se ven iguales en pantalla completa porque usan el mismo `tarjeta()`.

## Etiquetas de diferencia y descuento

- Orden en la tarjeta: primero la diferencia de precio (`-73% más barato` en azul) y debajo
  el descuento de tienda si existe (`70%Dto` en ámbar).
- `30%`, `-30%`, `30 %`, `60%Dto` se normalizan a `X%Dto`; ofertas condicionales (`6x5`, `2da`)
  se dejan tal cual porque no son porcentaje de la unidad.
- Se elimino la duplicacion de descuento en `.mm-card-meta` y la repeticion verde de
  `-X% más barato` junto al precio.
- En la ficha del producto, al lado de `Desde $... · N tiendas`, se agregan los mismos badges:
  azul para diferencia, ámbar para descuento. Ej.: `-73% más barato` + `70%Dto`.
- En la seccion Caida el badge sigue representando caida historica (`-X%`); no se llama
  “más barato” porque no compara contra otra tienda.

## Selector de tienda para exclusivos

- Se reemplazo el `<select>` por un boton `.mm-excl-picker` (`Tienda | VEA | ▾`).
- Abre un dialogo con las tiendas disponibles; una sola seleccionada, con avatar, nombre y tilde.
- La eleccion actualiza `MMD.controls.exclSuper`, el control base si existe, el nombre de todos
  los botones del selector (seccion y pantalla completa) y recarga las tarjetas.
- Funciona tambien dentro del control de pantalla completa de `excl`.
- En modo local no existe `#excl-super`; el codigo lo tolera sin error.

## Avisos guia

- Junto a la cinta de tiendas activas: aviso de iniciar sesion en la tienda oficial para ver
  precio de region; el precio final puede variar por sucursal o medio de pago.
- Al final de la vista de tarjetas: “Antes de comprar” con recordatorio de actualizacion de precios,
  stock, envio y sesion oficial. Se oculta en vista tabla.
- Estilo muted, sin tapar productos; en 1440 px queda a la derecha de la cinta (x=433,5;
  la cinta termina en 421,5) y al final de las secciones.

## Tamano de pagina

- Opciones: **100, 200, 400, 800**; por defecto 400. Se quito el texto `4 × 100`.

## Pruebas

- Etiquetas: tarjeta de prueba `-73% más barato | 70%Dto`; sin `.mm-offer-chip` duplicado;
  ficha `Desde $2.999,7 · 2 tiendas` + badges `-73% más barato` y `70%Dto`.
- Colores claro: borde `rgb(111,191,115)`, pill y dot iguales en tarjeta principal y fullscreen.
  Oscuro: fondo `rgb(17,31,53)`, borde/pill/dot iguales.
- Pantalla completa: opciones 100/200/400/800; 400 tarjetas; 6 imagenes cargadas arriba.
- Selector exclusivo: 5 opciones, activa VEA; elegir COTO cierra, cambia boton a COTO y
  primeras cards pasan a COTO; en fullscreen cambiar a VEA mantiene dialogo abierto y actualiza.
- Paginacion superior de seccion: siguiente -> `Página 2 de 871`; imagenes cargadas despues
  del cambio (6 `img.ok`), sin trabar la cola.
- Avisos: ambos presentes; `mm-helper-cinta` 560×39,9 a la derecha de la cinta.
- `node --check mm-mejoras.js`: OK; sin errores de pagina.

## Publicacion

| Edicion | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente 1.4.1 | `dist/electron/MarketMax-1.4.1-portable.exe` | 119.200.590 | `3e3126d3c9aa83d383fd9b287901a450fdf54c61449e3d48f63eabcc3ba22cff` |
| Developer 1.4.1 | `dist/electron/MarketMax-Developer-1.4.1-portable.exe` | 121.123.195 | `fa75974b79a6ee33594296e0ff90897d99d0365f1d907e75c1b58e60145bd30a` |

Se podaron los EXE 1.4.0. No se toco SQLite/FTS ni se agrego Fravega.
