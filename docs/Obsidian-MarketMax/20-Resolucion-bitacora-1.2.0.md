# 20 — Resolución de la bitácora 1.2.0 y carpetas consolidadas

> Publicado en el Release `datos-2026-12-21`; `app-update.json` remoto apunta a 1.2.0. Los cuatro EXE de 1.2.0 están firmados con la misma clave de actualización.

## Carpetas

Al 22/12/2026 quedó una sola carpeta MarketMax en el Escritorio: `D:\Escritorio\MARKETMAX`.

Se eliminaron, después de respaldar sus archivos únicos (cuentas, versión, LEEME, restablecer):

- `D:\Escritorio\marketmax-prueba-ejecucion\`
- `D:\Escritorio\marketmax-prueba-real\`
- `D:\Escritorio\Carpeta-MarketMax-2026-12-20\`

El respaldo chico quedó en `respaldos\carpetas-consolidadas-2026-12-22\`. La copia activa de `cuentas.json` se consolidó en `dist\paquete-juanserra\cuentas.json`; el paquete legacy vigente queda ahí. No se perdieron cuentas, sesiones ni estados.

## Electron 1.2.0

| Edición | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente | `dist/electron/MarketMax-1.2.0-portable.exe` | 119.180.025 | `0052a3e7163ea05fc3f1be2c9c5596001462a87171128a2d6ebc70d68c08bda3` |
| Developer | `dist/electron/MarketMax-Developer-1.2.0-portable.exe` | 121.103.365 | `39cbcc41ce3049fd22dcd8a2cda834e3e4668a9cd10e86885d073f22bc8893db` |

## Puntos de la bitácora 19

1. **Paginación en tarjetas.** Se quitó «Ver en tabla →» de las secciones. Cada sección tiene «‹ Anterior / Página X de Y / Siguiente ›». Al cambiar de página se actualiza solo esa sección; en búsquedas se pagina el resultado en memoria.
2. **Dropdown de exclusivos.** Se quitó «Todas las tiendas». El default es la primera tienda real (VEA) y se normaliza si el valor guardado no existe. La opción y la consulta usan la misma tienda.
3. **Fila de categorías.** La cinta de chips, el selector de categoría y «Gestionar» comparten una fila.
4. **Cinta vacía.** Los botones de categoría ocupan la cinta con scroll horizontal; «Todas las categorías» y «Gestionar» quedan fijos a la derecha, fuera del scroll.
5. **Categoría seleccionada.** El selector muestra «Todas las categorías» o el nombre de la categoría activa. Al hacer clic se abre la lista completa; al elegir una, el botón cambia de estado. Si la categoría no está entre los chips visibles, se inserta como chip activo al lado de «Todas».
6. **Sombra del hero.** El hero bajó a `z-index: 1`; buscador, cinta y controles quedan por encima.
7. **Diferencia mínima.** Ahora es un slider de 0 a 90, paso 5, con valor visible y sincronizado con el filtro oculto.
8. **Modo oscuro.** Tablas con fondo transparente heredado, encabezados legibles, enlaces de tienda adaptados, pills de métricas con clases por tienda, carrito oscuro (incluida la pestaña Detalle) y botones verdes con contraste corregido. Auditoría automática de contraste: **0 textos visibles** por debajo de 2,6:1 en principal, tabla, Ver más y carrito de prueba.
9. **Scroll con Gestionar.** Al abrir `#manual-modal`, `html`/`body` quedan con `overflow:hidden`; el modal tiene su propio scroll y `overscroll-behavior:contain`.
10. **Ayuda de fecha.** Debajo de «Fecha del precio (opcional)» aparece «Si lo dejas vacío se ingresará como precio de hoy.».

## Pruebas

- Cambio tarjetas/tabla: 0 requests al alternar, ~0,2–0,3 s.
- Selector de categorías: 57 opciones en el menú, estado activo, categoría no visible insertada como chip, vuelta a «Todas las categorías».
- Paginación: diff de 1 de 3 a 2 de 3 con cambio real de tarjetas.
- Exclusivos: 5 opciones, sin «Todas», default VEA.
- Modal: bloqueo de scroll activo mientras está abierto y liberado al cerrar.
- `tests/probar_sintaxis_pagina.py`: OK.

## Pendiente

- Fotos de Carrefour, COTO y Átomo (VEA/Jumbo ya aportaron 17.059 URLs).
- Firma Authenticode y actualización de la documentación de imágenes si se completa el scraping.
