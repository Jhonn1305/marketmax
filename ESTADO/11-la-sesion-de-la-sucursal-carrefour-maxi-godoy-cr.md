## 11. La sesión de la sucursal: Carrefour Maxi Godoy Cruz

### El problema de raíz

El **Nestlé Chocolate Semiamargo 25 grs** seguía apareciendo con stock. El
usuario lo veía con el botón de compra reemplazado por un cartel gris
**"No Disponible"**, pero todas nuestras consultas decían `IsAvailable=True`.

**La causa: no teníamos sesión.** Todas las mediciones de Carrefour se hicieron
sin cookie, sin sucursal elegida. El usuario tenía **Godoy Cruz** seleccionada
en su navegador, y para esa sucursal el producto no existe.

### La cookie

```
vtex_segment decodificado:
    channel  : 1
    regionId : SW#carrefourar0059;carrefourar0899
    facets   : coordinates=-68.8474772, -32.9224705   ← Godoy Cruz
```

`carrefourar0059` es la sucursal. **No es ninguna de las 9 que devuelve el
endpoint de regiones con CP 5501** — por eso nunca la habíamos encontrado.

Con la cookie, la MISMA consulta cambia:

| Producto | Sin cookie | Con cookie |
|---|---|---|
| Nestlé Semi Amargo | `IsAvailable=True` · $596,43 | **`IsAvailable=False`** · $2.209 |
| Nestlé 90g | `IsAvailable=True` · $3.465 | `IsAvailable=True` · $3.465 |

**El precio 2.209 coincide con el cálculo del usuario:** la ficha mostraba
`$ 8.836,00 cada 100 G` y el producto es de 25 g → `8.836 × 0,25 = 2.209`.

### El impacto medido (muestra de 1.500)

| | |
|---|---|
| Misma disponibilidad | 983 |
| **Distinta** | **517 (34,5%)** |
| → sin cookie SÍ, con cookie NO | **509** |
| → sin cookie NO, con cookie SÍ | 8 |
| Con stock | 1.193 → **692** |

Precios: **288 cambian (19,2%)**, 185 suben y 103 bajan.

### La decisión: cookie solo para el stock

```
stock  = IsAvailable CON cookie de la sucursal
precio = sellingPrice del carrito   (NO se toca)
```

La cookie se usa **únicamente** para `IsAvailable`. El precio sigue saliendo
del carrito porque la cookie también lo mueve en el 19% de los productos, y en
las 12 fichas comparadas el carrito ya cubría las promociones que la API no ve
(ej. `Set vasos pampa`: ficha $11.394, API $18.990).

### El resultado

```
sucursal: 21369/21369 con disponibilidad real
21369 productos | 7512 con stock
Verificacion web: 10 coinciden, 0 distintos → 100%
```

| | Antes | Después |
|---|---|---|
| Carrefour con stock | 16.039 | **7.144** |
| Nestlé Semi Amargo | con stock, $596 | **sin stock** ✓ |
| Comparables | 11.598 | 9.687 |

**El mínimo de integridad de Carrefour bajó de 10.000 a 6.000**: 7.144 es el
número real ahora, y el mínimo viejo habría hecho fallar el informe todos los
días.

**Estado: CORREGIDO y verificado.**

---
