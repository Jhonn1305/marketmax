# 58 — Fix EAN cruzado Fravega (Traviata vs colchón)

## Caso

Producto `7790040144071`: “Galletitas Crackers Sabor Original Traviata 108g”
(la tarjeta de la app lo llamaba “Galletas D Agua Traviata Clasica 108” según
la tienda).

Fravega no vende ese producto. Su ficha de colchón:

- SKU `22471788`
- título: “Colchon Simmons Beautyrest Silver – 1 Plaza 190 X 80”
- GTIN informado por Fravega: **7790040144071** (verificado por GraphQL)
- precio: $2.105.549; descuento Fravega: 23%

Era un dato erróneo de Fravega. Nuestro scraper agrupó por GTIN y sumó la oferta
del colchón al producto de galletitas.

Efectos visibles:

- `Diferencia extrema (2661.9x: atomo $791 vs fravega $2,105,549)`;
- mínimo real $791;
- badge “-100% más barato” porque `(max-min)/max = 99,96%`;
- “23” era el `discount` de la ficha del colchón, no de las galletitas;
- “5 tiendas” era la cantidad de tiendas con oferta (Atomo, Coto, Carrefour,
  Jumbo y Fravega). No es un contador global de 6. VEA no tenía el producto.
  Después de descartar la oferta Fravega quedan **4 tiendas**.

La cuarentena no ocultaba la tarjeta; solo desactivaba “Agregar”.

## Fix

`db/load.py`: antes de armar precios, descartar la oferta Fravega cuando:

- está disponible y tiene precio, y
- su precio es **>6x** la oferta más barata de las otras tiendas.

Así se elimina la oferta con EAN cruzado y su precio, descuento y link.

Prueba en copia: 45 ofertas Fravega descartadas; el EAN de Traviata quedó
`quarantine=0`, sin fila Fravega con precio y con Atom $791 / Coto $967 /
Carrefour $970 / Jumbo $1.000.

## Verificación en release

- Corrida `52265529713`: **success**.
- Release actualizado; base con **0** productos en `Diferencia extrema`.
- EAN `7790040144071`: `quarantine=0`, 4 tiendas, sin descuento “23”.

La app debe actualizar/recargar el release para ver el cambio.
