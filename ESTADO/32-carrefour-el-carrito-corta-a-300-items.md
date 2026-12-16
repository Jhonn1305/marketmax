## 32. Carrefour: el carrito corta a 300 items

### El bug

El carrito de Carrefour (`/api/checkout/pub/orderForm`) acepta como máximo
**300 items por orden**. `carrito.py` usaba `LOTE = 300`, justo en el límite.

Medido con un solo lote:

| Lote enviado | Aceptados | Perdidos |
|---|---|---|
| 240 | 240 | **0** |
| 250 | 250 | **0** |
| 300 | 295 | **5** |
| 400 | 300 | **100** |

Lo que sobra del límite **se descarta en silencio**: el carrito responde 200
pero con menos items. Y un producto que no vuelve se marca **SIN STOCK aunque
tenga stock**. Es un falso "no hay", peor que un error visible.

Con `LOTE=300` y 70 carritos, se perdían ~5 por carrito.

### Lo que NO era

| Hipótesis | Prueba | Resultado |
|---|---|---|
| Es la concurrencia (12 hilos) | mismo lote con 1, 4, 8 y 12 hilos | f alta **1** en todos: no es concurrencia |
| Es el tamaño del lote | 3 repeticiones de 50, 100, 150, 200, 250 | estable hasta 250 |
| Los productos sin stock sí lo tienen | aislados, los 2 casos dudosos | devuelven precio y stock bien |

### El arreglo

`LOTE = 300` → **`LOTE = 250`** (50 de margen sobre el corte).

| | Antes (300) | Ahora (250) |
|---|---|---|
| Carritos | 70 | 84 |
| Productos recuperados | 20.707 / 20.866 | **20.765 / 20.865** |
| Faltantes | 0,76% | **0,48%** |
| Tiempo | 742 s | **710 s** |
| Con stock | 7.415 | 6.557* |

\* La caída de stock **no es del cambio**: el historial ya venía bajando
(7.426 el 6/12 → 7.250 el 7/12 → 7.046 el 9/12 antes del cambio). Es Carrefour.

### La velocidad NO era el cuello de botella

Se midió con 8, 12, 16, 20 y 24 hilos sobre 2.000 SKUs:

| Hilos | Segundos |
|---|---|
| 8 | 25,6 |
| **12** | **19,1** ← el que ya estaba |
| 16 | 25,4 |
| 20 | 20,2 |
| 24 | 20,4 |

**12 hilos ya era el óptimo.** Subir hilos no ayuda. El tiempo de Carrefour
(710 s) viene de ~84 carritos × ~8 s, no de la concurrencia.

### Lo que quedaría para bajar el tiempo (no hecho)

| Idea | Ganancia estimada | Riesgo |
|---|---|---|
| Menos productos: solo los que tienen stock | grande | se pierden los "volvió el stock" |
| Caché de stock entre corridas | media | un cambio de stock tarda en verse |
| Omitir el carrito para productos sin precio en el catálogo | media | hay que verificar cuántos son |
| Aceptar el corte y reprocesar lo perdido | baja | más requests, más tiempo |

**Conclusión honesta:** Carrefour tarda 710 s porque **hay que consultar
20.865 productos uno por uno**. No hay atajo seguro conocido. En Actions, eso
es ~12 minutos de los ~19 totales.

### Las pruebas quedan en el repo

`tests\revision\medir_corte_carrito.py`, `medir_estabilidad.py`,
`medir_concurrencia.py`, `medir_hilos.py`. Sirven para volver a medir si
Carrefour cambia el límite.

---
