## 8. Informe diario y control de integridad (`utils/informe.py`)

### Qué hace

Corre como **última etapa de la cadena**, después de `load.py`. Guarda un sello
del estado de la base (`db/sello_antes.json`) y en la corrida siguiente compara
contra él para producir un changelog del día.

### Lo que muestra en consola

```
======================================================================
  CHANGELOG 04/12/2026 — MARKETMAX
======================================================================
  comparado contra la corrida del 2026-12-03

                                        CANTIDAD
  --------------------------------------------------
  Descuentos vencidos (se quitaron)            2
  Descuentos nuevos (se agregaron)             3
  Productos que se quedaron sin stock          2
  Productos que volvieron a tener stock        4
  Precios que subieron                         1
  Precios que bajaron                          2
  Precios sospechosos (>2,5x)                  1

                                       CON STOCK
  --------------------------------------------------
  VEA                                      6.699
  COTO                                    17.300
  Jumbo                                   10.985
  Carrefour                               17.769
  Átomo                                    3.379

  [!] VEA: precios que cambiaron mas de 2.5x
      7791675909578: $12.215 -> $2.443 (5.0x)

======================================================================
  INTEGRIDAD: OK — los precios se actualizaron exitosamente
======================================================================
```

### El control de integridad (tres capas)

1. **Lo que devuelve cada etapa de la cadena.** Si `VEA.py` o `load.py`
   devuelven código ≠ 0, esa etapa queda en fallo y la cadena no se da por
   buena.
2. **Mínimo absoluto por super.** Si un super tiene menos productos con stock
   que un piso medido, es problema:

   | Super | Mínimo |
   |---|---|
   | VEA | 4.000 |
   | COTO | 10.000 |
   | Jumbo | 6.500 |
   | Carrefour | 10.000 |
   | Átomo | 2.000 |

3. **Caída relativa contra ayer.** Si un super cae más de la mitad de un día
   para el otro, es problema. Y si un super trae menos del 80% de los productos
   que ayer, sale un **aviso** (no un fallo: puede ser real).

### Los estados posibles

| Salida | Significado |
|---|---|
| `INTEGRIDAD: OK` | Todo se ejecutó y los números son coherentes (código 0) |
| `INTEGRIDAD: OK CON AVISOS` | Anduvo, pero un super trajo menos que ayer (código 0) |
| `INTEGRIDAD: HAY PROBLEMAS` | Los precios **no** se pueden dar por buenos (código 1) |

### Pruebas

`tests/revision/147_probar_logica.py` verifica las tres capas con datos
sintéticos: mínimos, caída relativa, aviso de fuente, primera corrida y
coherencia de los mínimos con los datos reales. **13/13 pasan.**

---
