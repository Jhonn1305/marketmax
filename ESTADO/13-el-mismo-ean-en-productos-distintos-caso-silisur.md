## 13. El mismo EAN en productos distintos (caso Silisur)

### El síntoma

El usuario reportó que la página mostraba:

```
Shampoo Lava Coche Silisur Siliconado Manzana X 600cc
SILISUR   $4.976   Carrefour   -60%
EAN 7796399000563
```

Pero la ficha de Carrefour decía **"Lava autos Silisur con silicona 600 cc."**
a **$ 8.449,35**.

### La causa

**Tres cadenas usan el EAN `7796399000563` para productos distintos:**

| Cadena | Precio | Qué dice |
|---|---|---|
| VEA | $12.490 | "Shampoo Lava Coche Silisur Siliconado Manzana X 600cc" |
| Jumbo | $12.499 | "Shampoo Lava Coche Silisur Siliconado Manzana X 600cc" |
| COTO | $ 6.039 | "Shampoo Siliconado 600cc Manzana Silisur" |
| **Carrefour** | **$4.976** | **"Lava autos Silisur con silicona 600 cc."** |

El sistema guarda **un solo nombre por EAN** (el último que se cargó), así que
mostraba el de Jumbo con el precio de Carrefour. Comparaba un shampoo con un
lava-autos.

Los precios eran la pista: $4.976 contra $12.490 **es 2,5 veces menos**. Si
fuera el mismo producto no podría costar eso.

### Lo que se midió

| | |
|---|---|
| EAN en 2+ cadenas | 18.460 |
| Con nombres distintos (<40% de palabras) | 1.344 |
| **Con nombres distintos Y >30% de diferencia de precio** | **547** |

El nombre solo no alcanzaba: Átomo escribe `HARINA DE MAIZ PRESTOPRONTA` y VEA
`Polenta Presto Pronta` — el mismo producto. Son los mil falsos positivos.

### La corrección (dos partes)

**1. El nombre que se muestra es el de la cadena que GANA en precio.**

```
nombre global del EAN : "Shampoo Lava Coche Silisur Siliconado Manzana X 600cc"
ganador               : carrefour ($4.975,96)
nombre del ganador    : "Lava autos Silisur con silicona 600"
```

Se reconstruye del slug del link (`nombreDesdeLink`). Abajo, en gris chiquito,
queda el nombre de la otra cadena para no perder trazabilidad.

**2. La alerta necesita las DOS condiciones.**

```js
nombres distintos (ratio < 0.5)  Y  precios distintos (> 30%)
```

| | |
|---|---|
| Con solo nombre distinto | 1.344 alertas (falsos) |
| **Con nombre Y precio distintos** | **547 reales** |
| En la práctica (muestra de 200 filas) | **8 (4%)** |

La fila muestra `⚠ posible producto distinto`.

### Tres errores corregidos en el camino

1. **`nombreDesdeLink` devolvía vacío.** Los links de Carrefour y Jumbo
   terminan en `.../slug/p`; el regex se comía el nombre entero.
2. **Las funciones quedaron dentro del handler** de `/api/products` por un
   error de indentación, y no eran accesibles.
3. **El umbral estaba justo en el borde.** El Silisur daba ratio exactamente
   `0,40` y la condición era `< 0.4`. Se subió a `0,5`.

**Estado: CORREGIDO.**

**Limitación:** COTO no aporta nombre porque sus links son códigos
(`R-00247555-00247555-200`). En el Silisur solo se compararon
VEA/Jumbo contra Carrefour; COTO quedó afuera.

### Cuidado: el JSONL no es la base (error propio, 9/12)

Al comparar la verduleria de Jumbo y VEA reporte "31 de 36 productos con precio
distinto" y "el Kiwi de VEA sale a 158.333". **Las dos cosas estaban mal.**

El JSONL de un super conserva el precio de productos **sin stock** (VEA deja
158.333, 295.826 y otros valores basura en granel). load.py los descarta
porque vailable=False, asi que **nunca llegan a la base ni a la app**. La app
mostraba el Kiwi de Jumbo a 11.990 y el de COTO a 9.999, que es lo correcto.

La comparacion valida es **contra la base, y solo entre productos con stock de
ambos supers**. Con ese filtro hay 32 productos comunes, **0 con precios
absurdos**, y las diferencias son creibles (-25% en frutos secos de Jumbo por
una promo 3x4 real; +-1-11% en perecederos).

Es la misma clase de error que el caso price vs price_final de VEA
(seccion 31): **mirar el dato equivocado**. Antes de afirmar que un precio esta
mal, verificar de donde sale.

---
