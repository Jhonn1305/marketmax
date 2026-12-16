## 7. Por qué los descuentos quedaron viejos el 18/11

### Lo que se investigó

`utils/cadena.py` corre **8 etapas** en orden, y `vea_promos` y `jumbo_promos`
están entre ellas y corren **todos los días**:

```
vea_catalogo → vea_promos → coto → jumbo_catalogo → jumbo_promos
→ carrefour → atomo → carga
```

Las corridas de los últimos días **terminaron todas OK**, sin fallos:

| Corrida | Resultado |
|---|---|
| 1/12 19:11 | 400 s, todo OK |
| 2/12 08:00 | 409 s, todo OK |
| 2/12 13:53 | 477 s, todo OK |
| 3/12 08:00 | 777 s, todo OK |

### El hallazgo

**El historial de precios tiene un hueco entre el 12/11 y el 18/11.**

| Fecha | Filas de historial |
|---|---|
| 2026-11-12 | 23.506 |
| **2026-11-13 a 2026-11-17** | **no hay nada** |
| 2026-11-18 | 26.744 |
| 2026-11-19 | 26.959 |
| 2026-11-23 a 11-28 | ~27.000 |
| 2026-11-29 | **no hay nada** |
| 2026-12-01 en adelante | 50.000+ |

El 18/11 es la primera corrida **después del hueco**. Ahí entró la promo
"OFERTA Indumentaria" que después venció. Y los logs de `cadena` arrancan el
1/12, así que **no hay registro de lo que pasó el 18/11**: los logs se
rotaron o la cadena no existía todavía en esa versión.

### Conclusión

No fue que el script no corriera. Fue que **el 18/11 entró una promo de
indumentaria que después venció, y el rastro de ese proceso se perdió**. La
lección no es "correr el script" sino **avisar cuando un descuento desaparece**,
que es justamente lo que ahora hace el informe del día.

---
