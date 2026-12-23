# 28 — Carrito, tarjetas y filtro de tiendas (1.3.2)

## Carrito

- El panel baja a `top:70px` en escritorio (`62px` en pantallas chicas): queda debajo de la cabecera fija. El botón **Cerrar** es visible y clickeable.
- El botón **Mi carrito** de la cabecera ahora alterna: si está abierto, lo cierra; si está cerrado, lo abre. El botón flotante usa la misma función.
- Scroll: el cuerpo y el pie del carrito tienen su propio scroll; cuando el cursor está sobre una zona que no puede scrollear (cabecera, pestañas) o el scroll interno llegó al límite, la rueda se reenvía al documento exterior. Ya no queda bloqueado el scroll de la página.
- Tarjetas de producto del carrito rediseñadas con lenguaje de tarjetas del programa: borde/radio/sombra, título destacado, chip de tienda con color, precio unitario, promo, motivo, transferencia y cantidad.
- Cada tarjeta tiene **drag handle `⋮⋮` a la izquierda**. Se puede arrastrar para:
  - mover el producto a otra bolsa (comportamiento anterior);
  - reordenar dentro de la misma bolsa.
- Botón **🚩** de producto incorrecto (alterna marca) y botón **🗑** para quitarlo. Se eliminó el botón ✓ de «producto correcto». El motivo y la marca siguen guardándose en `verificado`/`motivo` para no romper compras viejas.
- Quedan sin cambio: cantidades, transferencia entre bolsas, promociones, totales, Detalle, ahorro y Guardar compra.

## Tiendas a tener en cuenta

- El adaptador local ahora lee el parámetro `supers` de `/api/products`. Antes lo ignoraba; por eso destildar una tienda no cambiaba nada.
- Para cada producto calcula precios, `n_supers`, menor/mayor y ganador **solo con las tiendas activas**. Un supermercado destildado no participa en Diferencias, Empates, Exclusivos, Caídas, ni en el paginado/listados.
- La pestaña **Ver más** sigue mostrando links e historial de todas las tiendas: sirve como ficha informativa aunque una tienda esté fuera de las comparaciones.
- Después de destildar una tienda, las secciones de tarjetas y la vista lista recargan con el filtro nuevo. La selección sigue guardada en `mm_supers`.

## Pruebas

- Mock UI: carrito abierto y=70; `elementFromPoint` sobre **Cerrar** devuelve el botón; botón superior cierra; 2 tarjetas con 2 handles, 0 checks, 2 flags y 2 botones de borrar; marcar/desmarcar incorrecto funciona; scroll exterior con rueda sobre cabecera del carrito pasó de `scrollY=600` a `400`.
- API local: total Diferencias con 5 tiendas `26`; con VEA destildado `25`.
- Checkbox de VEA actualiza `supersActivos` a `['coto','jumbo','carrefour','atomo']` y `localStorage.mm_supers`.
- `tests/probar_sintaxis_pagina.py`: OK.

## Publicación

| Edición | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente 1.3.2 | `dist/electron/MarketMax-1.3.2-portable.exe` | 119.189.700 | `0eaf8966fb1acca80139f82c6cce5ea4e98e0980ef8a75184d1a92b546710393` |
| Developer 1.3.2 | `dist/electron/MarketMax-Developer-1.3.2-portable.exe` | 121.111.253 | `9370953a3cdb72f3cd7b856bd1d4ff7b61340f3236f33c6c60db480440d13575` |

Al publicar se podaron los EXE 1.3.1. El backend local sigue siendo el de 1.3.1 (alta central de cuentas); no hubo cambios de backend en 1.3.2.
