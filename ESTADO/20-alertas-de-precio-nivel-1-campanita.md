## 20. Alertas de precio — Nivel 1 (campanita)

**Decisión de producto:** no se lleva inventario. Se monitorean productos
elegidos a mano y se asume que si los monitoreás es porque te interesan. Eso
saca del medio el problema sin solución del registro de consumo diario.

### Tablas (creadas por `utils\crear_tablas_alertas.py`, idempotente)

| Tabla | Para qué |
|---|---|
| `notificaciones` | Qué producto quiere avisar cada usuario, con `umbral_pct` (5), `dias_freno` (7) y `ultimo_aviso` |
| `alertas_pendientes` | Lo que **hoy** cumple la regla. Es caché: se borra y se rehace por usuario cuando cambia la base |
| `alertas_enviadas` | Lo que **ya se avisó**. Es lo que hace que el freno funcione (Nivel 2) |

### Cuándo avisa

Dos motivos independientes, uno por producto:

1. **`baja`** — el mejor precio disponible (menor entre supers con stock) cayó
   al menos `umbral_pct`% contra el precio **anterior del MISMO súper**. No se
   compara contra otro súper: eso es diferencia entre cadenas, no una oferta.
2. **`promo`** — el súper tiene una etiqueta de descuento activa.

Si cumple las dos, se informa `baja` (es la que importa).

Si no hay foto del día anterior en `price_history`, el campo
`comparacion_vieja` va en `true` y el `pct` en `null`. **No se inventa un 0.**

### Endpoints

| Ruta | Qué hace |
|---|---|
| `GET /api/alertas/pendientes` | Devuelve lo que avisaría hoy. `?forzar=1` ignora el freno |
| `GET /api/alertas` | Qué EANs tengo en la campanita |
| `POST /api/alertas` | `{ean, activo}` — prende o apaga |
| `DELETE /api/alertas/:ean` | Saca el producto |

### Bug encontrado y corregido en el camino

`tipoDescuento()` clasificaba **`1 Pago 20%`** de COTO como descuento
**directo**. Es un descuento por medio de pago, no un precio de góndola: entra
en las promos condicionales. Lo mismo con `70% 2da`, que caía en `null` porque
el patrón de `N%Dto` exigía que el `%` fuera el final.

Regex final: `/x\d+$|\d+\s*2da$|pagos?\s|\bpago\b|\d+\s*%\s*2da\b/i`

Verificado contra **las 100 etiquetas distintas** que hay hoy en
`store_prices` (`tests\revision\clasificar_etiquetas.py`):

```
directo     : 83   (-10% … -85%, 10%Dto … 70%Dto, 40%)
condicional : 17   (1 Pago 15% … 1 Pago 50%, 2x1, 3x2, 4x2, 4x3, 6x4, 6x5, 8x7, 50/70/80% 2da)
SIN CLASIFICAR: 0
```

### Verificado (Playwright no aplica: todavía no hay UI)

`tests\revision\probar_alertas_nivel1.py` crea un usuario de prueba, mete 400
productos en la campanita y compara el resultado del server contra un cálculo
**independiente hecho en Python** leyendo la base directo:

```
productos en la campanita: 400
el server tardó 202 ms
avisaría: 310  |  cálculo independiente: 310
solo en mi cálculo: 0
solo en el server : 0
valores distintos : 0
RESULTADO: OK - coinciden
```

Caso realista (`tests\revision\_resumen_alertas.py`, 40 productos con bajas de
más del 15%): 40 de 40 detectadas, con el porcentaje y la etiqueta:

```
Jabón En Barra Jazmín Cremoso 120 Grs Lux   coto   $996  (antes $1.660)  40,0%  40%Dto
Queso Untable Blanco x 290 Grs San Ignacio  coto  $2.965  (antes $4.565)  35,1%  35%Dto
Snack para Perros Dentastix Grande 38 Grs   coto  $1.147  (antes $1.639)  30,0%  30%Dto
```

Los usuarios de prueba se borran al final; no quedan restos en la base.

### Lo que todavía NO existe

La UI (campanita en la tabla), el cron y Telegram son los Niveles 2 y 3. Hoy
la alerta existe y se puede consultar por API, pero **nadie la mira**.

---
