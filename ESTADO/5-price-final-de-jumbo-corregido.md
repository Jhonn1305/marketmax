## 5. `price_final` de Jumbo: corregido

### Síntoma

El producto **Pack Acc Baño Básico Líneas Surt Krea**:

| Dónde | Precio |
|---|---|
| Nuestra página | **$1.633** con "-60%" |
| Ficha de Jumbo | **$4.082** ("precio regular x un") |

### Diagnóstico

El JSONL de Jumbo trae **dos campos de precio**:

```
price       = 4082.0      ← correcto, coincide con la API y con la ficha
price_final = 1632.8      ← 4082 × 0,40
discount    = "-60%"
```

**La página está mostrando `price_final`, no `price`.**

De dónde sale el `price_final`: lo escribe `JUMBO/Jumbo_promotions.py`. Ese
script consulta `POST /_v/search-promotions`, lee `effectiveDiscount` como
fracción y calcula `precio_final = price × (1 - fraccion)`.

### La causa real

El JSONL es de una corrida anterior. **Hoy el endpoint no devuelve ninguna
promo para ese SKU** (consultado: los 3 canales vacíos, sin importar si se usa
el `sku` del JSONL, el de la ficha o el `productId`).

O sea: el `price_final` quedó **congelado de cuando la promo existía**, y la
promo venció.

### La escala del problema

De los 11.735 productos de Jumbo del JSONL:

- **4.664 (39,7%)** tienen `price_final` y `discount`
- Se consultó el endpoint por una **muestra aleatoria de 300**:
  **276 ya no tienen promo (92%)**, solo 24 la siguen teniendo

Distribución de descuentos en el JSONL: -25% (1.264), -35% (896), -40% (686),
-30% (319), -10% (304), -50% (290), -20% (284), y de ahí para abajo.

**Estimación del daño: ~4.300 productos de Jumbo mostraban un precio con un
descuento que ya venció.**

### La corrección

`JUMBO/Jumbo_promotions.py` ahora **descarta `price_final` y `discount` siempre**
antes de recalcular. El JSONL se lee tal como quedó la corrida anterior, y las
promos rotan: heredar el descuento viejo lo congelaba para siempre.

```python
for r in filas:
    r.pop("price_final", None)   # se parte de cero: lo viejo no se hereda
    r.pop("discount", None)
```

### Resultado de la corrección (4/12)

```
[*] 11.735 SKUs -> 24 lotes en 7.6s -> 714 con promo
[OK] 701 productos con descuento
```

| | Antes | Después |
|---|---|---|
| `price_final` en el JSONL | 4.664 | **701** |
| Promos vencidas borradas | — | **4.273** |
| Descuentos en la base | 4.664 | **663** |
| `price` cambiados | — | **0** (no se toca nunca) |

**El Pack KREA:**

```
ANTES:  price=4082  price_final=1632.8  discount=-60%
AHORA:  price=4082  price_final=None    discount=None
```

La página ya muestra **Jumbo $4.082** contra VEA $6.990.

**Estado: CORREGIDO y verificado.**

---
