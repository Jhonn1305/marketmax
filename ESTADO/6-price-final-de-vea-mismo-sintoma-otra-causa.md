## 6. `price_final` de VEA: mismo síntoma, otra causa

### Síntoma

**Gorro de Beba con Pompón y Orejas (URB)**:

| Dónde | Precio |
|---|---|
| Nuestra página | **$2.998** con "-75%" |
| Ficha de VEA | **$11.990** ("precio regular x un") |

El usuario aportó la fecha exacta: **estaba bien el 12/11 y se rompió el 18/11.**
El historial lo confirma:

```
2026-11-12  price=11990.0   ← bien
2026-11-18  price=2997.5    ← se rompió
... hasta el 4/12 en 2997.5
```

### La causa

La promo **"OFERTA Indumentaria | Ofertas Internas"** (46 productos de
indumentaria con descuentos de -33% a -75%) **venció**, pero su `price_final`
quedó escrito en el JSONL y el script de promos no se volvió a correr.

A diferencia de Jumbo, `VEA_promotions.py` **sí** borra `price_final` en cada
corrida (línea 130) — la lógica estaba bien. El JSONL simplemente se había
quedado viejo desde el 18/11.

### El alcance

| | |
|---|---|
| Productos de VEA | 23.562 |
| Con descuento antes | 1.743 (7,4%) |
| Muestra de 1.000 al endpoint | **873 siguen vigentes (87%)**, 127 vencidas |

**VEA no tenía el problema de Jumbo.** Sus descuentos eran mayormente reales;
solo una minoría había vencido.

### La corrección

Volver a correr `VEA_promotions.py` + `load.py`:

```
SKUs a consultar: 7037
4 lotes en 7.3s | promos=3163
Aplicados 3150 descuentos de 7037 SKUs
```

| | Antes | Después |
|---|---|---|
| Descuentos en el JSONL | 1.743 | **3.150** |
| Descuentos en la base | 1.743 | **3.099** |
| Vencidas borradas | — | **210** |
| Nuevas aplicadas | — | **1.618** |
| `price` cambiados | — | **0** |

**El gorro:**

```
ANTES:  price=11990  final=2997.5  desc=-75%
AHORA:  price=11990  final=11990   desc=None
```

La página muestra **VEA $11.990** contra Jumbo $14.999.

**Estado: CORREGIDO y verificado.**

**Observación:** se aplicaron 1.618 descuentos **que antes no estaban**. El
script no se corría desde el 18/11, así que el JSONL se había quedado viejo en
las dos direcciones: con vencidas de más y con vigentes de menos.

**Corrección del diagnóstico (4/12):** esta "observación" era incorrecta.
`utils/cadena.py` **sí** corre `vea_promos` y `jumbo_promos` todos los días y
todas las corridas terminaron OK. Lo que realmente pasó está en la sección 7.

---
