## 9. El stock de Carrefour: las dos fuentes mienten

### Síntoma

**Chocolate Semi Amargo Nestlé 25 grs** aparecía con stock en Carrefour ($596)
por encima de COTO, pero la ficha de Carrefour decía **"No Disponible"**. Y el
usuario lo cortó bien: *"el precio que muestra no importa, sino que el producto
se muestra por encima de COTO y ni siquiera tiene stock"*.

### Lo que se midió

Se cruzaron las dos señales sobre los **20.854** productos de Carrefour:

| API `IsAvailable` | Carrito acepta | Cantidad |
|---|---|---|
| SÍ | SÍ | 16.084 |
| SÍ | NO | 484 |
| **NO** | **SÍ** | **4.170** ← el problema |
| NO | NO | 116 |

El carrito aceptaba **4.170 productos que el catálogo daba por agotados**.

### Quién acierta: se abrieron 25 fichas

Se abrieron fichas reales de los grupos en conflicto, en dos tandas:

| Ronda | La API acierta | El carrito acierta |
|---|---|---|
| 12 fichas | 10 | 2 |
| 15 fichas | **15** | **0** |
| **Total** | **25 de 27** | **2 de 27** |

### La causa

El carrito acepta hasta 50 unidades de productos agotados cuando la validación
de stock no se dispara en ese lote. **El `quantity` no significa "hay N":
significa "no me frenó".** Quedó demostrado en la sonda 112: un solo SKU pidió
200.000 unidades y devolvió `quantity: 50` con `itemMaxQuantityLimitReached`.

La regla anterior ("si el carrito lo acepta, hay stock") estaba al revés.

### La corrección

```
hay stock  =  la API dice disponible  Y  el carrito no lo rechaza
```

**El carrito puede quitar stock, nunca agregarlo.** Aplicada el 4/12:

```
carrito: 2808 precios corregidos, 3749 sin stock
         (3 desplomes descartados, 3625 los dio por agotados el catalogo)
21370 productos | 17621 con stock
Verificacion web: 10 coinciden, 0 distintos → 100%
```

Carrefour pasó de **16.039 a 16.039** productos con stock (los 3.625 falsos
positivos salieron, y entraron los nuevos del día).

### El tercer caso: el Nestlé Semi Amargo

Ese producto **sigue apareciendo con stock**, y está bien que así sea según las
fuentes: la API dice `Available=True` y el carrito lo acepta con 50.

```
JSONL   : price=596,43   avail=True
API     : disp=True      ← dice disponible
CARRITO : qty=50         ← dice disponible
FICHA   : "No Disponible"
```

**Las dos fuentes coinciden y las dos se equivocan.** La ficha tiene su propia
disponibilidad (por sucursal) que ninguna de las dos APIs expone. Es un tercer
tipo de fallo, **sin solución automática conocida**.

**Estado: PARCIAL.** 3.625 falsos positivos corregidos; el caso de la ficha
requiere revisión manual (ver sección 10).

---
