## 2. El cambio más grande: Carrefour pasó a leer del carrito

### El problema original

El 2/12 el producto **Nestlé chocolate con maní 90 grs** mostraba **$1.887,30**
en nuestra página. La ficha de Carrefour mostraba **$3.465,00**.

Investigado en 22 sondas numeradas (`tests/revision/80-134`), se aisló la causa
en dos pasos:

1. **La cookie `vtex_segment`.** El scraper pedía el catálogo con la región de
   Mendoza en la cookie. Esa región son **9 sucursales juntas** y VTEX toma el
   **más barato**. Aislando cada sucursal: solo `carrefourar0029` (Hiper
   Mendoza Azul) devuelve 1.887,30; las otras 8 devuelven 7.700.
   → **Se sacó la cookie del catálogo.**

2. **El catálogo no ve las ofertas.** Sin cookie, el catálogo devuelve el
   precio de lista. Medido contra 20 fichas reales con promo:
   **el catálogo acertó 0 de 20, el carrito 18.**

### La solución

Módulo nuevo: **`CARREFOUR/carrito.py`**.

Se pide un **carrito real** (`orderForm`, no la simulación) con hasta 300
productos y 50 unidades de cada uno. De cada línea se toma `sellingPrice`.

```
precio = sellingPrice / unitMultiplier / 100
```

La misma fórmula sirve para productos por unidad y por kilo, sin `if`.

### Lo que se midió antes de implementarlo

| Medición | Resultado |
|---|---|
| Productos por carrito | **300** (tope duro `cartMaxProductCountReached`) |
| Unidades por línea | **50** (tope `itemMaxQuantityLimitReached`) |
| Carritos seguidos sin bloqueo | 30+ (cero 403/429) |
| Ritmo con 16 hilos | **840 productos/s** |
| Tiempo para 20.608 productos | **~90 segundos** |
| Peticiones por lote | 2 (crear carrito + agregar productos) |

### El stock

El `IsAvailable` del catálogo **miente**: aparece "sin stock" y al rato "con
stock" otra vez. El `quantity` del carrito es estable 5 de 5 veces y coincide
con la matriz de cantidades (1/2/3/5/10/20/50/100): cada producto se queda en
**su propio número**.

Regla: si el producto no entra al carrito, **no hay stock**. Si entra, el
`quantity` es el stock. Con tope 50 significa "50 o más".

### Los productos por kilo

`unitMultiplier != 1` los identifica sin adivinar por el nombre: **127** de
2.551 revisados. El carrito multiplica el precio por el multiplicador:

| Producto | um | Catálogo | Carrito |
|---|---|---|---|
| Papa | 0,3 | 2.049,00 | 614,70 |
| Cebolla | 0,2 | 1.989,00 | 397,80 |
| Peceto | 2,4 | 21.900,00 | **52.560,00** |

`selling == catálogo × um` en **127 de 127**. Dividir por `um` recupera el
precio de la ficha.

**Ninguno de los 127 tiene descuento**, así que no existe el caso "por kilo Y
con promo": la fórmula `selling / um` los cubre a todos igual.

### El filtro de desplome

De 17.122 productos disponibles, **5** bajaron más de 2x. Tres eran falsos:

| Producto | Catálogo y ficha | Carrito | Factor |
|---|---|---|---|
| Mantecol 3,4 kg | $108.990 | $2.490 | 44x |
| Queso bocconcino Wapi | $7.385 | $174 | 42x |
| Abrelatas premium | $12.990 | $1.490 | 9x |

Los tres venían **sin `priceTags`**: el carrito no declaraba ningún descuento,
solo mentía. Regla nueva (`UMBRAL_DESPLOME = 2.0` en `Carrefour.py`): si el
carrito da menos de la mitad del catálogo **y no hay priceTag**, se descarta y
se usa el del catálogo. En la corrida real descartó **3** de 20.962.

---
