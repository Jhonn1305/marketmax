# 19 — Bitácora de pendientes posteriores a 1.1.4

> Registro pedido el 21/12/2026. Estos puntos quedan **pendientes**; no se implementaron en 1.1.4 ni en el cambio de texto de 1.1.5.

> **Actualización 22/12/2026:** los 10 puntos fueron resueltos en Electron 1.2.0. El detalle y las pruebas están en [[20-Resolucion-bitacora-1.2.0]].

## Por qué aparecieron las fotos

Las fotos no las agregó 1.1.4. El soporte de imágenes ya estaba en 1.1.3. Entre la publicación de 1.1.3 y la de 1.1.4 se scrapearon VEA y Jumbo, se incorporaron 17.059 URLs reales al catálogo y se publicó la versión `2026-12-21-d236b6c7b2`. Al abrir la app después, descargó ese catálogo y las tarjetas mostraron las imágenes.

La cobertura actual es 17.059 de 51.896 productos (32,9 %):

- VEA y Jumbo aportaron URLs; también cubren productos que ganan en otras tiendas.
- Átomo no tiene scraped de imágenes todavía.
- COTO no tiene scraped de imágenes; no se le mandó tráfico nuevo por el incidente de compras online.
- Carrefour no aportó URLs propias en esta tanda.
- Algunos productos de VEA/Jumbo no matchearon por EAN o no tenían imagen en el catálogo raspado.

Ejemplos revisados: los productos Átomo exclusivos (NIVEA, Dove, Ópera) no tienen URL; los COTO exclusivos (Cristal del Lago, NOVEC, JBL) tampoco. La falta de foto no es un error de la tarjeta: el catálogo no trae `image_url` para esos EAN.

## Pendientes

1. **Paginación en tarjetas.** Reemplazar el enlace «Ver en tabla →» de cada sección por un paginador que permita recorrer esas categorías sin salir de tarjetas.
2. **Dropdown «Solo en este supermercado».** Está bugeado: muestra una opción «Todos los supermercados» que no debería, puede decir VEA mostrando productos de Átomo, y arranca como vista por defecto. El default debe ser la primera opción real de la lista y seleccionar VEA debe funcionar aunque sea la primera opción. Quitar la opción «Todos».
3. **Botones de categorías en una sola fila.** Deben quedar en la misma línea que «Todas las categorías» y «Gestionar»: Todas, Almacén, Hogar y textil, Indumentaria de Mujer, Indumentaria Niños, Bebidas, Perfumería, Indumentaria de Hombre, Calzado, Limpieza, Tiempo Libre, Indumentaria Bebés, Electro.
4. **Llenar la cinta vacía.** La franja de categorías tiene un hueco vacío antes de «Todas las categorías / Gestionar». Los botones de categorías deben ocupar esa cinta con scroll horizontal; «Todas las categorías» y «Gestionar» quedan fijos a la derecha, fuera del scroll.
5. **Categoría seleccionada visible.** Al elegir una categoría del dropdown no aparece como botón activo. Alternativa acordada: el dropdown se transforma en el botón de la categoría elegida; al hacer clic de nuevo se despliega la lista. Si se elige «Todas», vuelve a decir «Todas las categorías». «Gestionar» queda siempre fijo a la derecha, fuera del scroll. Los botones de categoría existentes no necesitan aumentar.
6. **Sombra del hero.** La sombra del cuadro azul de «COMPARÁ · ELEGÍ · AHORRÁ / El mismo producto. El mejor precio.» se dibuja por encima de «Gestionar» y de los botones de categorías. Debe quedar detrás.
7. **Diferencia mínima como slider.** El control de «Diferencia mínima» debe ser un slider, no un selector.
8. **Legibilidad en modo oscuro.** Muchas letras quedan oscuras sobre fondos oscuros; el carrito, especialmente la pestaña Detalle, es el peor caso. Definir un formato de colores para toda la app y aplicarlo de forma consistente, tomando como referencia cómo cambia el MarketMax de la cinta superior entre claro y oscuro.
9. **Scroll con «Gestionar» abierto.** Al abrir la ventana de Gestionar, bloquear el scroll de la página de fondo; solo debe poderse scrollear dentro de la ventana.
10. **Ayuda bajo «Fecha del precio (opcional)».** Agregar el texto: «Si lo dejas vacío se ingresará como precio de hoy.»

## Pendiente adicional de imágenes

Ampliar cobertura con scraping de imágenes de Átomo y Carrefour (y COTO cuando se decida reanudar tráfico). Revisar los EAN de VEA que no matchearon. No tocar las URLs ya incorporadas.
