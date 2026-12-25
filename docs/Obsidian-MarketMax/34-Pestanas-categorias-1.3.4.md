# 34 — Pestañas, cinta compacta, categorías y fotos (1.3.4)

## Cambios visuales

- La cinta de **Favoritos / Alertas / Tiendas activas** ahora mide justo lo que contienen (`width: fit-content`), no ocupa todo el ancho.
- **Favoritos** y **Alertas** quedan uno arriba del otro; **Tiendas activas** a la derecha.
- Comparador / Inventario / Historial pasan de botones redondeados a **pestañas reales**:
  borde inferior, activa con línea azul, sin fondo tipo pill. Se agregaron `role=tab` y `aria-selected`.
- La fila de **categorías** (chips + desplegable de categorías + **Gestionar**) se movió **debajo** de las pestañas.
  La búsqueda sigue arriba.
- Inventario: contenedor, listas, cabecera, barra masiva y filas pasan al lenguaje visual de tarjetas del programa
  (radios, bordes, sombras, fondos); las filas dejan de usar fondo intenso de supermercado y usan tarjeta clara con texto legible.
- Pestaña Detalle del carrito: se envuelve el contenido en `.mm-cart-detalle`; tablas pasan a filas-tarjeta
  con bordes/radios y colores del programa; se conservan cálculos y textos.

## Explorar categorías

- Nuevo botón **`#mm-explorar-btn`** inmediatamente a la izquierda de claro/oscuro (cabecera).
- Abre una ventana con búsqueda y grupos generales:
  Indumentaria y calzado, Tecnología y electro, Hogar/muebles/textil, Limpieza,
  Perfumería/cuidado personal, Farmacia/salud, Frescos, Almacén/bebidas/despensa,
  Mascotas, Ferretería/automotor/jardín, Juguetes/libros/tiempo libre, Bebés/niños y Otros.
- Cada grupo se despliega y muestra sus subcategorías (categorías reales de `/api/categories`) con cantidad de productos.
- Al elegir una subcategoría se activa el filtro existente y vuelve a Comparador. «Ver todas las categorías» limpia el filtro.
- El buscador muestra solo subcategorías coincidentes y abre los grupos con resultados.

## Fotos: causa y arreglo

No fue la UI. Los datos publicados cambiaron:

| Release | Productos | Sin foto |
|---|---:|---:|
| `datos-2026-12-22-fotos2-caidas` | 51.853 | **0** |
| `datos-2026-12-23` | 51.685 | 322 |
| `datos-2026-12-24` | 51.348 | 329 |
| `datos-2026-12-25` | 51.253 | 325 |

Tiendas afectadas: **Vea 265**, **Atomo 60**.

- **Vea:** los productos por peso usan **RefId** como EAN en `store_prices`, mientras el JSONL tiene la foto bajo su EAN interno.
  `build_paquete.py` ahora indexa imágenes por `ean` **y** por `refid`.
  Prueba contra el JSONL local: **259 de 265** se recuperan por RefId; los 6 restantes son productos que no existían en el snapshot anterior.
- **Atomo:** algunos productos no tienen foto real en el sitio; antes se veía el placeholder oficial
  `es-default-home_default.jpg`, y `Atomo.py` lo descartaba. El constructor vuelve a usarlo cuando falta la foto.
- Cambios en `utils/build_paquete.py`; se dispara el workflow de datos tras commitear para regenerar el release.

**Resultado del workflow (25/12/2026, run 51784545388): success.** Release `datos-2026-12-25` regenerado:
**51.309 productos, 0 sin foto**, zip 3.692.330 bytes. Se recuperaron las 259 Vea por RefId y las 60 Atomo
con el placeholder; las 6 Vea restantes tambien aparecieron en el JSONL de la corrida. La regresion quedo cerrada.

## Pruebas UI (mock)

- Pestañas: `body > .tabs-principales` aplica borde inferior de 3 px y sin fondo pill; la fila siguiente es `mm-cat-row`.
- Favoritos y Alertas: misma X, Alertas debajo; Tiendas activas a la derecha; cinta de 361,5 px (antes ancho completo).
- Gestionar ya no está en `.filters`: está en la fila de categorías.
- Explorar: 11 grupos y 56 subcategorías en mock; al desplegar y elegir una subcategoría, se aplica al filtro `#cat` y cierra la ventana;
  búsqueda «queso» deja 2 grupos / 5 subcategorías; «Ver todas» limpia el filtro.
- Carrito: la pestaña Detalle contiene `.mm-cart-detalle`; sin errores de página.
- `node --check mm-mejoras.js` y `python -m py_compile build_paquete.py`: OK.

## Publicación

| Edición | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente 1.3.4 | `dist/electron/MarketMax-1.3.4-portable.exe` | 119.194.051 | `723f9db95424c726d565e5edaf86b7ae186f244cd415ced1bad1047de5460889` |
| Developer 1.3.4 | `dist/electron/MarketMax-Developer-1.3.4-portable.exe` | 121.119.660 | `6523d38d52f0286be0b2ee10bd93c4abcd1eb2e09b2e725ed5c9e57e1d8dcee2` |

Se podaron los EXE 1.3.3. No se agregaron tiendas nuevas.
