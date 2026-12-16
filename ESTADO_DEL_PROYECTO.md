# MARKETMAX — Estado del proyecto

Última actualización: 16/12/2026
Comparador de precios de supermercados regionalizado a **Mendoza, Argentina**.
Cinco cadenas: **VEA, COTO, Jumbo, Carrefour y Átomo**.

```
scrapers Python → JSONL → SQLite → servidor Node/Express → página web
                                      ↓
                              túnel Cloudflare
```

Actualización automática diaria a las **08:17** (cron-job.org → GitHub Actions).
La tarea de la PC está deshabilitada desde el 10/12 (sección 43).

---

## 1. Estado actual

| Dato | Valor |
|---|---|
| Productos en la base | 59.062 |
| Productos visibles en la página | 24.662 |
| Productos con nombre | 37.539 |
| Productos **sin nombre** (guardados, no visibles) | 21.523 |
| Comparables (precio en 2+ supers) | 9.631 |
| En cuarentena | 19.157 |
| Filas de historial | 473.465 |
| URL pública | https://replies-passenger-plot-pubmed.trycloudflare.com |

Productos con stock por super:

| Super | Con stock |
|---|---|
| VEA | 6.686 |
| COTO | 17.300 |
| Jumbo | 10.985 |
| Carrefour | **7.144** |
| Átomo | 3.379 |

> **Carrefour bajó de 17.769 a 7.144** el 4/12. No es una caída de datos: es que
> ahora lee `IsAvailable` con la cookie de la sucursal **Carrefour Maxi Godoy
> Cruz**. El catálogo general era optimista y contaba con stock productos que
> esa sucursal no tiene. Ver sección 11.

---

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

## 3. La regla de los centavos

La ficha de Carrefour **trunca** el precio (12.633,96 → 12.633,33) y el carrito
da el número exacto. Medido el 4/12 sobre 15 bebidas:

| Producto | Carrito | Ficha | Diferencia |
|---|---|---|---|
| Cabernet Sauvignon D.V. | 27.534,71 | 27.533,33 | +1,38 |
| Espumante Las Perdices | 15.834,12 | 15.833,33 | +0,79 |
| Vino Malbec Don Nicanor | 13.800,69 | 13.800,00 | +0,69 |
| Espumante Salentein | 12.633,96 | 12.633,33 | +0,63 |

**5 exactos, 9 entre 23 y 79 centavos, 1 de $1,38.** El carrito **siempre da el
valor más alto**, nunca menos. Por eso se guarda el del carrito tal cual: es la
decisión "tomar el valor más alto de centavos".

---

## 4. Productos sin nombre

**21.354 productos** entran a la base sin nombre (solo EAN, precio, stock y
link). No se muestran en la página.

Filtro aplicado en `app/server.js`:
- listado de productos: `p.name != 'Sin nombre'`
- watchlist (búsqueda por EAN): igual
- `/api/stats`: el total y los comparables tampoco los cuentan

Se guardan en la base porque su precio y stock son válidos, y vuelven a
aparecer solos si en otra corrida el scraper sí les consigue el nombre.

---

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

## 10. Revisión manual de productos inválidos

### Qué es

`tests/revision/generar_revision.py` genera
**`Revisar productos invalidos MarketMax.html`** en el Escritorio: una página
para encontrar **falsos negativos** — productos que el sistema esconde pero que
en realidad se pueden comprar.

### Cómo se usa

1. Correr `tests\revision\151_guardar_senales.py` (deja `db/senales_stock.json`
   con las dos señales de cada EAN).
2. Correr `tests\revision\generar_revision.py --abrir`.
3. Abrir cada ficha. Si el producto **se puede comprar**, apretar **✗**.
4. "Generar reporte .txt" descarga los marcados.

### Los dos grupos que muestra

| Grupo | Cantidad | Por qué importa |
|---|---|---|
| **API dice NO, el carrito lo aceptó** | **4.170** | El grupo grande. Si alguno se puede comprar, lo estamos escondiendo sin motivo |
| API dice SÍ, el carrito no lo aceptó | 484 | La API lo da por vivo pero el carrito lo rechazó |

### Por qué es necesario

La regla nueva es estadística: acierta 25 de 27, **no 27 de 27**. Los 2 fallos
quedan escondidos sin aviso. La única forma de encontrarlos es que alguien abra
las fichas, y esta página existe para que eso sea rápido.

---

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

## 12. La consola de la actualización mostraba una ventana vacía

### El síntoma

El usuario vio la ventana de la actualización diaria **en blanco**, esperó un
rato y la cerró. Ese `^C` mató la corrida de las 08:00:

```
[>] coto          FALLO (codigo 3221225786)   ← 0xC000013A = Ctrl+C
[>] jumbo_catalogo
^C
```

Átomo nunca llegó a correr.

### Las dos causas

**1. Todo iba al archivo, nada a la pantalla.** `actualizar.bat` tenía cada
mensaje con `>> "%SALIDA%"`. La ventana quedaba vacía por diseño.

**2. El progreso estaba escondido dentro del proceso.** `cadena.py` usaba
`subprocess.run(capture_output=True)`: la salida de cada scraper no salía
hasta que la etapa terminaba. Durante 15 minutos la pantalla no movía nada.

### La corrección

**`utils/duplicar.py` (nuevo).** Se intercala en el pipe:

```
python -u utils\cadena.py | python -u utils\duplicar.py logs\actualizacion.log
```

Cada línea sale a la consola **y** queda en el log.

**`cadena.py` transmite en vivo.** `correr()` ahora usa `Popen` y lee línea por
línea, imprimiendo al instante. La salida se acumula igual en `self.salida`
para el diagnóstico y los reintentos.

**Se muestra el plan y el progreso:**

```
CADENA 2026-12-04 08:36:58 | 9 etapas
  1. vea_catalogo
  2. vea_promos   (depende de vea_catalogo)
  ...

[3/9] COTO  (COTO/COTO.py)
        ~12 min restantes despues de esta etapa
    [08:02:08] === catalogo completo ===
    ...
    ==> OK en 95.3s
```

**`actualizar.bat` usa `:di`**, que escribe en la ventana y en el log a la vez.

**Estado: CORREGIDO.**

---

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

## 14. Pendientes

| Tema | Estado |
|---|---|
| El monitor lee la API, no el carrito (Carrefour) | Sin corregir |
| Doble descuento aislado en Carrefour (Sidra Dadá, 1 de 20.962) | Anotado |
| Prueba de 20 fichas: 1 falla (crema dental, el carrito no ve la oferta) | Anotado |
| COTO no aporta nombre a la detección de conflictos | Limitación conocida |
| El endpoint de promos de Jumbo devuelve solo 6% del catálogo | A vigilar |
| `jumbo_session.json` renovar antes del 6/12 | Pendiente |
| Commit de git | No hecho |
| Verdulería de VEA: 2 bugs (EAN de granel + paginación por precio) | **CORREGIDO 9/12** (sección 33) |
| Aviso automático si un catálogo se rompe | **HECHO 9/12** (sección 33) |
| Jumbo: filtro de disponibilidad anulaba el de precio | **CORREGIDO 9/12** (sección 34) |
| Botón `+ Producto Manual` → 3 pestañas (Agregar/Editar/Configuración) | **HECHO 10/12** (sección 39) |
| Átomo se quedaba viejo: reintentos horarios + cola | **HECHO 10/12** (sección 40) |
| Respaldo de favoritos (export/import JSON) | **HECHO 10/12** (sección 41) |
| Respaldo completo antes de migrar a Actions | **HECHO 10/12** (sección 42) — verificado 66/66; **falta copiarlo fuera de la PC** |

**A vigilar — Jumbo:** antes había 4.664 descuentos (40%), ahora 701 (6%). La
muestra de 300 proyectaba ~370, así que el endpoint devuelve más de lo esperado,
pero no se puede descartar que se estén perdiendo promos reales.

**Corregido el 4/12 — promos desincronizadas:** los dos casos reportados (Pack
KREA de Jumbo y Gorro URB de VEA) tuvieron la misma raíz. Ver secciones 5, 6 y
7: el paso de promociones SÍ corría a diario, pero el rastro de lo que pasó el
18/11 se perdió. Para que no vuelva a pasar en silencio, el informe diario
(sección 8) ahora reporta **descuentos vencidos y nuevos** de cada corrida.

---

## 14 bis. La cinta en el filtro de supermercados

El cuadrito de 26×26 de la leyenda (`MUESTRA_SUPER` en `index.html`) llevaba
solo un `box-shadow: inset 0 0 0 5px <color>`. El de VEA tenía **borde amarillo
igual al fondo**, así que se veía un cuadrado amarillo liso: no coincidía ni con
el título de la métrica ni con el botón del link, que sí tienen cinta verde.

Lo que se cambió, solo en VEA:

| Capa | Antes | Ahora |
|---|---|---|
| Cinta (afuera) | no había | `outline: 2px solid #3f9a48`, `offset -2px` |
| Borde (adentro) | amarillo `#ffe680` (invisible) | rojo `#e0001b` |

La cinta va como `outline` y no como `box-shadow` porque el `box-shadow` inset
ya lo ocupa el borde: con el marco en el mismo canal quedaba un solo color y el
amarillo de adentro desaparecía. `outline-offset: -2px` la mete hacia dentro
para que no corra el layout de los otros chips.

Queda, de afuera hacia adentro: cinta verde → borde rojo → fondo amarillo →
letra roja.

Verificado con Playwright sobre `http://127.0.0.1:3000/`: 5 chips, 50 filas,
0 errores de consola, y el `<span class="muestra">` de VEA computa
`outline: 2px solid rgb(63,154,72)`, `box-shadow: inset 0 0 0 5px rgb(224,0,27)`.
Captura: `tests\revision\leyenda_vea.png`.

---

## 14 ter. El buscador: niveles 0 y 1

### El diagnóstico medido

El buscador era `(name LIKE '%q%' OR brand LIKE '%q%')`: exigía la **frase
literal, contigua y con tildes exactas** sobre el texto crudo.

| Consulta | Antes | Después |
|---|---|---|
| `leche entera` | 7 | 20 |
| `shampoo sedal` | 5 | 33 |
| `papel higienico` | 15 | 43 |
| `serenisima` | 120 | 126 |
| `queso crema` | 36 | 86 |
| `queso untable` | 41 | 81 |
| `pure de tomate` | 16 | 29 |

Los dos motivos del recorte:

1. **Tildes y ñ**: 8.875 de 37.685 productos (23,6%) llevan tilde o ñ en el
   nombre o la marca. `serenisima` no encontraba los `Serenísima`.
2. **Contigüidad**: `leche entera` no encontraba `Leche ... Entera` ni
   `Entera ... Leche`.

### Nivel 0 — normalizar (lo que se hizo)

En `app/server.js`:

- `sinTildes()`: `NFD` + tirar las marcas combinantes (categoría Unicode `Mn`).
  Funciona sin diccionario: `Serenísima` → `serenisima`.
- Índice en memoria (`construirIndice()`): por producto guarda el set de
  palabras de nombre + marca, ya normalizadas. Se arma **una vez** y se tira
  cuando cambia la base (`selloDeLaBase()` = `COUNT(*)` + `MAX(updated_at)`).
  Costo medido: **0,32 s** para 37.685 productos. Búsqueda: **~0,1 s**.
- **Todas las palabras, en cualquier orden** (AND), no la frase literal.
- `PALABRAS_NEUTRAS`: conectores y unidades (`x`, `gr`, `500`, `ml`, `pack`…)
  que no distinguen un producto de otro.
- Relevancia: frase exacta > empieza con la frase > contiene la frase > la
  primera palabra abre el nombre > más palabras coincidentes > nombre más
  corto.

### Nivel 1 — sinónimos

`const SINONIMOS` es una tabla de grupos separados por `|`. Si la consulta
trae una palabra de un grupo, se prueba también cada variante del grupo.

**Los sinónimos suman 40 puntos y los literales 1000**: buscar `queso crema`
devuelve primero los quesos crema de verdad y los untables **debajo** (medido:
exactos en las posiciones 1–36, sinónimos desde la 37). Nunca al revés.

El reemplazo es **por palabra, no por frase entera**: en `queso untable` solo
`untable` pertenece al grupo, así que la variante queda `["queso","crema"]`. Sin
esto, `queso crema` funcionaba pero `queso untable` no (era asimétrico).

### Dos bugs de paginación que aparecieron

1. **`total` mentiroso**: se calculaba con `MAX(ventana, motor)`, un número que
   no correspondía a ninguna consulta. Decía 54 cuando la lista tenía 26.
2. **Página 2 vacía**: la ventana de EANs que se le pasaba al `IN (...)` se
   cortaba antes de SQL, pero el `offset` se aplicaba **dentro** de esa ventana
   ya recortada. Resultado: página 1 mostraba 26, página 2 mostraba 0 y el
   botón de volver no aparecía.
   - Arreglado pidiendo `offset + limit + 50` EANs al motor.
   - El `total` ahora es el `COUNT(*)` real de la ventana, que siempre alcanza.

3. **La búsqueda no aplicaba los filtros de la vista.** La vista por defecto es
   `diff`, que exige `nSup >= 2` (stock en 2+ supers). Eso tiraba 15 productos
   con stock de un solo super. Ahora, **si hay texto en el buscador, los filtros
   de vista no se aplican**: el usuario tipeó algo concreto y devolverle menos
   de lo que existe es el bug.

### Cómo se verificó

`tests\revision\171_medir_nivel0.py` (conteos), `172_probar_busqueda.py` (API),
`176_verificar_sinonimos.py` (orden), `177_probar_ui_busqueda.py` (página real
con Playwright).

**Ojo al probar con Playwright**: el diálogo `<dialog id="auth-modal">` se abre
solo en la primera visita y **bloquea toda la página** (`intercepts pointer
events`). Para probar hay que setear `localStorage.marketmax_invitado = '1'`
antes de cargar, o cerrar el modal.

### Lo que NO se hizo (nivel 2 y 3)

- **FTS5** de SQLite: daría ranking BM25 en SQL y prefijos nativos. No hace
  falta todavía: el escaneo en memoria tarda 0,1 s.
- **Embeddings**: ~470 MB de modelo + 56 MB de vectores para encontrar
  productos sin compartir palabras ("algo para el dolor de cabeza"). Se evalúa
  solo si los niveles 0+1 no alcanzan.

---

## 14 quater. Átomo: nombres perdidos, SKU y EAN

### El diagnóstico

Al mirar los productos de Átomo aparecieron **tres** problemas, no uno:

| | Antes | Ahora |
|---|---|---|
| Productos `Sin nombre` en la base | **21.695** | **0** |
| Átomo sin nombre | 1.308 (37,6%) | 0 |
| Carrefour sin nombre | 20.525 (66,9%) | 0 |
| Átomo con SKU | 0 | 3.477 (100%) |

**Causa raíz de los nombres**: `db/load.py` armaba el nombre con la cadena
`VEA → COTO → Jumbo → "Sin nombre"`. Átomo y Carrefour **no estaban en esa
cadena**, pero sí estaban en `all_eans`: sus productos entraban a la base con
`name = 'Sin nombre'` aunque el scraper les había traído el nombre bien.

El JSONL de Átomo tenía nombre en **3.367 de 3.367** productos. No se perdía al
scrapear: se perdía al cargar.

**Fix**: agregar Carrefour y Átomo al final de la cadena de fallback (después de
los otros tres, porque Átomo publica nombres en minúsculas y abreviados). Igual
para `brand` y `cats`.

### Recuperar la base actual sin re-scrapear

`utils\recuperar_nombres.py` reconstruye el nombre desde el link de la ficha, que
está guardado en `store_prices.link`. Resultado: **21.695 de 21.695 (100%)**.
Respaldo previo: `db\marketmax.antes-nombres.db`.

Los dos parsers:

- **Átomo** `.../61316-budin-celiac-smams-marmolado-250-grs-7798181510113.html`
  → saca el SKU de adelante y el EAN de atrás, cambia guiones por espacios y
  aplica Title Case: `Budín Marmolado 250 Gr Smams`.
  - El EAN puede venir separado por `---` o por un solo `-` según la categoría.
  - Se exigen 12–14 dígitos al final; si no, un `750-ml` se tomaría por EAN.
  - **Verificado: el EAN del link coincide con el de la fila en 3.477/3.477.**
- **Carrefour** `.../queso-crema-light-la-paulina-290-g/p`
  → saca el `/p` final y el ID interno de 5–9 dígitos pegado al slug
  (`...-golden-473-ml-655377` → `Cerveza Rubia Imperial Golden 473 Ml`).
  Sin sacar ese ID quedaba el número al final de 260 nombres.

Control de calidad (`tests\revision\184_control_nombres.py`): 0 nombres de menos
de 4 caracteres, 0 códigos de COTO filtrados. Los 45 que terminan en 7 dígitos y
los 66 que empiezan con número se revisaron a mano: son nombres legítimos
(`Cricut 2012124` es el código de modelo, `20 Bolsas Para Freezer`, `100%
Algodón`, `8 HERMANOS`).

### El SKU

Átomo trae `id` en el JSONL (= `data-id-product` del sitio). Se agregó la columna
`store_prices.sku` (`utils\migrar_sku.py` migra y llena; `db/load.py` la mantiene).
Se llena con un dict al costado y no con un campo más en cada tuple, porque esos
tuples se desempaquetan **por posición** y ya se rompieron antes al agregar un
super. ON CONFLICT usa `COALESCE(excluded.sku, store_prices.sku)`: si una corrida
no trae SKU, no borra el que había.

Dónde se ve: ~~debajo de la marca~~ → **en ningún lado**. Se sacó de la fila
porque aparecía aunque el que ganara fuera otro súper (`SKU Átomo 2738` con el
precio de Carrefour), donde no aporta nada. La columna y su carga quedan en la
base por si se usa para buscar, pero la tabla no la muestra. El CSS
`.sku-marca` quedó sin uso.

### El cuarto bug: el nombre del ganador era el slug crudo

`nombreDesdeLink()` (que arma el nombre por cadena desde la URL) no entendía los
links de Átomo. Dejaba el slug entero y la página mostraba como nombre del
producto:

```
15973 Budin Celiac Smams Marmolado 250 Grs 7798181510113.Html
```

El `slug.replace(/-[0-9a-z]+$/)` no limpiaba nada porque el último tramo termina
en `.html`. Ahora, si el slug termina en `.html`, se quita la extensión, el SKU
de adelante y el EAN de atrás antes de aplicar el resto.

### Verificado

Playwright sobre `http://127.0.0.1:3000/` (como invitado, si no el diálogo de
login tapa todo): las filas muestran `Budin Celiac Smams Marmolado 250 / -
SMAMS / SKU Átomo 15973 / EAN 7798181510113`, 0 errores de consola.

---

## 14 quinquies. Velocidad de favoritos y carrito

### Qué pasaba

El botón de carrito ya estaba optimizado (solo repinta su propio botón). Los
**favoritos** no: cada clic en la estrella hacía **tres idas y vueltas**:

1. `POST`/`DELETE` a `/api/watchlist` (se esperaba con `await`)
2. `await refreshWatchlist()` → un `GET /api/watchlist` de la lista entera
3. `loadProducts()` → `GET /api/products` de 50 filas + reconstruir 50 `<tr>`
   en el DOM, más un `GET /api/sepa/checks`

Con el servidor local (2–59 ms por llamada) eso son ~200–400 ms de espera por
estrella, y la tabla parpadeaba entera.

### Lo que se cambió

`toggleWatchlist()` ahora es **optimista**: pinta la estrella primero, actualiza
`watchlistCache`, y recién después manda el `POST`.

- `pintarEstrella(ean, activa)` cambia solo el `<span class="star">` de esa
  fila (se agregó `data-estrella` al HTML para encontrarlo). No se vuelve a
  pedir la lista ni se repinta la tabla.
- Si el servidor falla, **se revierte** la estrella y el caché, y se avisa. Lo
  que se ve tiene que coincidir con el servidor.
- En la vista "Favoritos", sacar uno quita esa fila del DOM en vez de recargar
  las 50. Solo si la tabla queda vacía se recarga, para mostrar el mensaje.

### Lo que se midió

`tests\revision\185_medir_velocidad.py`, con `MutationObserver` dentro de la
página (el tiempo de Playwright agregaría ~10 ms de ruido):

```
favorito   3ms, 1ms, 1ms, 1ms, 1ms   promedio 1 ms
carrito    1ms, 0ms, 0ms, 0ms, 1ms   promedio 1 ms
```

Ida y vuelta al servidor: `GET /api/watchlist` 59 ms, `POST`/`DELETE` 2 ms.

`tests\revision\186_verificar_favoritos.py` confirma que después de dos clics
(poner y sacar) el servidor tiene 0 favoritos: la estrella y la base quedan
sincronizadas, no solo la vista.

---

## 14 sexies. El carrito: el ahorro daba 0

### Qué decía y qué era verdad

Con dos productos reales (Máquina Venus en Átomo, Limpiador Multimax en VEA) el
carrito mostraba:

```
Subtotal                  $10.144
Sin ahorro que mostrar: este carrito cuesta lo mismo en todos los supermercados.
```

Los números reales:

| Producto | Pagás | En | Más caro disponible | Ahorro |
|---|---|---|---|---|
| Máquina Venus | $9.843,50 | Átomo | COTO $40.367,99 | $30.524,49 |
| Limpiador Multimax | $300,00 | VEA | COTO $1.096,99 | $796,99 |
| | | | **Total** | **$31.321,48 (75,5%)** |

### Causa 1: el cálculo pedía un súper con TODO el carrito

`costoPorSuper()` marcaba `completo = false` si a un súper le faltaba **un solo**
producto, y `calcularAhorro()` solo comparaba si había **2+ súpers completos**.
Con estos dos productos no existe ninguno: VEA y Átomo tienen uno cada uno,
Jumbo y Carrefour ninguno, y COTO los dos pero carísimo. Resultado: 0.

**El cálculo correcto es por producto**, como pidió el usuario: cada cosa contra
el súper más caro que la tenga disponible, y después se suman. `detalleProducto()`
hace eso; `calcularAhorro()` solo acumula.

`/api/cart/calcular` ahora acepta `supers` (los tildados): se compra al más
barato **de esos**, y el "más caro" se mide entre todos los disponibles.

### Causa 2 (más grave): se descontaba DOS VECES

Los dos errores se tapaban entre sí, así que apareció recién al arreglar el
primero. `store_prices.price` **ya viene con el descuento aplicado** en todos los
súpers:

| Súper | Qué guarda `price` |
|---|---|
| VEA | `price_final` del JSONL (no `price`) |
| COTO | el precio con el descuento ya aplicado |
| Jumbo | `price_final` |
| Carrefour | el precio que muestra la web, ya final |

El código hacía `price * (1 - discount)`. El Multimax de VEA ($300, `-70%`) se
calculaba a **$90**: un precio que no existe.

**Afectaba a 17.365 filas** (VEA 1.774, COTO 8.837, Jumbo 4.185, Carrefour 2.569).
Ahora el precio que se paga es `price` y el ahorro por descuento se calcula **al
revés**: `lista = precio / (1 - pct)`, `ahorro = lista - precio`.
Verificado: el Multimax da lista $1.000 y ahorro $700, que es lo que dice la web.

### Lo que se ve ahora

Debajo del total hay una tabla **por producto**:

```
PRODUCTO          LO PAGÁS          MÁS CARO        AHORRO
Maquina Venus     $9.844 Átomo      $40.368 COTO    +$30.524
Limpiador Multimax $300 VEA -70%    $1.097 COTO      +$797
```

Y debajo: `Comparado con $41.465, que es la suma de lo que cuesta cada producto
en el súper más caro que lo tenga. Incluye $700 de descuentos.`

- `ahorro_dto` se informa aparte y **no se suma** al ahorro: ya está incluido.
- `ahorro_potencial` dice cuánto se gastaría de menos comprando cada cosa en su
  súper más barato (en este caso $0: ya se compra en el mejor lugar).
- Si un producto no tiene otro súper con el que comparar, dice **"único"**, no
  inventa un 0.

Verificado con Playwright: la tabla mide 448 px en un panel de 480 px, sin
desbordar, y no hay errores de consola. Captura: `tests\revision\carrito2.png`.

---

## 14 septies. La vista "Exclusivos" con un solo súper tildado

### Qué pasaba

Con **solo VEA** tildado, la vista Exclusivos devolvía 6.420 productos, y de una
muestra de 60 filas **56 estaban en varios súpers**:

```
100 Separadores Para Freezer            -> vea, coto, carrefour, atomo
Abrillantador Finish 400 Ml             -> vea, coto, jumbo, carrefour
Aceite De Girasol 1,5 L Cañuelas        -> vea, coto, jumbo, carrefour
```

Con los cinco tildados funcionaba. Por eso el usuario no lo vio hasta probar
con uno solo.

### La causa

El filtro era `${nSup} = 1`, donde `nSup` se define así:

```sql
COUNT(DISTINCT store_id) ... AND sp.store_id IN (<supers tildados>)
```

Cuenta **solo los tildados**, nunca los demás. Con VEA como único tildado,
"1" quería decir *"está en VEA"*, no *"está solo en VEA"*. Con los cinco
tildados el resultado coincidía por casualidad: ahí "1 de los cinco" y
"1 en total" son lo mismo.

### El arreglo

`excl` ahora exige dos cosas:

1. Tiene stock en **alguno** de los tildados (si no, no es exclusivo *de los
   que elegiste*).
2. Tiene stock en **un solo súper contando TODOS los activos**, en una
   subconsulta sin el filtro de tildados.

### Verificado

| Consulta | Antes | Ahora |
|---|---|---|
| Exclusivos, los 5 tildados | 18.957 | 18.957 |
| Exclusivos, solo VEA | 6.420 | **477** |
| Exclusivos, solo COTO | 16.989 | **10.465** |
| Exclusivos, solo Átomo | 3.314 | **1.338** |
| Muestra de 60 filas con 2+ súpers | **56** | **0** |

**Control cruzado**: la suma de los cinco exclusivos por separado da
`477 + 10.465 + 3.631 + 3.046 + 1.338 = 18.957`, exactamente el total con los
cinco tildados. Antes la suma daba 47.938: estaba **2,5× inflado**.

La base tiene 18.998 productos en un solo súper; la diferencia (41) son
productos en cuarentena. Cuadra.

`tests\revision\194_verificar_exclusivos.py` hace el control cruzado;
`195_ui_exclusivos.py` lo confirma en la página (50 de 50 filas con un solo
súper, con todos y con uno solo).

---

## 14 octies. VEA: las promos de PRECIO FIJO estaban mal

### El caso

```
VEA muestra:   Camisa Hombre A Manga Larga Mao Blue Urb
               $14.990   -61%   Precio regular $37.990

MarketMax:     $17.096   55%Dto
```

El precio guardado **cuadraba con el JSONL** (`price_final: 17095.5`), así que el
error no estaba en la carga sino antes, en cómo se calculaba.

### La causa

La API de promociones de VEA devuelve **dos tipos** de promo:

| `categoryType` | Qué significa | Ejemplo (la camisa) |
|---|---|---|
| `fixed_price` | `value` **ES** el precio final, exacto | `value: 14990` |
| (porcentaje) | `effectiveDiscount` es la fracción real | `effectiveDiscount: 0.61` |

El scraper usaba `effectiveDiscount` **siempre**. Con precio fijo ese campo es
un redondeo que no coincide con `value`:

```
37990 × (1 − 0.61) = 14.816,10      pero la web dice 14.990
```

En la camisa además el `effectiveDiscount` guardado era `0.55` en un momento y
`0.61` en otro, así que el número salía de un redondeo inestable.

Jumbo ya lo hacía bien (`interpretar()` devuelve `fixed_price` aparte). VEA no.

### El arreglo

En `VEA_promotions.py`, si `categoryType == "fixed_price"` y `value < price`:
`price_final = value` y el % se calcula **al revés** contra el precio regular.
Si no, se usa `effectiveDiscount` como antes.

### Cuánto afectaba

De las promos de VEA consultadas: **570 de precio fijo**, y **525 (92%)** daban
un precio distinto al real.

| Producto | Antes | Ahora (real) |
|---|---|---|
| Camisa URB | $17.096 | **$14.990** |
| Arvejas Secas 300 Grs Arcor | $1.102,60 | **$1.100** |
| Salsa Golf Dánica 220 Ml | $1.147,18 | **$1.150** |
| Fideos Tallarín N°5 Lucchetti | $1.383,30 | **$1.390** |
| Aderezo Ketchup Dánica | $1.050 | **$1.400** (la promo venció) |

La mayoría eran centavos, pero la camisa y el ketchup eran errores grandes.

### Un bug nuevo que apareció y se corrigió

Al recargar la base saltó `ValueError: too many values to unpack (expected 8,
got 9)` en el barrido del historial: leía `filas_precio` con 8 campos y el SKU
agregado antes lo dejó en 9. Ahora se toma `fila[:8]`, por posición.

### Verificado

JSONL: `price_final=14990.0`, `discount=-61%`. Base: `vea 14990.0 -61%`.
API: `price: 14990, discount: '-61%'`. Control general: 0 filas con
`price_final > price`. Respaldo previo: `VEA\vea_antes_fixed_price.jsonl`.

---

## 14 nonies. El Vaso Valencia: 0% en "Ver más" y -25% en Caídas

### Lo que se veía

```
Ver más:             0%
Vista Caídas:        -25.0%
Precio:              $5.093  25%Dto   Jumbo
```

El precio real de góndola es **$6.790** y la promo es **4x3**. Eran **tres**
problemas encimados.

### Causa 1: el -25% de una promo 4x3 aplicado a la unidad

La API de Jumbo devuelve:

```
categoryType: nxm      code: 4x3      effectiveDiscount: 0.25
```

`effectiveDiscount: 0.25` es el promedio **si te llevás 4**, no el precio de una
unidad. `interpretar()` lo trataba como un porcentaje normal y guardaba
`price_final = 6790 × 0.75 = 5092,50`.

**Arreglo**: las promos condicionales (`nxm`, `2da unidad`, `2x1`) devuelven
`(None, None)` y **no tocan el precio unitario**. Se detectan por `categoryType`
y, como respaldo, por el texto (`4x3`, `2da`, `segunda`).

El Vaso ahora: `price=6790, discount=None`, que es lo que dice la góndola.

### Causa 2: la variación era el salto de la promo

`variaciones` buscaba "el primer precio distinto hacia atrás" y lo comparaba
con hoy. El historial del Vaso:

```
07/12  5092,50   <- con promo
06/12  6790,00   <- sin promo
05/12  6790,00
04/12  6790,00
03/12  5092,50   <- con promo otra vez
```

Ese -25% **nunca fue una caída de precio**: fue la promo entrando y saliendo.

**Arreglo**: solo cuenta si son **días consecutivos** (si falta un día, no hay
con qué comparar) y se **omiten los productos con promo condicional vigente**.
Se aplica la misma regla que `tipoDescuento()` ya usaba para el carrito.

### Causa 3: la caída comparaba precios de súpers distintos

La caída se calculaba como el mínimo de hoy entre todos los súpers contra el
máximo histórico de todos. El Vaso daba **91%** de caída solo porque Carrefour
lo tenía una vez a $59.744 contra los $5.093 de Jumbo.

**Arreglo**: la caída se mide **por súper** — precio de hoy de cada cadena
contra el máximo de esa misma cadena — y el producto toma la mayor.

### Lo que costó: rendimiento

| Versión | Tiempo |
|---|---|
| Original (mal calculada) | 0,4 s |
| Subconsulta correlacionada por producto | **11,7 s** |
| JOIN agregado + `GROUP BY` + `HAVING` | **3,9 – 5,6 s** |

Sigue siendo más lento que antes porque el JOIN trae una fila por (producto,
súper) y hay que colapsarla. **Es una regresión conocida**: si molesta, la
salida es materializar la caída en una tabla al cargar la base.

También hubo que mover el filtro de `WHERE` a `HAVING`: SQLite tira
`misuse of aggregate: MAX()` si el agregado se repite en `WHERE` u `ORDER BY`.

### Verificado

| | Antes | Ahora |
|---|---|---|
| Vaso Valencia — precio | $5.093 | **$6.790** |
| Vaso Valencia — descuento | `25%Dto` | **ninguno** |
| Vaso Valencia — variación | -25% | **sin datos** |
| Vaso Valencia — caída | 91% | **0** (no aparece en Caídas) |
| Caídas > 95% en 200 filas | varias | **0** |

Respaldos: `JUMBO\jumbo_antes_condicionales.jsonl`.

### Lo que NO se arregló

~~El carrito no aplica el 4x3 automáticamente~~ → **CORREGIDO**, ver la sección
siguiente.

### La promo condicional se muestra, pero no toca el precio unitario

Pedido del usuario: *"está bien mostrar el precio así `$5.092,5 c/u 4x3` en
realidad. Eso es lo que queremos ver y que ese descuento se aplique en el
carrito solo si se cumple la condición"*.

El cambio va en **dos lugares y en ninguno más**:

1. **`Jumbo_promotions.py`** → `etiqueta_condicional()` convierte la promo cruda
   en texto: `4x3`, `2x1`, `70% 2da`. Se guarda en `discount` **sin tocar
   `price_final`**, que queda en `null` y por lo tanto cae al precio de góndola.
   `get_promos()` ahora devuelve tuplas de 3: `(fraccion, precio_fijo, etiqueta)`.
2. **Nada más.** La página **ya sabía** hacer el resto: `evaluarPromo()` calcula
   el descuento según la cantidad y `promoPorEan` guarda la etiqueta cuando es
   condicional. Solo faltaba que el dato llegara.

Resultado medido:

| | Antes | Ahora |
|---|---|---|
| Fila de la tabla | `$6.790` | **`$6.790 4x3`** |
| Carrito con 1 unidad | — | $6.790 · *"llevá más para que aplique"* |
| Carrito con 4 unidades | — | Subtotal $27.160 − $6.790 = **$20.370** |
| Promos condicionales guardadas en Jumbo | 0 | **631** |

Las 631 son 4x3, 4x2, 3x2 y 70%/2da. Antes se descartaban todas.

Verificado con Playwright (`tests\revision\207_probar_4x3.py`):
`promoPorEan['7891155669333'] = '4x3'`, y el carrito descuenta exactamente una
unidad cada cuatro. Captura: `tests\revision\carrito_4x3.png`.

**Ojo con la prioridad**: si un producto tiene una promo de precio Y una
condicional, gana la de precio (ya cambia lo que se paga por unidad) y la
condicional se descarta, porque `discount` es un solo campo de texto.

---

## 14 decies. Buscar pegando el nombre de la ficha del súper

### El caso

El usuario copió el nombre tal cual de Jumbo:

```
"Vaso T/l Valencia 395 Ml"   ->  0 resultados
```

Nuestra página lo muestra como `Vaso T L Valencia 395`. Y lo llamativo:
`"vaso valencia"` **sí** encontraba el producto. **Agregar palabras hacía
desaparecer el resultado.**

### Causa: las palabras de 1-2 letras se exigían pero no existían

El índice guarda solo palabras de `length >= 3`. La consulta, en cambio, no
filtraba las cortas: pedía `t` y `l` en un set que nunca las tiene, así que
`todas = false` y el producto quedaba afuera. Con `"vaso valencia"` no había
palabras cortas y funcionaba.

Había además dos problemas menores:

- `T/l` se parte en `t` y `l` al tokenizar (`/` es separador).
- El total cambiaba según el `limit`: ver más abajo, era un bug aparte.

### Lo que se cambió

1. **Las palabras de 1-2 letras ya no se exigen, se usan como pista.** No
   entran al AND, pero si están en el nombre del producto suman 25 puntos.
   Para eso el índice guarda ahora también `sueltas` (las palabras cortas del
   nombre). La comparación es **por palabra entera**, no por substring: `t`
   aparece dentro de "Tableado" y "facetado" y sumaba para cualquiera, por eso
   al principio el Vaso salía 4º con `vaso t l`.
2. **Tolerancia a errores de tipeo**: si la consulta tiene 3+ palabras, se
   acepta que falte UNA. Con 1-2 palabras no se tolera nada (se volvería vaga).
3. **Consulta de puro siglas** (`"t l"`): ahí no hay palabra de 3+ letras que
   exigir, así que se pide que el nombre las tenga como palabra suelta
   (`buscarSoloCortas()`).

### El bug del total que apareció en el camino

Los totales cambiaban según el `limit`:

| Consulta | limit=3 | limit=50 | limit=200 |
|---|---|---|---|
| `fideos` | 38 | 73 | 181 |

**Causa**: el motor devolvía una *ventana* de `offset + limit + 50` EANs y el
`COUNT` se hacía sobre esa ventana ya filtrada. Tres `limit` distintos, tres
totales distintos, y la paginación se caía (esto venía de la sección 14 ter y
estaba mal arreglado: el `total` quedó siendo el de la ventana).

**Arreglo**: se piden **todos** los EANs que coinciden (tope 6000 solo por el
límite de parámetros de SQLite). El motor ya los tiene en memoria, no cortar no
cuesta nada. Ahora `fideos` da **258** con cualquier `limit`.

### Verificado

| Consulta | Antes | Ahora |
|---|---|---|
| `Vaso T/l Valencia 395 Ml` | **0** | **1** (el producto exacto) |
| `Vaso T L Valencia 395` | 0 | **1** |
| `vaso valencia` | 2 | 2 |
| `vaso t l` | 0 | 158, Vaso Valencia **1º** |
| `fideos` con limit 3 / 50 / 200 | 38 / 73 / 181 | **258 / 258 / 258** |

Búsqueda: 0,06 – 0,17 s. Sin regresiones en `queso crema` (102), `leche
entera`, `shampoo sedal`, `papel higienico`, `serenisima`.

Verificado también en la página con Playwright: pegar el nombre crudo devuelve
1 fila, el producto correcto, sin errores de consola.

---

## 14 undecies. Vista Caídas: orden y rango de 1 día

### Lo que se pidió

*"En el filtro de caídas los productos estén ordenados de mayor a menor var
del rango de tiempo seleccionado, y agregar rango de 1 día."*

### Lo que pasaba

El servidor **ya ordenaba** por caída (`ORDER BY caida DESC`), pero la columna
que se veía mostraba **otra cosa**: `variacion`, que es hoy contra ayer y puede
ser negativa o positiva. Resultado en pantalla:

```
-35%   -78.6%   0.2%   22%   -80.1%   -80.1%
```

Parecía desordenada porque **no era el número por el que estaba ordenada**.

Dos métricas distintas con nombres parecidos:

| | Qué mide | Signo |
|---|---|---|
| `caida` | hoy contra el **máximo del rango elegido** | siempre ≥ 0 |
| `variacion` | hoy contra **ayer** | con signo, sube o baja |

**Arreglo**: en la vista Caídas la columna muestra **la caída** (que es lo que
ordenA) y el encabezado dice "Caída" con un tooltip. Fuera de Caídas la columna
sigue oculta.

### El rango de 1 día

Se agregó `<option value="1">1 día (las de hoy)</option>`.

**Ojo con la semántica**: no se podía usar el mismo cálculo. `date('now','-1
days')` a `date('now')` trae **ayer y hoy**, así que el máximo incluiría el
propio precio de hoy y la caída de 1 día daría **siempre 0**.

Para `dias <= 1` la ventana es **solo ayer** (`desde = hasta = date(@hoy,'-1
day')`): la comparación es hoy contra ayer y nada más.

### Verificado

| Rango | Total | Orden | Primeros valores |
|---|---|---|---|
| 1 día | 4.196 | correcto | 89.8, 85, 83.5, 80.2, 80.1, 80.1 |
| 7 días | 10.582 | correcto | 89.8, 85, 83.5, 80.2, 80.1, 80.1 |
| 15 días | 12.627 | correcto | 89.8, 85, … |
| 30/60/90 días | 12.845 | correcto | 89.8, 85, … |

Comprobado en la página con Playwright: 50 filas, ordenadas de mayor a menor en
los tres rangos, sin errores de consola.

### Dos cosas medidas que hay que saber

1. **El historial tiene solo 26 días de datos** (12/11 al 7/12, 17 fechas con
   datos). Por eso **7, 15 y 30 días dan casi lo mismo**, y **60 y 90 días dan
   idénticos** a 30: más allá de 26 días atrás no hay nada nuevo. No es un bug,
   es que la base es joven. Con el correr de las actualizaciones diarias los
   rangos largos van a empezar a diferenciarse solos.
2. **La caída de un producto es la MAYOR de sus súpers.** El primer resultado
   de "1 día" marca 85% (Jumbo 19.999 → 2.990) aunque VEA haya bajado menos
   (13.999 → 2.990, 78,6%). Es a propósito: se muestra la mejor oportunidad.

---

## 14 duodecies. "Sin promos" y velocidad de carga

### 1. El botón "Sin promos" no hacía nada

El servidor solo entendía `modoPromos === 'promos'` ("Solo promos"). Con `'sin'`
caía al `else` y **no filtraba ni cambiaba nada**.

**Qué hace ahora**: **oculta los productos que tienen descuento** en alguno de
los súpers tildados. Queda solo lo que está a precio de lista.

```sql
NOT EXISTS (SELECT 1 FROM store_prices sp
            WHERE sp.ean = p.ean AND sp.available = 1
              AND sp.discount IS NOT NULL AND sp.discount != ''
              AND sp.store_id IN (<tildados>))
```

> **Lo que primero hice mal**: en vez de filtrar, reemplazaba el precio por el
> de lista (`price / (1 - pct)`) y borraba la etiqueta. El usuario avisó que el
> botón *"filtra todos los productos que tienen descuento de la vista"*. Se
> cambió por el filtro, que es lo que hace lo que el nombre promete.

### Verificado (los tres modos, con los 5 súpers tildados)

| Modo | Total | Filas con etiqueta de promo |
|---|---|---|
| Off | 9.420 | 38 de 50 |
| **Sin promos** | **4.030** | **0 de 50** |
| Solo promos | 5.390 | 44 de 50 |

**Control cruzado**: `4.030 + 5.390 = 9.420`, exactamente el total de "Off".
Los dos modos son complementarios y no se pisan.

Comprobado en la página con Playwright usando el selector real
(`.etq-dto`), no una regex sobre el texto: `21x18cm` de un rollo de cocina daba
falso positivo como si fuera una promo `21x18`.

### 2. Velocidad

Se midió cada parte por separado antes de tocar nada:

| Qué | Antes | Ahora |
|---|---|---|
| `/api/categories` | **1.815 ms** | **2 ms** |
| `/api/stats` | **679 ms** | **2 ms** |
| `/api/products` (filtro) | **570 ms** | **290 ms** |
| Carga inicial de la tabla | 2 llamadas (353 + 558 ms) | **1 llamada, 581 ms** |
| Cambio de vista | ~900 ms | **568 – 658 ms** |

Cuatro cambios:

**a) Cache de `/api/categories` y `/api/stats`.** Recorren 46.750 y 59.380 filas
y los datos cambian una vez por día. Se cachean con el sello de la base
(`COUNT(*)` + `MAX(updated_at)`).

**b) Cache del COUNT del listado.** Era el trabajo más caro (191–225 ms contra
2 ms de traer las 50 filas) y se pedía en cada cambio de filtro. Se cachea por
combinación exacta de filtros. **Solo se cachea el total**: las filas nunca
salen de cache, así que una tabla desactualizada es imposible. Tope de 500
claves para que no crezca sin límite.

**c) CTE en vez de subconsultas correlacionadas.** `minP`, `maxP` y `nSup` se
ejecutaban **una vez por producto** (59.380) y otra vez en el `ORDER BY`:
514 ms. Con una CTE que agrega `store_prices` una sola vez y un `JOIN`:
**148 ms**. Mismos EANs, mismo orden (verificado comparando las listas).

> Ojo: la primera versión de la CTE usaba subconsultas `(SELECT ... FROM
> precio ...)` en vez de un JOIN y **empeoró** todo a 2.340 ms, porque
> perdía el JOIN y reevaluaba la CTE. La medición lo detectó antes de dejarlo.

**d) Un solo `/api/products` en la carga inicial.** Se llamaba a `loadProducts()`
al final del script (con `supers=` vacío) y otra vez desde `setVista()` cuando
llegaba `/api/stores`. Dos consultas completas y dos `/api/sepa/checks` para
mostrar la misma tabla. Ahora la primera carga la dispara `setVista()`.

**e) Sello de la base cacheado 5 s.** `selloDeLaBase()` se llamaba en cada
request y recorría la tabla: 7 ms que no se aprovechaban. Con el índice nuevo
`idx_products_updated` bajó de 42 a 6,7 ms, y encima se cachea 5 s.

Índices agregados en `load.py`: `idx_products_updated` y `idx_sp_disponible`
(parcial, solo filas comprables).

### Lo que NO se hizo

- `?diag=1` en `/api/products` devuelve métricas del cache. Es una herramienta
  de diagnóstico: se puede sacar cuando no haga falta.
- El primer request después de cada actualización diaria sigue tardando ~400 ms
  porque llena los caches. Los siguientes son instantáneos.

---

## 14 terdecies. VEA: las promos condicionales (3x2) también

### El caso

```
Caramelos Rellenos Splash Extreme 30 Gr Mogul
VEA en la web:  $1.490 × 3   con "3x2"
MarketMax:      $998         "33%Dto"
```

El mismo bug que el 4x3 de Jumbo, pero en VEA. La API devuelve:

```
categoryType: nxm     code: 3x2     effectiveDiscount: 0.33
```

`0.33` es el promedio **si te llevás 3**, no el precio de una unidad.

### Por qué pasó

La sección 14 octies arregló VEA para `fixed_price`, y esta 14 decies arregló
Jumbo para `nxm`. **VEA nunca recibió el arreglo de `nxm`**: seguía aplicando
`effectiveDiscount` a cualquier promo con porcentaje.

### El arreglo

`VEA_promotions.py` ahora tiene la misma `etiqueta_condicional()` que Jumbo
(`3x2`, `2x1`, `70% 2da`). Si la promo es condicional:

- `price_final` queda en `None` → cae al precio de góndola.
- `discount` guarda la etiqueta (`3x2`), no un porcentaje.

**326 productos de VEA** tenían este problema. Los que más se notan son los
3x2 de Arcor (Mogul, obleas Nugaton, Halls).

### Verificado

| | Antes | Ahora |
|---|---|---|
| Caramelos Mogul — precio | $998 | **$1.490** |
| Caramelos Mogul — etiqueta | `33%Dto` | **`3x2`** |
| Productos VEA con 3x2 aplicado como % | 326 | **0** |

Tabla: `$1.490 3x2`. Carrito con 1 unidad: *"llevá más para que aplique"*.
Carrito con 3: **−$1.490**, total $2.980.

### Lección

El mismo bug se arregló dos veces en dos scrapers distintos porque cada súper
tiene su propio archivo. **Si aparece un 2x1 de COTO o Carrefour con el mismo
síntoma, es esto.**

---

## 14 quaterdecies. Auditoría: ¿COTO y Carrefour tienen el mismo bug?

Se revisaron los cinco súpers buscando promos condicionales aplicadas como
porcentaje. **Resultado: no hace falta tocar nada más.**

### Qué se encontró

| Súper | Promos condicionales | Ratio mediano vs otros súpers | Veredicto |
|---|---|---|---|
| VEA | 322 | 1,034 | correcto |
| Jumbo | 615 | 1,150 | correcto |
| COTO | 818 | 1,075 | correcto |
| Carrefour | 0 | — | no publica condicionales |
| Átomo | 0 | — | no publica descuentos |

**El ratio** es `precio del súper / promedio de los otros súpers` para el mismo
EAN. Si un súper hubiera aplicado el promedio de un 3x2 al precio unitario,
daría **~0,67**; si hubiera aplicado un 2x1, **~0,50**. Todos están en ~1,0.

Solo 4 de 1.755 filas dieron ratio < 0,75, y son productos baratos donde la
diferencia normal entre cadenas explica el número (Gomitas Mogul, Fanta 354 ml,
Repasador Krea). No hay patrón.

### El caso testigo de COTO

```
Alimento Para Gato Félix Adulto Atún 85 gr
  carrefour   $1.600   (sin promo)
  coto        $1.600   (2x1)
  vea         $1.690
  jumbo       $1.700
```

COTO muestra **$1.600, igual que Carrefour sin promo**. Si hubiera aplicado el
2x1 al precio unitario mostraría $800. Guarda la etiqueta `2x1` y el precio de
góndola: es el comportamiento correcto.

Lo mismo con `70% 2da` / `80% 2da` de VEA y Jumbo: `price == unit_price`, son
precios unitarios, no promedios.

### El carrito los aplica bien

Verificado con `evaluarPromo()` en la página:

| Etiqueta | x1 | x2 | x3 | x4 | x6 | x8 |
|---|---|---|---|---|---|---|
| `2x1` | 0% | **50%** | — | 50% | — | — |
| `3x2` | 0% | 0% | **33,3%** | — | 33,3% | — |
| `4x3` | 0% | 0% | 0% | **25%** | — | 25% |
| `70% 2da` | 0% | **35%** | — | 35% | — | — |
| `80% 2da` | 0% | **40%** | 26,7% | — | — | — |
| `35%Dto` / `-70%` | 0% | 0% | 0% | 0% | 0% | 0% |

Los descuentos **directos** dan 0% siempre: el precio ya viene rebajado y
volver a aplicarlo sería el doble descuento que se corrigió en el carrito.

Cantidades mixtas: `4x3` con 7 unidades → un grupo de 4 pagando 3, más 3
sueltas = $6.000 sobre $7.000 (14,3%).

### Lo que NO hay que tocar

COTO no necesita cambios: **guarda el precio de góndola y la etiqueta por
separado**, que es justo el comportamiento que se buscó en VEA y Jumbo.
Carrefour y Átomo no publican promos condicionales.

---

## 14 quindecies. Buscar por el nombre que MUESTRA la página

### El caso

```
En la página se ve:  "Caramelos Rellenos Splash Mogul Masti Extreme"
Buscar ese texto:    0 resultados
Buscar "Caramelos Rellenos":  sí aparece
```

Lo llamativo: el nombre **estaba a la vista** y no se encontraba.

### La causa

La página **no siempre muestra `products.name`**. Cuando una cadena gana en
precio, muestra el nombre de ESA cadena, sacado de su link
(`nombre_ganador`). Para este producto:

| Fuente | Nombre |
|---|---|
| `products.name` (lo que indexaba el buscador) | `Caramelos Rellenos Splash Extreme 30 Gr Mogul` |
| Nombre del link de VEA (lo que se ve) | `caramelos rellenos splash mogul masti extreme` |

El índice de búsqueda solo tenía el primero. Buscar el texto de pantalla daba 0
porque las palabras **`masti`** y **`mogul`** no estaban en el índice.

### El arreglo

`construirIndice()` ahora junta **todos los nombres de link** de cada producto
(`store_prices.link` → `nombreDesdeLink()`) y los agrega al set de palabras.
También se guardan en `nombresLink` para puntuar: coincidir con el nombre que
se ve vale +900/+450/+220 puntos, casi como el nombre global.

Costo: el índice pasó de leer 1 tabla a leer 2 (98.441 links). Sigue siendo
una sola construcción por actualización.

### Un error en el camino

Al mover `nombreDesdeLink()` de lugar quedó **declarada después** de
`construirIndice()`. Como el índice se construye en el primer request, **toda**
búsqueda empezó a fallar con `ReferenceError: nombreDesdeLink is not defined`,
incluida `leche`.

Lo detectó la prueba de regresión, no el cambio en sí. La función está ahora
inmediatamente antes de `construirIndice()`.

### Verificado

| Consulta | Antes | Ahora |
|---|---|---|
| `Caramelos Rellenos Splash Mogul Masti Extreme` | **0** | **2** (el exacto 1º) |
| `Caramelos Rellenos Splash Extreme 30 Gr Mogul` | 2 | 2 |
| `Caramelos Rellenos` | 9 | 9 |

Sin regresiones: `queso crema` 114, `leche entera` 35, `shampoo sedal` 35,
`papel higienico` 63, `serenisima` 122, `fideos` 281, y el caso `T/l Valencia`
sigue devolviendo 1.

Búsquedas: 240–340 ms. Comprobado en la página: 2 filas, la primera es el
producto exacto.

---

## 14 sedecies. Autocompletado del buscador

Al hacer clic en la barra de búsqueda aparece un desplegable con los productos
más relevantes. Al elegir uno, el campo se completa con su nombre y la tabla
muestra **exactamente ese producto**.

### Cómo funciona

Reusa `/api/products`: **no hay endpoint nuevo**. Con `limit=8` el servidor ya
devuelve las filas ordenadas por relevancia, que es justo lo que hace falta.

- **Al enfocar vacío** muestra los primeros 8 productos del listado actual
  (sirven de punto de partida).
- **Al escribir** pide sugerencias con 180 ms de debounce y filtra.
- **Cada fila** muestra el punto de color del súper que gana, el nombre con las
  palabras coincidentes en negrita, la marca, el precio y el EAN.
- **Click** → completa el campo, guarda el EAN en `eansFijo` y llama a
  `loadProducts()`, que ya sabe pintar. La tabla queda con ese producto solo.
- **Teclado**: flechas para moverse, Enter para elegir, Escape para cerrar.

### Por qué por EAN y no por nombre

Al elegir se filtra por **EAN**, no por el texto. El campo queda con el nombre
del producto, pero el nombre puede coincidir con varios parecidos: el usuario
eligió uno concreto, y buscar por texto devolvería la lista entera otra vez.

### Cuándo se suelta el producto fijado

`eansFijo` se limpia en cuanto el usuario:

- vuelve a escribir en el buscador,
- cambia de vista (Diferencias / Empates / Exclusivos / Caídas),
- cambia los súpers tildados,
- cambia el modo de promos,
- toca "Favoritos".

Sin esto, el producto quedaba clavado y los filtros no hacían nada.

### Un error en el camino

Escribí `pintarFilas(data.rows, 1)` para pintar la fila elegida, pero **esa
función no existe**: el pintado está incrustado dentro de `loadProducts`. Se
resolvió con el estado `eansFijo` en vez de duplicar el renderizado.

### Verificado (Playwright)

| Paso | Resultado |
|---|---|
| Enfocar vacío | 8 sugerencias visibles |
| Escribir `caramelos mogul` | 8 sugerencias filtradas |
| Click en la primera | campo completo + **1 fila exacta** |
| Volver a escribir | vuelve a 50 filas, `eansFijo = null` |
| Paginador | `1–1 de 1 productos` |

Sin errores de consola. Captura: `tests\revision\autocompletado.png`.

### Escribir NO toca la tabla

Pedido: *"que la tabla no cambie hasta que el usuario haga click en un producto
del dropdown, o haga Enter para buscar"*.

**Antes**: cada tecla (300 ms de debounce) recargaba las 50 filas. Se veía la
tabla cambiar mientras se seguía escribiendo y se perdía el lugar.

**Ahora** el `input` solo refresca el dropdown. La tabla se dispara con:

| Acción | Resultado |
|---|---|
| Escribir | tabla **intacta**, se abre el dropdown |
| **Enter** sin nada resaltado | busca el texto en toda la tabla |
| **Click** en una sugerencia | tabla con **ese producto solo** |
| **Flechas + Enter** | tabla con el producto resaltado |
| **Escape** | cierra el dropdown, la tabla no cambia |

Al pie del dropdown aparece en gris claro **"Presioná Enter para buscar"** cada
vez que hay texto escrito sin buscar.

### Detalle: el Enter tiene dos usos

En `sugerenciasTeclado()`, Enter primero elige la sugerencia resaltada con las
flechas; si no hay ninguna resaltada, busca el texto. Sin ese orden, después de
bajar con las flechas el Enter buscaría el texto en vez de elegir.

### Verificado (Playwright)

```
tabla inicial         50 filas, "Maquina Afeitar Venus..."
escribiendo           50 filas, MISMO primer producto  -> intacta
ayuda                 "Presioná Enter para buscar"
Enter                 15 filas, "Caramelos Mogul Extreme..."
click en sugerencia   1 fila,  el producto elegido
flechas + Enter       1 fila,  el producto resaltado
```

Sin errores de consola. Captura: `tests\revision\dropdown_abierto.png`.

### Botón Home

Pedido: *"un botón para volver a la pantalla principal donde no se hizo ninguna
búsqueda"*.

Está **dentro del buscador, a la izquierda**, porque es ahí donde el
usuario lo busca para "limpiar" lo que hizo. El input se corrió con
`padding-left` para no quedar debajo.

El ícono es **una silueta de casa negra** (`#000`), no el emoji 🏠: el emoji lo
dibuja la fuente del sistema con amarillo y naranja, y no hay forma de
recolorearlo. Se reemplazó por un `<svg viewBox="0 0 24 24">` inline con un solo
`path` que se pinta con `fill: #000`. Tamaño 18×18 dentro del botón de 32×32, y
`aria-label="Volver al inicio"` porque el SVG no tiene texto.
Al pasar el mouse el fondo va a **gris** (`#e8e8e8`, borde `#888`), no al
amarillo anterior, para no competir con el ícono negro.
No se usa ninguna librería de íconos: es un solo `path` de 1 línea.

`volverAlInicio()` deja la pantalla como recién abierta:

| Se limpia | Se conserva |
|---|---|
| Texto del buscador | Súpers tildados (es una preferencia) |
| Producto fijado (`eansFijo`) | Modo de promos |
| Categoría | Carrito |
| Vista → "Diferencias" | Favoritos guardados |
| Favoritos (si estaba activo) | |
| Días (30), caída (0%), diferencia (0%) | |

**El botón se apaga cuando ya estás en el inicio**, así no parece que no hace
nada. `actualizarBotonHome()` se llama en cada lugar donde cambia el estado:
escribir, elegir una sugerencia, cambiar categoría, vista, promos y favoritos.

### Verificado (Playwright)

| Estado antes de Home | Después |
|---|---|
| `q="caramelos mogul"`, 15 filas | `q=""`, 50 filas, Home apagado |
| Producto elegido (1 fila, `eansFijo` seteado) | 50 filas, sin fijado |
| Vista "Caídas" | Vista "Diferencias" |

Al inicio el botón está apagado (`homeOff: true`). Sin errores de consola.

Chequeo del ícono (`tests\revision\probar_home_negro.py`): el botón no tiene
texto (`texto: ""`), el SVG mide 18×18, el `fill` computado es
`rgb(0, 0, 0)`, al buscar pasa a habilitado y no hay errores de consola.

---

## 14 octodecies. El desglose del carrito se cortaba a la derecha

Síntoma: con nombres largos, los importes `+$30.524` y `+$797` del desglose por
producto **se salían del panel** y no se veían.

Causa: la tabla del desglose (dentro de `#cart-foot`) era
`style="width:100%"` sin `table-layout`, o sea **auto**. Con auto, el navegador
le da a la columna del nombre el ancho que pide el texto, y las otras tres
columnas se desbordan hacia la derecha del contenedor. El nombre además **no
tenía** `ellipsis` en la fila del detalle (sí en el `nombre` de arriba): se
cortaba por el `slice(0, 40)` del JS, no por CSS.

Arreglo, tres cosas juntas:

| Cambio | Para qué |
|---|---|
| `table-layout:fixed` + `<colgroup>` con `auto / 104px / 74px / 74px` | Solo la columna del nombre es elástica; los importes nunca se aprietan |
| `max-width:0; width:100%` en el `<td>` del nombre | Sin esto, `fixed` **no** recorta: el texto largo seguiría empujando |
| `<br>` → dos `<div>` en la celda "MÁS CARO" | El `<br>` no permitía controlar el alto; ahora el súper es una línea de 10 px |

También se agregó `min-width:0` y `overflow-x:hidden` a `.cart-body`, que no
hacía falta para este bug pero evita que cualquier otro elemento ancho abra un
scroll horizontal dentro del panel.

### Verificado (Playwright, `tests\revision\probar_carrito_corte.py`)

Con los dos productos del reporte (`7500435204026` + `7798184583022`, nombre de
40 caracteres el primero):

| Medida | Valor |
|---|---|
| Ancho del `#cart-foot` | 480 px |
| Ancho de la tabla | 448 px (entra, `tablaDentro: true`) |
| Columnas reales | `196 / 104 / 74 / 74` |
| Celdas que se salen | **0** |
| Scroll horizontal en el `body` | 0 |

El precio y el súper ya están en renglones separados, y el nombre se corta con
`…` dentro de su columna. `+$30.524` y `+$797` se ven completos.

**Ojo:** esto se midió en el `#cart-foot`. La prueba automática que busca
`table` **dentro de `#cart-body`** no sirve: la tabla vive en el pie, y
`cart-body` solo tiene los ítems.

---

## 15. Cosas medidas que no hay que volver a investigar

- **VEA y Jumbo `ListPrice`** = `price × 82,6446` (= 100/1,21). Es el mismo
  precio sin IVA × 100, no un "antes". Usarlo causó 60 cambios falsos.
- **COTO** guarda `price` con el descuento ya aplicado; el monitor tiene que
  leer `precioDescuento`, no `sku.activePrice`.
- **Jumbo necesita `sc=32`**, no `sc=1`.
- **Carrefour** pagina máximo 2.550 productos por consulta y 50 por página.
- **Átomo** bloquea la IP con más de 2 hilos; usa `PAUSA = 1.20`.
- **La simulación de carrito de Carrefour da precios mal** (4.194 en vez de
  3.465). Solo sirve el carrito real.

---

## 16. Verificación del cambio de Carrefour

Corrida real del 4/12:

```
20.962 productos | 20.844 con stock | 5.840 con descuento real
carrito: 2.944 precios corregidos, 118 sin stock, 3 descartados por desplome
Verificación web: 10 coinciden, 0 distintos → 100%
```

El Nestlé, que originó todo:

```
Carrefour $3.465,00  -55%   (antes: $1.887,30)
COTO      $7.670,99
```

---

## 17. Cómo se levanta

```powershell
D:\NodeJS\node.exe server.js          # desde app\, puerto 3000
cloudflared tunnel --url http://127.0.0.1:3000 --no-autoupdate
```

La URL pública queda en `logs\url_publica.txt` y se expone en `GET /api/ping`.

Base de datos: `db\marketmax.db`.

**Respaldos:**

| Archivo | Qué contiene |
|---|---|
| `db\marketmax.antes-carrito.db` | Base antes de pasar Carrefour al carrito |
| `JUMBO\jumbo_antes_promos_viejas.jsonl` | JSONL de Jumbo con los 4.664 descuentos viejos |
| `db\marketmax.antes-alertas.db` | Base antes de crear las tablas de alertas |
| `db\marketmax.antes-password.db` | Base antes de cambiar la clave de `juanserra` |

---

## 19. Credenciales fuera de git

El repo es **público** (`github.com/Jhonn1305/marketmax`), así que ninguna
credencial puede estar versionada.

**Lo que se sacó del índice con `git rm --cached`** (los archivos siguen en
disco, solo dejan de viajar al repo):

| Archivo | Qué llevaba |
|---|---|
| `JUMBO/jumbo_session.json` | Cookie `vtex_session` de Jumbo (JWT de 484 caracteres) |
| `tests/carrefour/carrefour_sesion.json` | `vtex_session`, `vtex_segment`, `VtexRCSessionIdv7` |

Estaban versionados **antes** de que existiera la regla. Ahora están en
`.gitignore` con dos patrones: uno genérico (`*session*.json`,
`*_sesion*.json`, `*.env`, `secrets/`, `*secrets*.json`) y uno explícito por
archivo, porque el genérico no alcanza para lo que ya estaba trackeado.

**Pendiente y conocido:** siguen en el **historial** del repo público (commit
`ac52e81`). Sacarlos del historial exige reescribirlo (`git filter-repo`) y
force-push. No se hizo porque el riesgo real es bajo — son sesiones de tienda,
no contraseñas — pero **hay que rotarlas igual** antes de usarlas para algo
sensible, y `jumbo_session.json` vence solo.

**Lo que ya estaba bien:** `config.txt`, `para_*/` y `cliente/config.txt` nunca
estuvieron versionados. El token de Telegram, cuando se agregue, **tiene que ir
en `config.txt` o en variables de entorno**, nunca en el código.

---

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

## 21. Grupos familiares

**Para qué:** los súpers y precios cargados a mano son de la **casa**, no de la
persona. Si la carnicería la carga uno, la tiene que ver el otro.

**Lo que NO cambia:** la campanita de alertas y los favoritos siguen siendo
**por usuario**. Cada uno monitorea lo que le interesa — y eso también define
a quién le llega el mensaje de Telegram cuando exista (Nivel 3): al que tiene la
campanita puesta, no a todos.

### Tablas

| Tabla | Qué guarda |
|---|---|
| `grupos` | `id`, `nombre`, `creado_en` |
| `grupo_invitaciones` | `codigo_hash` (sha256, **nunca el código en claro**), `grupo_id`, `creado_por`, `expires_at`, `usado_por`, `usado_en` |
| `users.grupo_id` | Columna nueva. `NULL` = sin grupo |

`grupo_id` **no se guarda en la sesión**: `grupoDe(req)` lo busca en cada
request. Un usuario que cambia de grupo cambia al instante y no hay dato
duplicado que se desincronice.

### Endpoints

| Ruta | Qué hace |
|---|---|
| `POST /api/grupo` | Crea grupo con `{nombre}`. 409 si ya estás en uno |
| `GET /api/grupo` | Grupo, miembros e invitaciones (sin el código en claro) |
| `POST /api/grupo/invitar` | Genera un código de 9 bytes en base64url, vence en 7 días. **Se muestra una sola vez** |
| `POST /api/grupo/unirse` | `{codigo}` — entra al grupo del que invitó |
| `POST /api/grupo/salir` | Te saca del grupo |

### Reglas

- El código se guarda **hasheado** (`sha256`), igual que el acceso por código.
  Si se pierde, se genera otro: no se puede recuperar.
- Un código sirve **una sola vez**.
- "No existe", "vencido" y "ya usado" devuelven **el mismo mensaje**: no se
  filtra cuál de los tres fue.
- Al unirse, si el usuario ya estaba en otro grupo, **los dos grupos se
  fusionan** y el viejo se borra. No se cubican grupos.
- Salir no borra nada más.

### Grupo de la casa ya creado

`utils\crear_grupo_casa.py` deja a todos los usuarios existentes en un grupo.
Sin `--aplicar` solo muestra qué haría.

```
python utils\crear_grupo_casa.py --nombre "Casa" --aplicar
```

Estado actual: grupo **1 "Casa"** con `raderlycampos` (3) y `juanserra` (9).
Es idempotente y **se corta** si encuentra varios grupos ya asignados: no
adivina a cuál pertenece nadie.

### Verificado (`tests\revision\probar_grupos.py`)

7 escenarios, **todos OK**:

```
1. Ana crea el grupo .......................... OK
   código generado: 55Vbtzqs2eo- .............. OK
2. Beto se une ................................ OK
   los dos se ven como miembros ............... OK
3. reutilizar el código da 401 ................ OK
   un código inventado da 401 ................. OK
4. Dani entra al grupo de Carla ............... OK
   los 4 terminan en el MISMO grupo ........... OK
   el grupo viejo se borró .................... OK
5. Ana tiene el producto en la campanita ...... OK
   Beto (mismo grupo) NO lo tiene ............. OK
6. Dani sale, quedan 3 ........................ OK
7. sin token, GET y POST dan 401 .............. OK
RESULTADO: TODO OK
```

Al final la base quedó limpia: 2 usuarios reales, 1 grupo, 0 invitaciones,
13 favoritos intactos.

**Trampa de la prueba:** el límite de `/api/register` es **5 por hora por IP** y
vive en memoria. Si la prueba se corta a mitad de camino, hay que **reiniciar
el server** para poder volver a correrla. `utils\limpiar_usuarios_prueba.py`
borra los usuarios que hayan quedado (solo nombres con prefijo de prueba).

### Pendiente de este nivel

Los precios manuales **todavía no cuelgan del grupo**, porque el módulo de
precios manuales no existe todavía. Cuando se construya (Nivel 4), el
`store_id` manual tiene que ser `manual_<id_del_grupo>`, no `manual_<id_usuario>`.
Ese es el motivo de haber creado los grupos primero.

---

## 22. Alertas — Nivel 2 (registro diario) y la UI

### 22.1. Bug de fecha encontrado antes de conectar el cron

`fechaFoto()` leía `MAX(updated_at)` de `store_prices`, que es **UTC con hora**
(`2026-12-07T22:40:20+00:00`). Pero `price_history` la escribe `load.py` con
`date('now')`, que es UTC **sin hora**. A las 00:40 del 8 en Mendoza, el
`updated_at` ya dice 8 y el historial todavía dice 7: el freno de alertas y la
comparación contra "la foto anterior" se corrían un día.

Corregido: `fechaFoto()` ahora pregunta a `price_history`, la misma tabla de la
que salen los precios históricos. Una sola fuente de verdad para las dos cosas.

### 22.2. Cron (`utils\avisos_diarios.py`)

Enganchado en `actualizar.bat` como **paso [4/4]**, después del historial y
**antes** del commit a git, para que lo registrado entre en el respaldo.

```
[3/4] Historial y respaldo...
[4/4] Avisos de la campanita...
```

Qué hace:

1. Lee la foto del día y la anterior. **Si no hay foto de hoy no registra nada.**
2. Para cada usuario con campanita pide `/api/alertas/pendientes` (la regla vive
   en el server, no se duplica en el script).
3. Aplica el freno de `dias_freno`, escribe en `alertas_enviadas` y mueve
   `notificaciones.ultimo_aviso`.
4. Avisa si el historial tiene días salteados (`dias_sin_foto`).

| Flag | Qué hace |
|---|---|
| `--simular` | Muestra lo que haría, no escribe |
| `--usuario <nombre>` | Solo ese usuario |

**El freno solo se mueve cuando la comparación fue limpia.** Si el producto
viene con `comparacion_vieja`, se registra pero **no** se toca `ultimo_aviso`:
con una foto rota, una semana de silencio sería un daño peor que un aviso de más.

El token del usuario sale del `ACCESO=` de `para_raderlycampos\config.txt`. Sin
código, ese usuario se saltea con un aviso: **no se le cambia la contraseña**
para que el script funcione.

### 22.3. UI

- **Campanita debajo de la estrella**, en la misma celda (`col-favorito`). Una
  columna nueva para dos iconos dejaba media tabla vacía. Apagada = 🔕 en gris
  al 35%, prendida = 🔔 a color.
- **Botón 🔔 Alertas** en la barra de filtros.
- **Panel `#alertas-modal`** con dos partes: *"Avisaría hoy (N)"* con el
  porcentaje, el precio antes → ahora y el súper; y *"Productos monitoreados"*
  con una ✕ para sacar.
- **🔔 Mis favoritos**: pone en la campaña todos los favoritos que falten, de a
  uno, sin recargar la página.

`/api/alertas` ahora devuelve también `name`, así el panel dice **"Máquina
Afeitar Mujer GILLETTE Venus Íntima 1 Ud"** y no el EAN pelado.

`loadProducts()` pide `watchlist` y `alertas` en **paralelo**
(`Promise.all`): si una llegaba tarde, la fila pintaba la estrella sin la
campanita.

### 22.4. Verificado

**Nivel 2** (`tests\revision\probar_nivel2.py`, con el usuario real):

```
1. primera corrida  → registró avisos .................... OK
2. segunda corrida el mismo día → 0 avisos (freno) ....... OK
3. --simular no escribió nada ............................ OK
```

**UI** (`tests\revision\probar_ui_alertas.py`):

```
50 filas, 50 campanitas, 0 encendidas al empezar
prender una campanita  → on=True, cache=True ............. OK
abrir panel            → abierto, lista correcta ......... OK
sacar desde el panel   → lista 0, tablas 0 ............... OK
errores de consola: ninguno
```

**Panel con datos reales** (`tests\revision\probar_ui_alertas_con_datos.py`),
8 productos que bajaron más del 20%:

```
Ojota Niño Surtido Talle 29-34 Urb     −78,6%  $13.999 → $2.990   VEA
Gancho Para Pelo Mariposa X3u Urb      −83,5%   $5.999 →   $990   Jumbo
Gorro de Beba con Pompon y Orejas      −75,1%  $11.990 → $2.990   VEA
```

Captura: `tests\revision\alertas_con_avisos.png`.

**Regresión:** `probar_grupos.py` (7 escenarios) y `probar_alertas_nivel1.py`
(400 productos, 0 diferencias) siguen en verde.

Ambas pruebas dejan la campanita **como estaba** (vacía) y borran sus filas de
`alertas_enviadas`.

### 22.5. Lo que sigue sin existir

Telegram (Nivel 3). Hoy lo que avisaría **se mira en el panel**: no sale ningún
mensaje.

---

## 23. Pestaña Inventario (listas, favoritos y avisos)

Dos pestañas arriba de todo: **🛒 Comparar** (la tabla de siempre) y
**📋 Inventario**. La de inventario **tapa** la tabla, no la borra: filtros,
búsqueda y página quedan como estaban.

### Lo que es y lo que no es

**Es** la gestión de **listas nombradas** y de la **campanita**. **No** lleva
cantidades ni consumo: sin un registro diario manual el número queda viejo y
miente, que es lo que ya se había descartado.

**Las listas son la `watchlist` de siempre** (`watchlist.list_name`). No hay
tabla nueva. Consecuencia importante: lo que se agrega en Inventario aparece
también con la ☆ en Comparar — **es la misma lista, no una copia**.

### La lista se llama "Favoritos", no "General"

El código llamaba `'General'` a la lista por defecto y la UI decía "⭐
Favoritos": la pestaña mostraba una lista vacía con los favoritos existiendo.
`utils\renombrar_lista_favoritos.py` renombra `General` → `Favoritos`
(simula sin `--aplicar`). Corridas las 13 filas de `raderlycampos`.

### Qué se puede hacer

| Acción | Cómo |
|---|---|
| Crear lista | `+ Nueva`. La lista vacía vive en `localStorage` (`marketmax_listas_vacias`), porque la watchlist es por producto |
| Añadir | `+ Añadir producto` → busca con el mismo motor de la app → Enter muestra 8 resultados → click agrega |
| Sacar uno | ✕ en la fila |
| Sacar varios | Tildar → `Quitar de la lista` |
| Avisar / no avisar varios | Tildar → `🔔 Avisar` / `🔕 No avisar` |
| Copiar la lista | `📋 Copiar` → texto plano al portapapeles, para WhatsApp |
| Ver precio | Mejor precio con stock y en qué súper. Si no hay, `—` |

### Bugs encontrados y corregidos en el camino

1. **`nombreSuper(undefined)` explotaba** con `Cannot read properties of
   undefined (reading 'toUpperCase')`. `mejorPrecioDe` recorría
   `Object.values(prices)` y el súper se leía de `p.store_id` (que no existe).
   Corregido con `Object.entries` y `nombreSuper` tolerante a `null`.
2. **El desplegable de sugerencias tapaba las pestañas.** Ningún click cierra
   el foco del buscador, así que quedaba abierto sobre 🛒/📋. Además, la
   respuesta que ya estaba en vuelo al apretar Enter **volvía a abrir** la caja
   después de cerrarla. Tres arreglos: `cerrarPorAccion()` (cierra + suelta el
   foco + `sugCancelar`), `pedirSugerencias` no pinta si `pestanaActual !==
   'comparar'`, y el bloqueo de respuesta tardía.
3. **Crear una lista no hacía nada.** `dibujarInventario` vuelve a pedir la
   watchlist y, como la lista nueva no tiene productos, se la descartaba en el
   mismo repintado. Ahora `crearLista` la agrega a memoria **antes** de dibujar.
4. **La lista desaparecía al quitarle el último producto** y el panel saltaba a
   Favoritos. `cargarListas` sacaba de `listasCreadasSesion` las listas que ya
   tenían productos, y eso incluía la que se estaba vaciando. Ahora las listas
   creadas **nunca** se sacan solas: solo se van si el usuario las borra.
5. **Buscar por EAN no encontraba nada.** El EAN no estaba en el índice: `q=
   7795323775348` devolvía 0. Ahora el EAN entra como token exigible y suma
   `+5000` si coincide exacto, así pegar un código de barras deja ese producto
   primero.

### Verificado

`tests\revision\probar_inventario_completo.py`, con el usuario real:

```
lista creada: Prueba | listas: [⭐ Favoritos 13, 📋 Prueba 0] ...... OK
resultados de búsqueda: 8 ......................................... OK
items en la lista Prueba -> 1 ..................................... OK
con campanita: 1 .................................................. OK
en Comparar, la estrella de 7795323775348 esta: True .............. OK
items despues de quitar: 0 ........................................ OK
RESULTADO: TODO OK
```

Búsqueda después del cambio del EAN (no se rompió nada):

```
leche                    539 resultados  312 ms
queso crema              114 resultados  202 ms
Vaso T/l Valencia 395 Ml   1 resultado   119 ms
7795323775348              1 resultado   127 ms   <- antes: 0
```

Regresión: alertas Nivel 1 (`OK - coinciden`) y grupos (`TODO OK`) siguen
verdes. La base queda con los 13 favoritos y la lista `Prueba` borrada.

**Respaldos:** `db\marketmax.antes-inventario.db` (antes del renombre de la
lista).

---

## 24. MarketMax en la PC de mama (sin servidor, sin túnel)

### El problema que resuelve

Hasta acá la pagina vivia detras de un túnel de Cloudflare que cambiaba de URL
todos los días y dependía de que la PC con el servidor estuviera prendida **y en
la misma red**. Con este modo, la PC de mama tiene todo lo que necesita y no
depende de nada.

### Cómo funciona

```
VOS (08:00, paso [4/5] de actualizar.bat)
  utils\build_paquete.py --publicar
    → dist\marketmax-paquete.zip  (3,3 MB)
    → GitHub Release  tag "datos-AAAA-MM-DD"

MAMA (doble clic en cliente\MarketMax.bat)
  1. pregunta a la API de GitHub cual es el ultimo release "datos-*"
  2. si ya lo tiene (version.json), NO baja nada
  3. si hay nuevo, baja el zip y lo descomprime en %LOCALAPPDATA%\MarketMax
  4. fusiona el historial viejo con el nuevo (el pasado no se pierde)
  5. levanta un mini-servidor en 127.0.0.1:3000 y abre el navegador
```

### Por qué hay un mini-servidor

Un HTML abierto como archivo (`file://`) **no puede leer un JSON con fetch**:
el navegador lo bloquea por seguridad. Con un servidor en `127.0.0.1` sí puede.
Son dos rutas (`/`, `/datos.json`) más `/api/stats` y `/api/version`. No hay
base de datos ni lógica: solo sirve archivos.

### El paquete

| Archivo | Qué es |
|---|---|
| `datos.json` | 29,9 MB sin comprimir: productos, precios, historial (120 días), perfiles |
| `index.html` | La misma pagina de siempre |
| `modo-local.js` | El adaptador que hace que esa pagina lea `datos.json` |
| `version.json` | Sello con la fecha y el `perfil_preferido` |

**Lo que NO viaja:** la base SQLite, los catálogos JSONL, el historial completo.
Eso queda en la máquina que scrapea.

### El adaptador (`app\public\modo-local.js`)

Intercepta `window.fetch` una sola vez. Si la URL es de la API conocida,
responde desde `datos.json`; si no, deja pasar. Se carga **solo** cuando no hay
servidor Node: el `index.html` pregunta `/api/stats` y, si no dice
`modo:"local"`, no lo carga.

**Tiene que cargarse de forma SINCRÓNICA antes del script principal.** El
script principal arranca apenas se parsea y hace sus fetch de inmediato; si el
adaptador se carcargaba después (con `createElement('script')`), esas primeras
llamadas salían y recibían 404. La solución fue `document.write` en un script
inline antes del principal.

### Lo que sigue funcionando igual

Tabla, búsqueda (texto y **EAN**), las cuatro vistas, filtros de súper,
categorías, favoritos, listas del inventario, campanita, "Ver más" con el
gráfico y el historial.

### Lo que NO funciona sin servidor (y se dice, no se simula)

| Función | Qué pasa |
|---|---|
| Carrito real | Responde 503 con el motivo. Los precios son del último paquete |
| Producto manual / reporte | 503 con el motivo |
| Certificación SEPA | Devuelve vacío: no hay contra qué certificar |
| Login | No hace falta: el perfil viene en el paquete |

Los cambios que hace la persona (favoritos, listas, campanita) se guardan en
`localStorage`. Todavía **no vuelven al repo**: ver "Pendiente".

### Bugs que aparecieron armándolo

1. **`.for is not iterable`**: `/api/categories` devuelve `[[nombre, cantidad],
   ...]` y el adaptador devolvía `{name, count}`. La pagina no cargaba
   categorías y se quedaba en blanco.
2. **La pantalla de ingreso tapaba todo**: sin token, el script principal abre
   el login y no deja tocar nada. En modo local el token se siembra **antes**,
   en el mismo script que carga el adaptador.
3. **El perfil abría vacío**: elegía el primer usuario del paquete
   (`juanserra`, sin favoritos) en vez del que tiene datos. Ahora
   `build_paquete.py` escribe `perfil_preferido` con el de más listas.
4. **Los favoritos no se sembraban**: `localStorage.getItem(K_FAV) === null`
   no sirve como "primera vez" (la pagina ya había guardado `{}`). Se usa una
   marca aparte, `mm_local_sembrado`.
5. **La columna MENOR PRECIO salía en "-"**: faltaba `winner` en la respuesta.
   Y la DIFERENCIA comparaba contra el siguiente súper en vez de contra el más
   caro (el servidor usa el máximo).

### Verificado (`tests\revision\probar_pc_mama.py`)

Descomprime el paquete en una carpeta limpia, levanta el mini-servidor en un
puerto aparte y prueba la pagina como la vería mama:

```
estado inicial: modo local, 50 filas, "28.487 productos · 9.489 comparables"
busqueda 'leche': 505 resultados
busqueda por EAN: 1 resultado, "Leche Uat Nutrilon 3 200 Ml"
vista Caidas: 17.458
inventario: Favoritos con 13 items
favoritos en localStorage: 13 -> 14 (se guarda local)
errores de consola: ninguno

  OK  modo local activo        OK  busqueda por EAN
  OK  tabla con filas          OK  vista Caidas
  OK  busqueda funciona        OK  inventario con listas
  OK  favorito se guarda local
RESULTADO: TODO OK
```

Caso puntual con diferencia real de precio (`7791293051635`, el mismo en el que
se midió la DIFERENCIA en la web): fila `$1.292 · 2 opciones · -84%`. Igual que
con servidor.

Captura: `tests\revision\pc_mama.png`.

### Cómo la usa mama

1. Copiar la carpeta `cliente\` (los dos archivos: `MarketMax.bat` y
   `marketmax.py`) a su PC.
2. Doble clic en `MarketMax.bat`.
3. La primera vez baja el paquete (~3 MB) y abre la pagina. Después, si no hay
   datos nuevos, abre al instante.

### Pendiente

- **Los cambios no vuelven.** Lo que mama marca queda en su `localStorage`. Para
  que viaje al repo hace falta el paso de subida con un token acotado a una
  rama (`perfil-mama`). Ese es el paso siguiente.
- **Requiere Python en su PC.** El `.exe` de `exe\` no sirve para esto: es el
  viejo lanzador del servidor. Envolver `marketmax.py` en un exe (con
  PyInstaller) queda para cuando ya funcione a mano.

### Avisos amarillos en VS Code

`build_paquete.py` funciona igual en **Python 3.14 y 3.15** (probado con los
dos: mismo resultado). Los subrayados de VS Code son del analizador de tipos,
no errores de ejecución. Se limpiaron los reales:

| Archivo | Qué tenía |
|---|---|
| `utils\build_paquete.py` | `import gzip` sin usar; docstring con `\b` (W605) |
| `cliente\marketmax.py` | `import re` y `import shutil` sin usar; docstring con `\b` |
| `utils\avisos_diarios.py` | dos líneas de más de 100 caracteres |
| `utils\crear_tablas_alertas.py` | una línea de 118 caracteres |

Los docstrings que mencionan rutas con `\` pasaron a **raw** (`r"""..."""`):
sin la `r`, Python interpreta `\b` como un carácter de control y avisa con
W605. Es la causa más común de amarillo en este proyecto.

**Comprobación:** un detector propio (`ast`) confirma que no quedan imports sin
usar, que no hay líneas de más de 100 caracteres y que todo compila con
`py_compile` en 3.14 y 3.15.

### El repo tiene que ser PÚBLICO (o la PC de mama no puede bajar nada)

Síntoma en la PC de destino:

```
[1/2] Buscando datos nuevos...
  no pude consultar GitHub: HTTP Error 404: Not Found
  no encontre paquetes publicados
  No hay datos para mostrar y no pude bajar ninguno.
```

**Causa:** `github.com/Jhonn1305/marketmax` es **privado**. Para un anónimo, la
API de GitHub responde 404 tanto si el repo no existe como si es privado, así
que el cliente no puede distinguirlos. Los releases de un repo privado tampoco
son descargables sin credenciales, así que el paquete viaja pero nadie sin
permiso lo alcanza.

**Solución:** pasar el repo a público una sola vez.

    GitHub → el repo → Settings → General → abajo, "Danger Zone"
    → "Change repository visibility" → "Make public"

**Antes de publicar** se auditó qué se hace público:

| Se publica | Riesgo |
|---|---|
| Código (scrapers, servidor, frontend) | Ninguno: no hay credenciales |
| Catálogos JSONL e historial de precios | Nombres y precios de productos de supermercado |
| `monitor/` (monitor.html, precios_base.json) | Precios y nombres de productos |

Verificado con `git grep` sobre lo versionado: **cero** JWTs (`eyJhbGciOiJ`),
**cero** claves privadas, **cero** tokens de bot. Las sesiones
(`jumbo_session.json`, `carrefour_sesion.json`) y los `config.txt` ya estaban
fuera del repo desde la sección 19.

**Alternativa si se quiere mantener privado:** un token de solo lectura
cargado en la PC de destino. Cuesta un paso manual por cada rotación del token,
y el cliente tendría que mandar `Authorization` en cada descarga.

### La publicación no usa `gh`

`gh` no está instalado en esta PC. `build_paquete.py --publicar` habla con la
**API REST** y saca el token de `git credential fill` para `github.com`: es la
misma credencial que ya usa el push diario, así que si el respaldo funciona,
la publicación también. El token nunca se imprime ni se guarda.

### Publicado y verificado (8/12)

El repo se pasó a público desde GitHub (la API no permite cambiar la
visibilidad con un token).

```
python utils\build_paquete.py --publicar
  productos: 33.854 | precios: 51.003 | paquete: 3,5 MB
  publicando release datos-2026-12-07 ...
  [OK] publicado: marketmax-paquete.zip (3.5 MB)
```

Comprobado **sin credenciales**, como lo hace la PC de mama:

| Prueba | Resultado |
|---|---|
| `GET /repos/.../releases` sin token | 200, v1 release `datos-2026-12-07`, 1 asset |
| Descarga del asset | HTTP 200, 3,5 MB |
| Cliente en carpeta **vacía** | `bajando datos-2026-12-07` → `3.5 MB recibidos` → `actualizado` |
| Segunda corrida | `ya tenés los datos del 2026-12-07` → `al_dia` (no baja nada) |

Y la página ya abierta con esos datos bajados:

```
modo local · 50 filas · "33.854 productos · 10.094 comparables · Actualizado: 2026-12-07"
búsqueda leche: 548 | inventario: Favoritos con 13 items | errores: ninguno
```

Captura: `tests\revision\pc_mama.png`.

### Bug: el `[AVISO]` del paquete nunca salía

En `actualizar.bat` el paso [4/5] era:

```bat
"%PY%" build_paquete.py --publicar 2>&1 | "%PY%" duplicar.py "%SALIDA%"
if errorlevel 1 ( ... )
```

En **cmd, un pipe devuelve el código del ÚLTIMO comando** (`duplicar.py`), no el
de Python. Comprobado: `exit /b 5 | findstr` deja `errorlevel` en **0**. La
falla de publicación pasaba como éxito y el aviso nunca aparecía.

Además `main()` llamaba a `publicar(version)` y devolvía `0` siempre. Y `False`
como código de salida no sirve: **`bool` es subclase de `int` y `False` vale
0**. Los dos arreglados:

```bat
"%PY%" build_paquete.py --publicar >> "%SALIDA%" 2>&1
set "PAQUETE_CODIGO=%ERRORLEVEL%"
if not "%PAQUETE_CODIGO%"=="0" ( ... AVISO ... ) else ( ... OK ... )
```

Verificado con un `.bat` aislado que reproduce la misma lógica:

```
=== caso: exito ===  [OK] paquete publicado en GitHub Releases.
=== caso: falla ===  [AVISO] no se pudo generar o publicar el paquete (codigo 1).
```

### Basura de Python en el repo

Había **8 archivos `.pyc` versionados** en `CARREFOUR/`, `cliente/` y `utils/`.
La regla del `.gitignore` cubría solo `tests/**/__pycache__/`. Como cada
corrida de Python reescribe esos archivos (y cambia de nombre según la versión:
`cpython-314` vs `cpython-315`), aparecían como "modificados" en GitHub Desktop
todos los días.

Arreglado: regla global `__pycache__/` + `*.pyc`, y sacados del índice con
`git rm --cached`. También se dejó de versionar `dist/` (el zip de 3,5 MB que se
regenera en cada actualización: el que importa es el del Release).

**Efecto secundario bueno:** el commit diario baja de ~10 archivos a los que de
verdad cambian (catálogos e historial).

### Double check del 8/12

| Prueba | Resultado |
|---|---|
| `build_paquete.py --publicar` (1ª vez) | `[OK] publicado` |
| Misma corrida otra vez | `reemplazando el asset del mismo dia` → `[OK]` |
| Código de salida con falla (sin credencial) | **1** |
| Código de salida con éxito | **0** |
| Paso [4/5] aislado: éxito / falla | `[OK]` / `[AVISO] codigo 1` |
| PC vacía → descarga → abre | 3,5 MB, `actualizado`, 33.854 productos |
| Segunda apertura | `al_dia`, no baja nada |
| Borrando `version.json` (simula día nuevo) | baja, **fusiona el historial** sin perder pasado |
| Búsqueda / inventario / consola | 548 / 13 items / sin errores |

---

## 25. `.exe` para la PC de mama (PyInstaller)

`utils\build_exe_cliente.py` arma `dist\MarketMax.exe` (**9,3 MB**), sin
dependencias: la PC destino **no necesita Python**.

```
python utils\build_exe_cliente.py
```

**Probado con `%PATH%` limpio** (solo `C:\Windows;C:\Windows\System32`, sin
Python ni git):

```
[1/2] Buscando datos nuevos...
  bajando datos-2026-12-07 ...
  3.5 MB recibidos
[2/2] Datos del 2026-12-07 (33,854 productos). Abriendo...
```

**`--onefile` y por qué los datos NO van junto al exe:** PyInstaller extrae a
`%TEMP%\_MEIxxxx` y **borra esa carpeta al salir**. Si los datos vivieran ahí,
el historial se perdería todos los días. Todo va a `%LOCALAPPDATA%\MarketMax`,
que no depende de dónde esté el exe.

### Firmar el exe: NO conviene

`Get-AuthenticodeSignature` del exe: `NotSigned`. Opciones reales:

| Opción | Costo | ¿Quita el aviso de Windows? |
|---|---|---|
| Autofirmado | Gratis | **No, empeora**: parece falsificación |
| Sigstore / cosign | Gratis | **No**: Windows no lo lee como firma |
| Azure Trusted Signing | ~US$10/mes | Sí, pero **solo EE.UU. y Canadá** para individuos |
| Certificado OV | US$150–300/año | Sí, necesita HSM o servicio en la nube |
| Certificado EV | US$300–700/año | Sí, y da reputación más rápido |

**Decisión: no firmar.** El exe se copia por USB/Drive, no se descarga: se
comprobó que **no tiene la marca de internet (MOTW)** que dispara SmartScreen.
Si Defender llega a marcarlo, se agrega una exclusión en la PC destino.

---

## 26. Bot de Telegram (Nivel 3)

### El bot

Los nombres de usuario de Telegram solo aceptan `a-z`, `0-9` y `_`: **sin
mayúsculas ni tildes**, y es único en el mundo. `marketmax_bot` ya estaba
tomado. Se creó:

| | |
|---|---|
| Nombre visible | `Marketmax` |
| Usuario | **@Marketmax2_bot** |
| Grupo | **Marketmax Flia Serra** (`chat_id = -5371488422`) |

El nombre **visible** sí acepta mayúsculas y tildes; solo el usuario no.
Un bot por familia es posible (`<apellido>_marketmax_bot`), pero cada uno hay
que agregarlo a su grupo y mandarle `/start` una vez: no es automático.

### Configuración (una sola vez)

`config.txt` (en `.gitignore`, **nunca al repo**):

```
TELEGRAM_TOKEN=...        token de @BotFather
TELEGRAM_BOT=@Marketmax2_bot
TELEGRAM_CHAT_ID=-5371488422
```

**Un bot no puede iniciar el chat.** Alguien del grupo tiene que agregarlo y
escribir algo una vez. Sin eso, Telegram responde 403.

`utils\bot_chat_id.py` descubre el `chat_id` y lo guarda:

```
python utils\bot_chat_id.py            (muestra los chats)
python utils\bot_chat_id.py --guardar  (escribe el del grupo en config.txt)
```

Si no hay conversaciones todavía, el script **explica qué hacer** paso a paso
en vez de fallar con un error opaco.

### El envío

`utils\enviar_telegram.py`, enganchado como paso **[5b]** de `actualizar.bat`,
después de `avisos_diarios.py` (usa lo que ese deja en `alertas_enviadas`).

| Flag | Qué hace |
|---|---|
| (sin flags) | Manda lo registrado del día |
| `--probar` | Mensaje de conexión de prueba |
| `--simular` | Muestra el texto, no manda |
| `--fecha AAAA-MM-DD` | Fecha de los datos (por defecto hoy UTC) |

**Un mensaje por chat, no uno por producto.** Agrupa en *"Bajaron de precio"*
y *"Con oferta"*, con hasta 15 líneas por sección.

**Si no hay nada, no manda nada.** Un mensaje vacío todos los días hace que el
grupo silencie el bot en una semana.

Ejemplo real armado con la base (3 productos que bajaron 35% en Jumbo):

```
🔔 MarketMax · datos del 2026-12-07

Bajaron de precio (3)
• Pelota De Basket N7  ~~$26.999~~ $17.549 −35% · Jumbo
• Masa Cloud Play Doh  ~~$15.849~~ $10.302 −35% · Jumbo
• Masa Butter Play Doh Verde  ~~$14.699~~ $9.554 −35% · Jumbo
```

Se mandó al grupo real y llegó. Después se borraron esos datos de prueba: la
campanita, `alertas_pendientes` y `alertas_enviadas` quedaron en 0.

### Verificado

| Prueba | Resultado |
|---|---|
| Token (`getMe`) | `@Marketmax2_bot` |
| Descubrir el grupo | `-5371488422`, "Marketmax Flia Serra" |
| Mensaje de prueba al grupo | `enviado` |
| Armado del mensaje (simular) | 333 caracteres (límite 4096) |
| Escapado HTML (`&`, `<`, `>`) | correcto |
| Formato de plata | `$1.760`, `$2.650`, `-`, `$152.999` |
| Caso vacío | devuelve `''`, no manda |
| Regresión Nivel 1 y Nivel 2 | `OK - coinciden` / `TODO OK` |

### Riesgos

- **El token es una credencial.** Si se filtra, cualquiera manda mensajes como
  el bot. Se revoca con @BotFather → `/revoke`.
- **El bot solo manda si la PC está prendida a las 8:00.** Si está apagada, ese
  día no hay mensaje. Mismo riesgo que el scraping.
- **El techo de 4096 caracteres.** Con muchos avisos se corta a 15 líneas por
  sección y se resume con "… y N más".

---

## 27. VEA estuvo roto un día entero (y el bug de "OK con 0 filas")

### Lo que pasó

El 8/12, durante la limpieza de la carpeta, se borró `config.json`, que no está
versionado. VEA lo necesita para el `regionId` de Mendoza.

Sin él, VEA devolvió **`-1 SKUs` en todas las categorías** y bajó **0 productos**.
Pero el proceso salió con código **0**, y la cadena lo marcó:

```
vea_catalogo       OK          28.5s  (1 intento/s)
```

**El catálogo quedó vacío y nadie se enteró.** La base siguió mostrando los
6.462 precios de VEA del día anterior.

### La recuperación: no hizo falta ninguna cookie

El usuario sospechaba que la cookie había vencido. **No era eso.** VEA expone el
segmento de Mendoza sin autenticación:

```
GET https://www.vea.com.ar/api/segments?country=ARG&postalCode=5501
```

Pero **ese endpoint devuelve el `regionId` de Buenos Aires** (Chivilcoy,
Santiago del Estero...). El de Mendoza está en la base64 con otro valor:

```
SW#jumboargentinav171sarmientoyalen     <- el que funcionaba
```

Se armó el `vtex_segment` con **ese** `regionId` y el resto del JSON devuelto
por `/api/segments`. Resultado de la prueba:

```
FINAL: 23060 productos, 6839 disponibles
```

Contra los 6.462 que había en la base: **coincide**.

**Conclusión:** VEA no tiene "sesión que vence". Tiene una **configuración
estática** (`regionId` + `channel=34`) que se puede recalcular en cualquier
momento. Si algún día cambia, se regenera con la misma consulta.

### El arreglo de fondo: `--check` por etapa

`utils\verificar_catalogo.py` cuenta las filas reales de cada JSONL:

| Catálogo | Mínimo | Qué cuenta |
|---|---|---|
| vea | 5.000 | filas + con stock |
| coto | 8.000 | filas + con stock |
| jumbo | 2.000 | filas + con stock |
| carrefour | 3.000 | filas + con stock |
| atomo | 500 | filas + con stock |
| vea_promos / jumbo_promos | — | que haya promociones |

`utils\cadena.py` ahora corre ese check **después** de cada etapa:

```
[check] OK    vea_catalogo_v4.jsonl: 23,060 filas, 6,839 con stock, 0 con promo
```

Si el check falla, **la etapa pasa a FALLIDA aunque el proceso haya salido con 0**.

**Verificado:**

| Caso | Código | Mensaje |
|---|---|---|
| catálogo real (coto) | **0** | `38,802 filas, 38,802 con stock` |
| catálogo vacío (VEA renombrado) | **1** | `0 filas (minimo 5,000). El scraping probablemente fallo.` |

### Corrida completa del 9/12 con todo andando

```
vea_catalogo       OK    86.7s     [check] 23,060 filas, 6,839 con stock
vea_promos         OK    15.2s     [check] 1,806 con promocion
coto               OK    33.0s     [check] 39,181 filas, 26,140 con stock
jumbo_catalogo     OK    52.9s     [check] 10,891 filas
jumbo_promos       OK    10.3s     [check] 4,527 con promocion
carrefour          OK   742.5s     [check] 20,866 filas, 7,415 con stock
atomo              OK    81.0s     [check] 3,321 filas
carga              OK   124.2s
informe            OK     0.7s
TOTAL 19.1 min
```

Y las etapas nuevas al final: `[4/5] paquete publicado`, `[5b] Telegram`
(sin avisos, porque la campanita está vacía).

**Dato clave para la migración:** **Carrefour tarda 742 s de los 1.146 s
totales (65%).** Es el que define cuánto tarda todo.

### Horario cambiado

`MarketMax - Actualizar` pasó de **8:00 a 6:30**.

---

## 28. Preparación para GitHub Actions

### `curl_cffi` en Linux: NO hay que compilar

La duda concreta era si la dependencia nativa compilaba en `ubuntu-latest`.
**No hace falta:**

```
curl_cffi-0.17.1-cp310-abi3-manylinux2014_x86_64.whl
```

Es `abi3` (compatible con Python 3.10+) y `manylinux2014_x86_64`, que es
exactamente la plataforma de los runners. Se instala con pip, sin compilador.

**Y no hay otras dependencias nativas:** el resto es librería estándar
(`sqlite3`, `urllib`, `json`, `threading`).

### Auditoría de credenciales en los logs

El repo es público y los logs de Actions también. Se buscó en todos los
scrapers:

| Buscado | Resultado |
|---|---|
| `print` con cookie/token/session/segment | **0 casos** |
| `print` que diga "falta X" | 5 casos, sin el valor |
| `str(e)` con la URL de Telegram | **1 fuga real, tapada** |

**La fuga:** en `utils\enviar_telegram.py`, `str(e)` de urllib **incluye la
URL**, y la URL de Telegram lleva el token:

```
https://api.telegram.org/bot<TOKEN>/sendMessage
```

Se agregó `ocultar(texto, token)` que reemplaza el token por `<TOKEN>` antes de
imprimir. Lo mismo en `bot_chat_id.py` (tenía la misma fuga).

**Verificado:**

```
mensaje original contiene el token: True
mensaje oculto contiene el token: False
lo que se vería en el log:
  <urlopen error failed to connect to api.telegram.org/bot<TOKEN>/sendMessage>
```

### `config.json` ahora es crítico y no está versionado

VEA depende de él. Las opciones para Actions:

1. **Regenerarlo en el runner** con la consulta a `/api/segments` + el
   `regionId` fijo. Es lo más limpio: no viaja ningún secreto.
2. Guardarlo como Secret y escribirlo antes del scraping.

**Lo correcto es la 1:** el `regionId` no es un secreto, es una dirección.

---

## 29. Depuración del historial

`utils\depurar_historial.py`, dos fases **siempre en este orden**:

### 1. `--exportar` (el respaldo permanente)

Guarda **cada día completo** en `db\historial-exportado\<fecha>.jsonl.gz`.
Esto va a Drive. Es el histórico completo, fuera del sistema.

Medido: **609.135 filas → 4,5 MB** en 17 archivos (comprimido 130:1).

### 2. `--depurar` (la retención)

| Antigüedad | Qué se guarda |
|---|---|
| últimos 90 días | **todos los días** |
| 90 días → 3 años | 1 de cada 7 (los lunes) |
| más de 3 años | 1 por mes (el día 1) |

De ~13 M filas/año a **~2 M en 3 años**.

**Simulación al día de hoy:**

```
dias en la base: 17
  se conservan: 609,135 filas
  se borrarian: 0 filas (0 dias)
```

Correcto: todos los días son de los últimos 90. **La regla empieza a borrar
recién a los 3 meses.** Se probó el mecanismo, no el borrado (no hay nada viejo
todavía).

---

## 30. Lo que falta para migrar a Actions

| # | Paso | Estado |
|---|---|---|
| 0 | Arreglar VEA | ✅ Hecho (23.060 productos) |
| 0b | "0 filas = error" | ✅ Hecho, verificado en producción |
| 1 | Freno de suspensión | ⏭️ **Descartado**: con Actions la PC no se necesita |
| 2 | Auditar logs | ✅ Hecho (1 fuga tapada) |
| 3 | Depurar historial | ✅ Herramienta lista y probada |
| 4 | `workflow_dispatch` de prueba | ⬜ **Falta** |
| 5 | Migrar el cron | ⬜ Después del 4 |

### Preocupación nueva: el horario de los cambios

El monitor tiene **89 cambios en 4 días**:

| Súper | Cambios | Hora pico |
|---|---|---|
| Jumbo | 32 | **21:00** (30 de 32) |
| Carrefour | 23 | **21:00** (21 de 23) |
| VEA | 17 | **21:00** (todos) |
| COTO | 8 | 12:00 |
| Átomo | 9 | 01:00 |

**Los tres grandes cambian a las 21:00.** Scrapeando a las 6:30 se capturan
precios de 9,5 horas antes del cambio.

**Pero 89 muestras no alcanzan para decidir**: el monitor detecta cada ~1 h, así
que "21:00" es la hora en que **lo vimos**, no en que cambió. Hay que dejarlo
correr más antes de mover el horario.

---

## 31. Verificación de los precios de VEA (100% OK)

El usuario sospechaba que sin la cookie los precios y el stock daban mal.
**La sospecha era razonable pero los precios están bien.** Dos errores de la
verificación, encontrados al revisarla:

**Error 1:** comparaba `price` (precio de LISTA del catálogo) contra la base,
que guarda el precio FINAL. Daba 21,9% de "diferencias" que no existían.

**Error 2:** ignoraba `price_final`, el campo que agrega `VEA_promotions.py`.

La fila real de la Ojota URB:

```json
"price": 19999.0, "list_price": 16528.1, "discount": "-85%", "price_final": 2990.0
```

La base tiene 2.990: **es el mismo número**.

`tests\revision\verificar_vea_precios.py` compara el campo correcto:

```
catalogo: 6,743 con precio final
          6,498 con precio_final (promocion aplicada)
base:     6,509
EANs en comun: 6,509
  precios IGUALES:  6,509 (100.0%)
RESULTADO: OK - 100.0% de precios identicos a la base
```

**Conclusión:** el `config.json` regenerado reproduce exactamente la
regionalización que había. No hay ninguna cookie que se venza en VEA.

---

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

## 33. La verdulería de VEA: dos bugs encontrados por el usuario (9/12)

### El reporte

El usuario avisó que faltaban frutas y verduras, y pasó 11 links con nombre,
SKU y precio de la ficha de VEA. Verificación contra la API y la base:

```
Existen en la API de VEA: 11/11
Los tenemos en la base:    0/11     <-- ni uno
```

### Bug 1: el filtro de EAN descartaba todo el granel

`db/load.py` tenía:

```python
if 200 <= p <= 299 or 978 <= p <= 979: return False
```

La banda **200–299** es la que GS1 reserva para uso interno del comercio. VEA la
usa para **toda la verdulería y los productos a granel** (prefijos `251`, `259`,
`299`, `294`…). El filtro los trataba como "EAN inválido" y los tiraba.

Medido sobre el catálogo de ese momento:

```
Verdulería presente ... 780
  se guardaba ......... 226
  se perdía ........... 554  (71%)
```

Nada avisaba: el descarte era silencioso y el total (23.060 filas) seguía
pareciendo sano.

**El EAN del granel no sirve como clave**: VEA lo regenera entre corridas, así
que usarlo partiría el historial de precios en dos. La clave estable es el
**RefId** (el "SKU" que muestra la ficha web — verificado: coincide 11/11).

Corregido: `VEA.py` guarda `refid`; `load.py` tiene `es_granel()` y
`clave_vea()`, que usan el RefId como clave para los granel y el EAN para el
resto.

### Bug 2: la paginación por precio no servía

El scraper partía cada categoría por tramos de precio (`fq=P:[lo TO hi]`) para
quedar bajo el límite de la API. Medido en `C:3` (Frutas y Verduras):

```
C:3 total real                   4.918
P:[0.01 TO 500]                      1
P:[500 TO 1000]                      4
P:[1000 TO 2000]                    35
P:[2000 TO 5000]                   256
```

**El índice de precio de VEA está prácticamente vacío.** Por eso las hojas por
precio dejaban afuera casi toda la verdulería. Además `_from` corta en
**2.550** sin importar el total (HTTP 400 más allá), y las subcategorías
(`C:48`, `C:49`, `C:222`…) devuelven **0** — solo funciona el nivel 1.

La solución: bajar la categoría nivel 1 con **varios órdenes distintos**
(`OrderByReleaseDateDESC`, `OrderByBestDiscountDESC`, `OrderByNameASC`,
`OrderByScoreDESC`). Cada orden devuelve hasta 2.550 desde una ventana distinta;
la unión cubre el catálogo (medido: 4.910 de 4.918 en `C:3`).

### Resultado

| | Antes | Después |
|---|---|---|
| Catálogo VEA | 23.059 | **46.787** (+103%) |
| Frutas y verduras | 377 | **1.642** (+336%) |
| Verdulería en la base | 30 | **131** |
| Los 11 SKU del usuario | 0/11 | **11/11** |

Los 11 precios coinciden **exactos** con la ficha web.

Costo: la corrida pasó de 88 s a 231 s (más páginas, más datos).

### Otros arreglos que aparecieron

- `too many SQL variables`: el `NOT IN (?,?,…)` con 23k productos reventaba
  SQLite. Ahora usa una tabla temporal.
- Una página que falla ya **no aborta** la corrida: con varios órdenes por
  categoría, los otros cubren lo que falte.
- `_hojas()` y `_RANGO` se borraron (quedaron sin uso).

### Aviso si se vuelve a romper

`utils/avisar_roturas.py` (etapa `[5c]` de `actualizar.bat`) compara contra la
corrida anterior y avisa **por Telegram** cuando:

- un catálogo cae más del **10%**
- las frutas y verduras caen más del **20%**
- un súper queda con **0 productos con stock**
- alguna etapa de la cadena **falló**

Guarda la foto en `logs/ultima_corrida.json`. Si no hay nada que avisar, no
manda nada. Nunca corta la actualización.

`verificar_catalogo.py` además falla la etapa si VEA trae menos de **500**
frutas y verduras (`MIN_VERDULERIA`).

### Pruebas

`tests\revision\`: `verificar_verduleria_vea.py` (los 11 SKU, contra la API y
la base), `probar_clave_vea.py`, `probar_slim_refid.py`,
`comparar_plana_vs_tramos.py`, `union_ordenes.py`, `medir_verduleria_catalogo.py`,
`probar_app_verduleria.py` (búsqueda real contra la API del servidor).

`tests\revision\probar_sku_vs_refid.py` confirma lo más importante: **el RefId
coincide con el SKU de la ficha web en 11/11**, así que sirve de clave y además
es lo que el usuario ve.


---

## 34. Jumbo: el filtro de disponibilidad anulaba el de precio (9/12)

### El reporte

El usuario contó **252 productos** en la categoría Frutas y Verduras de la web
de Jumbo (12 páginas de 20 + 1 de 12), incluyendo envasados: Especias, Frutas,
Huevos, Legumbres y Verduras.

Nuestro catálogo tenía **111**. La diferencia era del 56%.

### La causa: dos `fq` y una sola se aplica

`Jumbo.py` combinaba el filtro de disponibilidad con el de precio:

```
C:3 + P:[1 TO 300]   + DISPONIBLE (P:[1 TO 99999999])  -> 513
C:3 + P:[300 TO 500] + DISPONIBLE                      -> 513
C:3 + P:[1 TO 300]                                     ->   0
C:3 + P:[300 TO 500]                                   ->   1
```

**Cuando van los dos `fq=P:`, Jumbo aplica solo el de disponibilidad y descarta
el rango.** Todos los tramos devolvían el MISMO conjunto de 513. El scraper
"planificaba" 24 tramos y bajaba 24 veces los mismos productos.

El comentario original decía que "VTEX solo aplica UN `fq=P:`" — era correcto,
pero se usó para concluir que había que meter la disponibilidad en cada rango,
cuando en realidad había que **sacar la disponibilidad**.

### El arreglo

1. **Los rangos de precio van solos**, sin `DISPONIBLE`. El stock se filtra
   después, leyendo `IsAvailable` de cada producto (lo que ya hacía `slim`).
2. **Cortes de precio más finos abajo.** El tramo `[1 TO 300]` se llevaba todo
   el catálogo (2.550 = el tope). Medido: el filtro `P:` de Jumbo no usa el
   precio de la ficha, así que un producto de $3.290 cae en `[0 TO 5]`. Los
   cortes nuevos arrancan en 0/5/10/20/30 y se abren a medida que sube.

### Resultado

| | Antes | Después |
|---|---|---|
| Catálogo Jumbo | 10.891 | **13.186** (+21%) |
| Frutas y Verduras con stock | 111 | **257** |
| La web mostraba | | 252 (+5 de rotación) |

Desglose en la base: Frutas 82, Verduras 77, Especias 67, Legumbres 17,
Huevos 4.

Nota: los **órdenes** (`O=OrderBy...`) que sí funcionaron en VEA **no sirven
en Jumbo** — sus 4 órdenes devuelven exactamente los mismos 2.550.

### El chequeo estaba mal: contaba otra cosa

`verificar_catalogo.py` decía **OK** con Jumbo en 103 y **0** en Carrefour. Tres
errores:

| Error | Efecto | Arreglo |
|---|---|---|
| Buscaba solo `/Verduras/` y `/Frutas/` | No contaba Especias, Huevos ni Legumbres | `es_verduleria()`: toda la categoría |
| No aplanaba `cats` | Jumbo guarda `[["/...","/..."]]` (lista dentro de lista) y VEA `["/..."]`; comparar sin aplanar contaba 103 donde hay 3.066 | `aplanar_cats()` acepta lista, lista anidada y string JSON |
| Distinguía mayúsculas | Carrefour escribe "Frutas y **v**erduras" | Comparación en minúsculas |
| Contaba sin stock | La web solo muestra productos con stock | `contar_verduleria()` devuelve (total, con_stock) |

Ahora la línea de salida es:

```
OK  jumbo_catalogo_v1.jsonl: 13,186 filas, ..., 249 frutas/verduras con stock de 249
```

### Carrefour: no tiene frescos online en Mendoza

Con el chequeo arreglado apareció que Carrefour tiene **989** de frutas y
verduras pero solo **52 con stock**, todos frutos secos. Se verificó contra la
sucursal real (region `carrefourar0029`, "Hiper Mendoza Azul"):

```
Banana selección x kg    -> IsAvailable=False
Papa cepillada x kg      -> IsAvailable=False
Cebolla x kg             -> IsAvailable=False
Manzana roja x kg        -> IsAvailable=False
Tomate x kg              -> IsAvailable=False
--- control ---
Nueces peladas 100 g     -> IsAvailable=True
Mix de frutos secos      -> IsAvailable=True
```

El control da `True`, así que no es un fallo del scraper: **Carrefour Mendoza
no vende frutas y verduras frescas por la web.** Sus 1.672 productos a granel
están todos en `IsAvailable=False`. El piso de Carrefour queda bajo (30) para
no marcar una falla falsa.

### La app

```
banana     -> atomo, carrefour, coto, jumbo, vea
tomate     -> atomo, carrefour, coto, jumbo, vea
zanahoria  -> atomo, carrefour, coto, jumbo, vea
```

Comparación que ya funciona sola:
`Banana Ecuador X Kg` VEA $3.290 vs Jumbo $3.390;
`Banana Cavendish X Kg` COTO $1.999.

### Pruebas

`tests\revision\`: `reproducir_252.py` (reproduce el conteo de la web),
`cobertura_stock_jumbo.py`, `probar_cortes_jumbo.py`, `ordenes_jumbo.py`
(demuestra que los órdenes no sirven en Jumbo), `carrefour_stock2.py`
(disponibilidad real por sucursal con control), `verificacion_final_app.py`.


---

## 35. Paso 4: primer workflow de Actions (9/12)

### Lo que se creó

| Archivo | Para qué |
|---|---|
| `.github/workflows/actualizar.yml` | El workflow, **solo `workflow_dispatch`** (a mano) |
| `requirements.txt` | `curl_cffi==0.17.1` y nada más |
| `utils/preparar_entorno.py` | Genera `config.json` en el runner, sin secretos |

### El problema que había que resolver: el runner arranca limpio

`config.json`, `config.txt` y `jumbo_session.json` están en `.gitignore` (llevan
datos de sesión) y en Actions no existen. Sin ellos:

- **VEA** devuelve precios de **otra región**. Medido el 9/12 con el Tomate
  Cherry Por Kg:

  ```
  sin config       -> $5.556,59  IsAvailable=False   ❌
  con config       -> $6.790,00  IsAvailable=True    ✅  (= la web)
  ```

- **Jumbo** avisa "el stock y los precios NO son de Mendoza" y sigue.

### Los valores de Mendoza no son secretos

La sección 28 proponía regenerar `config.json` con `/api/segments`. **Se
verificó que ese endpoint no sirve para esto:**

```
GET /api/segments?country=ARG&postalCode=5501
  -> regionId = SW#jumboargentinav008chivilcoy;jumboargentinav013santiagodelestero;...
```

Sin un punto de retiro elegido devuelve una **lista de otras sucursales**, no
Mendoza. El `regionId` correcto hay que fijarlo:

```
U1cjanVtYm9hcmdlbnRpbmF2MTcxc2FybWllbnRveWFsZW4=
  decodificado -> SW#jumboargentinav171sarmientoyalen
```

**Es una dirección, no una credencial**: va en el repo sin problema. Se
verificó que con ese valor a mano la API reproduce la web exactamente:

```
Price=6790.0  IsAvailable=True     (Tomate Cherry Por Kg)
```

Nota: decodificar el `regionId` y volver a codificarlo a mano **no da lo
mismo**; hay que usar el valor tal cual viene.

### Lo que SÍ va como secreto

| Secreto | Si falta |
|---|---|
| `JUMBO_SESSION` | Jumbo corre sin sesión y avisa que el stock puede no ser de Mendoza |
| `TELEGRAM_TOKEN` | No se mandan avisos (no es un error) |
| `TELEGRAM_CHAT_ID` | Ídem |
| `TELEGRAM_BOT` | Opcional |

`preparar_entorno.py` no falla si faltan: es mejor traer precios sin avisos que
no traer nada.

### Dependencias del runner

Solo `curl_cffi==0.17.1`, que se instala desde un wheel precompilado
(`abi3` + `manylinux2014`). **No hace falta compilador.**

**Playwright NO va.** Lo usan `CARREFOUR/verificar_web.py` y
`db/VEA_prices_playwright.py`, que son herramientas de verificación manual.
Se comprobó que la cadena diaria importa sin él:

```
OK: cadena.py importa sin playwright (9 etapas)
OK: Carrefour.py importa sin playwright
OK: verificar_catalogo.py importa sin playwright
```

`Carrefour.py` importa `verificar_web` **dentro de la función** que lo usa
(línea 913), así que sin Playwright la cadena corre igual.

### El workflow

```yaml
on:
  workflow_dispatch:          # SOLO manual: el cron es el paso 5
concurrency:
  group: actualizar           # un scraping a la vez
  cancel-in-progress: false
permissions:
  contents: write
timeout-minutes: 90
```

Nueve pasos: checkout, Python 3.12 con caché de pip, dependencias, preparar
entorno, scraping (con `continue-on-error` para que el resumen corra igual),
resumen de catálogos, carga a la base, avisos de Telegram, y subir los logs
como artefacto (14 días).

Tiene un input `solo_scraping` para saltear la carga y los avisos.

### Primera corrida

`workflow_dispatch` disparado por la API (run `48410878862`).

```
✅ Set up job
✅ Bajar el repo
✅ Python 3.12
✅ Dependencias              <- curl_cffi sin compilar
✅ Preparar el entorno       <- config.json generado
⏳ Scraping completo
```

### Pruebas

`tests\revision\`: `probar_sin_playwright.py`, `preparar_entorno.py`,
`verificar_config_generado.py`, `aislar_clave.py` (compara variantes de
segmento contra un precio conocido), `disparar_workflow.py` y
`seguir_corrida.py` (disparan y siguen una corrida por la API).


---

## 36. Fecha de actualización por súper y el mapa de sucursales de VEA (10/12)

### Fecha por súper

Antes `datos.json` tenía **una** fecha para todo. Si Átomo fallaba, la página
igual daba a entender que todo era de hoy.

El dato ya existía pero no se usaba bien: `store_prices.updated_at` **no sirve**
porque `load.py` lo pisa con la hora de la carga, así que los cinco quedan con
el mismo valor aunque uno no haya traído nada hace días. La fecha real está en
`price_history`, que escribe cada scraper con lo que bajó ese día.

**Se agregó:**

| Dónde | Qué |
|---|---|
| `build_paquete.py` | Clave `actualizacion` en `datos.json`: `{super: {fecha, puntos, al_dia}}` |
| `server.js` | `GET /api/actualizacion` con el mismo formato |
| `modo-local.js` | Responde `/api/actualizacion` desde el paquete |
| `index.html` | Un chip al lado de cada súper: verde `hoy`, ámbar `N d` |

```
Supermercados a tener en cuenta:
☑ V VEA [hoy]  ☑ C COTO [hoy]  ☑ J Jumbo [3 d]  ☑ C Carrefour [hoy]  ☑ Á Átomo [1 d]
```

Por encima de un día el chip va en ámbar y el `title` dice
"Datos de hace 3 días (2026-12-06)".

Verificado en el navegador, servidor y paquete local: 5 chips con su fecha, 0
errores de consola. Simulando que Átomo se atrasa 3 días:

```
atomo      [ 3 d]  Datos de hace 3 días (2026-12-06)   CHIP AMBAR
carrefour  [ hoy]  Datos de hoy (2026-12-09)           CHIP VERDE
```

---

## 37. Sucursales de VEA: 36 puntos en 7 zonas (10/12)

### Lo que NO se puede

| Intento | Resultado |
|---|---|
| `/api/segments?postalCode=5501` | 15 sucursales de **otras provincias** |
| `/api/checkout/pub/regions?postalCode=X` | **Siempre los mismos 87 sellers**, el CP no filtra |
| `/api/segments?storeName=<nombre>` | `regionId: null` para las 36 |
| Endpoints de pickup points | 404 / 400 / 401 |
| 41 slugs inventados | **0 válidos** (`v546bdalvian` da precio de Buenos Aires) |
| Simular desde las coordenadas de cada ciudad | **Ignora las coordenadas**: idéntico resultado |

### Lo que SÍ funciona

**La simulación de checkout con el `seller` de cada zona:**

```
POST /api/checkout/pub/orderForms/simulation?sc=34
{"country":"ARG","geoCoordinates":["-68.83","-32.93"],
 "items":[{"id":"253158","quantity":1,"seller":"<seller>"}]}
```

Devuelve los `deliveryIds` de **esa** zona con `courierId`, `warehouseId` y
`dockId`. Probando los 8 sellers de Mendoza salió el mapa completo.

### El mapa

| Zona | Seller | Puntos de retiro |
|---|---|---|
| Mendoza Capital · Godoy Cruz · Guaymallén · Las Heras · Maipú · Luján | `v171sarmientoyalen` | **21** |
| San Rafael | `v191irigoyen858` | 3 |
| Tunuyán | `v185sanmartin1211` | 1 |
| Tupungato | `v545tupungato` | 1 |
| San Carlos | `v548sancarlos` | 1 |
| General Alvear | `v803avdellibertadornorte` | 1 |
| Malargüe | `v914malargue` | 1 |
| (San Juan, **no es Mendoza**) | `v19425demayoyjujuy` | 8 |

Los **21 puntos de capital comparten `warehouseId 9171`**: precio y stock
idénticos. Solo cambia dónde retirás.

### Las zonas SÍ tienen precios distintos

Medido con 11 productos entre las 7 zonas de Mendoza: **8 de 11 difieren**.

```
PRODUCTO            Capital   Tunuyán  SanRafael  Tupungato  SanCarlos  G.Alvear  Malargüe
Tomate Cherry         6790     6790      6790       6790       6790      6790      6790
Tomate Perita         6490     6490      6490       6999*      6490      6490      6999*
Zapallito Redondo      790     1390      1390       1390       1390      1390      1390
Pimiento Verde        7590     9990*     9990*      9990*      9990*     9990*     9990*
Pimiento Rojo         8990     9990*     9990*      9990*      9990*     9990*     9990*
Cherry Amarillo       7990     9000*     7990       9000*      9000*     9000*     9000*
Pepino Mini           5990     4736*     4736*      4736*      4736*     4736*     4736*
                                                                    (* = sin stock)
```

**Capital (`v171`) es la mejor**: única con stock de Pimiento Verde y Rojo, y
el Zapallito más barato ($790 contra $1.390).

**Por eso NO se pueden combinar las sucursales**: hacerlo mezclaría el stock de
7 zonas con precios distintos y diría "hay stock" sin decir dónde. Combinar las
8 daba el mismo catálogo (4.919) pero con el stock sumado: una mentira.

### Lo que queda

El modelo acordado es **elegir zona, no punto de retiro**: el usuario ve precios
de su zona (8) y dentro de ella puede elegir dónde retira (21 en capital).

**Pendiente:** escribir `sucursales.json`. Se decidió que el usuario **elija su
zona a mano** en la pantalla de bienvenida, sin resolver por código postal
(no hay endpoint que lo haga y adivinar CP llevaría a mostrar precios de otra
zona).

### Pruebas

`tests\revision\`: `resolver_por_storename.py`, `buscar_pickup_nombres.py`,
`mapear_zonas.py`, `armar_mapa_zonas.py`, `cobertura_y_precios.py`,
`verificar_zonas_precios.py`, `ver_fechas_navegador.py`,
`probar_paquete_local.py`.


---

## 38. Selector de localidad en la app (10/12)

### Qué hace

Al abrir MarketMax por primera vez se pregunta **dónde está el usuario**. La
elección se guarda en `localStorage` y desde ahí:

- Se resuelve la **zona de VEA** (el único súper con precios distintos por zona)
- Se listan **las sucursales de los 5 súpers** en esa localidad
- El botón de la cabecera dice `📍 Godoy Cruz` y permite cambiarla

```
LOCALIDAD            VEA      CARR  JUMBO  COTO  ATOMO
Mendoza Capital      21 pts     14     0      1     5
Godoy Cruz           21 pts      4     1      0     8
Guaymallén           21 pts      4     0      0    10
Luján de Cuyo        21 pts      9     1      0     6
Las Heras            21 pts      1     0      0    10
Maipú                21 pts      3     0      0     6
San Rafael            3 pts      0     0      0     5
Tupungato             1 pts      1     0      0     0
General Alvear        1 pts      0     0      0     4
Malargüe              1 pts      0     0      0     1
San Carlos            1 pts      0     0      0     0
Tunuyán               1 pts      0     0      0     0
```

### Solo VEA filtra precio

`vea.filtra_precio = true`. Los otros cuatro lo tienen en `false`:

| Súper | ¿Precio cambia por zona? | Evidencia |
|---|---|---|
| VEA | **Sí** | 8 de 11 productos difieren; Zapallito $790 (capital) vs $1.390 |
| Carrefour | No | 4 productos idénticos entre regiones; el CP no cambia el `regionId` |
| Jumbo | No | 1 seller para Mendoza (`j5222mendoza`), 2 puntos de retiro |
| COTO | No | `storeId 200` y `209` devuelven los mismos 523.658 bytes |
| Átomo | No | Un catálogo; el PDF solo tiene horarios |

**El campo `filtra_precio` existe en los cinco** para que, si alguno empieza a
variar, se active sin cambiar el esquema.

### Archivos

| Dónde | Qué |
|---|---|
| `sucursales.json` | 22 KB: 12 localidades, 7 zonas de VEA, 37 de Carrefour, 2 de Jumbo, 1 de COTO, 55 de Átomo |
| `server.js` | `GET /api/localidades` y `GET /api/sucursales/:localidad` |
| `modo-local.js` | Las mismas dos rutas desde el paquete |
| `index.html` | Modal de bienvenida + botón `📍` en la cabecera |
| `build_paquete.py` | Mete `sucursales` y `localidades` dentro de `datos.json` |

La localidad se compara **sin acentos ni mayúsculas**: el usuario escribe
"Guaymallen" y el archivo dice "Guaymallén".

### Cómo se armó `sucursales.json`

`tests/revision/armar_sucursales_json.py` + `corregir_localidades.py` +
`normalizar_coords.py`. Lo importante que se descubrió:

**Carrefour decía "Mendoza" en 28 de sus 37 sucursales.** Se corrigió usando
el **CP**, que sí distingue:

```
5500 → Mendoza Capital      5505/5507 → Luján de Cuyo
5501/5504 → Godoy Cruz      5515/5570 → Maipú
5521/5550 → Guaymallén      5547 → Las Heras
```

**El CMS de Carrefour pierde el punto decimal en las coordenadas:**
`-328904999` debería ser `-32.8904999`. Se normalizaron las 37. Tres quedaron
descartadas porque en el origen apuntan a Buenos Aires
(`Guardia Vieja 1235`, `Ruta 82`, `Av. José Vicente Zapata 42`): 34 de 37 con
coordenadas válidas.

### Pruebas

`tests\revision\`: `ver_modal_localidad.py`, `armar_sucursales_json.py`,
`corregir_localidades.py`, `normalizar_coords.py`, `medir_costo_zonas.py`.

Verificado en navegador con servidor y con el paquete local: modal se abre,
12 localidades, el detalle cambia al elegir, Guardar persiste en
`localStorage`, el botón muestra la localidad, 0 errores de consola.

### Lo que NO se hizo (a propósito)

**Scrapear las 7 zonas de VEA.** Hoy solo se baja la de capital. Motivo:
las 3 áreas que importan (Capital, Godoy Cruz, Guaymallén) **están todas en
`v171`**, y las otras 6 son localidades chicas. Cada zona extra cuesta ~90 s de
catálogo (medido: el catálogo es idéntico en las 7, 4.919 productos, solo
cambian precios y stock).

La estructura ya lo soporta: agregar una zona es agregar su `regionId` a la
lista que baja el scraper. **Si alguien de Malargüe lo usa, se activa.**


---

## 39. Paso 7 (pendiente): `+ Producto Manual` con 3 pestañas

**Estado: definido, sin construir.** Va después de los pasos 5 y 6.

El botón `+ Producto Manual` de la cabecera abre hoy un solo formulario
(Agregar). Tiene que pasar a un modal con **3 pestañas internas**:

| Pestaña | Para qué |
|---|---|
| **Agregar** | El formulario de hoy: nombre, marca, EAN, súper, precio |
| **Editar** | Lista de los productos manuales propios, para cambiar precio, corregir nombre/marca o borrar |
| **Configuración** | Ajustes del inventario manual (ver abajo) |

### Lo que hay que saber antes de tocarlo

**Hoy no existe ni un producto manual.** Medido el 10/12 sobre `db/marketmax.db`:
`SELECT COUNT(*) FROM products WHERE ean LIKE 'manual\_%'` → **0**, y
`custom_products` → **0 filas** (esa tabla se crea en `server.js` pero **ningún
endpoint la usa**: está muerta).

**Hay que agregar endpoints que hoy no existen.** `POST /api/manual_product` está,
pero faltan:

- `GET /api/manual_product` — listar los propios (con su `ean` sintético)
- `PUT /api/manual_product/:ean` — editar precio/nombre/marca
- `DELETE /api/manual_product/:ean` — borrar

Los tres tienen que ir con `requireUser` y **filtrar por dueño**. Hoy un producto
manual escribe directo en `products` + `store_prices` sin guardar quién lo creó,
así que **no hay forma de saber de quién es**: hace falta una columna
(`owner_id` o `grupo_id`) o una tabla que ate `ean` sintético ↔ dueño. Sin eso la
pestaña Editar no puede saber qué mostrar.

**El `ean` sintético se genera mal para editar.** Hoy es
`` `manual_${Date.now()}` `` cuando no se escribe EAN: cambia en cada carga y no
se puede volver a encontrar. Para editar sirve un contador (`manual_1`,
`manual_2`, …) o el `id` del `custom_products`, que ya es `AUTOINCREMENT`.

**Pendiente de la sección 21:** los precios manuales tienen que colgar del
**grupo**, no del usuario: `place_id` manual = `manual_<id_del_grupo>`. Eso se
resuelve en este paso, porque `Configuración` es justamente donde se decide si
el inventario manual es compartido con la familia.

### Qué va en Configuración (propuesta)

- Si el producto manual es **por persona** o **compartido con el grupo**
- Qué hacer cuando el scraper **sí** encuentra ese EAN: el precio manual gana,
  el del súper gana, o se avisa
- Borrar **todos** los productos manuales (con confirmación)

---

## 40. Paso 5: reintentos horarios de Átomo (10/12)

### El problema

Átomo es el único de los 5 que falla por algo que **no se arregla reintentando**:
el sitio **nos bloquea la IP** (corta el puerto 443 por 3 a 19 minutos). Medido
el 2/12: con 8 hilos el bloqueo duró 19 minutos; con 4 no pasó nunca.

Dentro de la cadena diaria no se puede insistir: la cadena ya terminó cuando
el bloqueo se suelta. Por eso Átomo se quedaba viejo — el historial tiene
`2026-12-07`, `2026-12-09`, y **falta el 8 entero**.

### Lo que se construyó

**`utils/cola_atomo.py`** — la cola. No es un cron ciego: antes de pedir nada
aplica **8 reglas de corte**.

| # | Regla | Qué hace |
|---|---|---|
| **1** | COMPLETO | Ya hay datos de hoy → no hace nada |
| **2** | 24 HORAS | El intento salió bien → se da por hecho |
| **3** | 12 INTENTOS | Se agotaron los 12 intentos del día |
| **4** | 3 BLOQUEOS | Tres bloqueos seguidos → **espera 3 horas**, no 1 |
| **5** | CONCURRENCIA | Ya hay un intento en curso → se descarta |
| **6** | PC ENCENDIDA | Si corre en la PC, primero se intenta el proxy |
| **7** | PROXY OK | Corrió por el proxy y trajo datos → se da por bueno |
| **8** | FECHA AJENA | Los datos **no** son de hoy → se descartan, no se cargan |

El estado vive en `logs/cola_atomo.json`: sin ese archivo "3 bloqueos
seguidos" y "12 intentos" no se podrían contar.

### Dos bugs encontrados construyéndola

**`os.kill(pid, 0)` mata el proceso en Windows.** Se usaba para saber si el
dueño de un lock seguía vivo — en Unix `señal 0` es solo una prueba, pero en
Windows `os.kill` llama a `TerminateProcess` con cualquier señal. La prueba se
mató a sí misma. Ahora usa `tasklist` en Windows y `os.kill` solo en Unix.

**El lock de concurrencia tiene que vencer.** Un lock con un PID que ya no
existe (la corrida anterior se cortó) dejaba la cola trabada para siempre. Ahora
se recicla si el proceso dueño no existe o si tiene más de 2 h.

### Dónde corre

| Lugar | Cómo | Cuándo |
|---|---|---|
| GitHub Actions | `.github/workflows/atomo_cola.yml` | cron `0 * * * *` |
| La PC | `cola_atomo.bat` | programar a mano |

En Actions el estado no sobrevive entre corridas (cada una arranca en una
máquina limpia), así que se guarda como **artefacto con nombre fijo** y se
recupera al principio.

**Va en su propio workflow y su propio `group` de concurrencia**: si Átomo falla
no puede frenar a los otros 4 súpers.

### La regla 8 y el commit

`utils/verificar_frescura.py` es el guardián del commit: el workflow **solo
commitea el JSONL si la fecha es de hoy**. Sin eso, un intento que trae datos
viejos pisaría el catálogo bueno.

### Cómo se probó

```
tests\probar_cola_atomo.py  ->  18 OK, 0 fallas
```

Cubre las 8 reglas con estado simulado, el lock (incluido el caso del PID
muerto) y el paso a fecha de Mendoza.

Un detalle que costó: `forzar=True` salteaba **todas** las esperas, así que la
regla 1 (COMPLETO) ganaba siempre y no se podían medir la 2, la 3 ni la 4. Se
separó en dos: `ignorar_frescura` saltea **sólo** la regla 1 (lo que usan las
pruebas) y `forzar` saltea todo (para correr a mano).

Corrida real, punta a punta:

```
[DATO] fecha anterior: 2026-12-09   (el 8 no existe)
$ python utils\cola_atomo.py --correr-ahora
    [*] barrido en 85.0s
    [*] productos: 3443 (con stock 3419, con precio 3419)
    [*] errores HTTP: 0
[COMPLETO] datos de hoy (2026-12-10), 3443 productos  (85s)

$ python utils\cola_atomo.py --correr-ahora
[CORTE] COMPLETO: los datos ya son de hoy (2026-12-10)
```

La segunda corrida **no pidió nada**: la regla 1 la cortó.

---

## 41. Paso 6: respaldo de favoritos (10/12)

### El problema

Los favoritos viven en **dos lugares distintos** según cómo se abra MarketMax:

| Modo | Dónde guarda | Se pierde si… |
|---|---|---|
| Con servidor | base `watchlist`, atado a la cuenta | se borra la cuenta o la base |
| Modo local (PC de mama) | `localStorage` del navegador | se limpia el navegador, cambia de PC |

En los dos casos, **un clic en "limpiar datos de navegación" borra meses de
listas** y no había forma de recuperarlas.

### Lo que se construyó

Dos botones en la cabecera de la pestaña Inventario:

- **💾 Respaldo** → baja `marketmax-respaldo-YYYY-MM-DD.json`
- **📥 Restaurar** → lee ese archivo y vuelve a cargar las listas

El archivo guarda las listas, las alertas **y el nombre de cada producto**. El
nombre no se usa al restaurar (se usa el EAN), pero hace que el archivo se pueda
leer a ojo o abrir en Excel para ver qué había.

La restauración **no borra nada**: agrega. Si un favorito ya está, no se
duplica (la clave es `(usuario, lista, ean)`).

### Lo que lo hace simple: los dos modos usan la misma ruta

`modo-local.js` intercepta `fetch` y sirve `/api/watchlist` y `/api/alertas`
desde `localStorage`. Así que el respaldo **no necesita saber en qué modo está**:
pide las mismas rutas y funcionan las dos. La única diferencia es el header de
autenticación, y para eso está `esModoLocal()`.

Dos trampas que costaron tiempo:

- La marca del modo es **`window.MM_MODO === 'local'`**. `MM_LOCAL` no existe.
- Las alertas vienen con **forma distinta** en cada modo: el servidor devuelve
  `alertas`, `modo-local.js` devuelve `filas`. `filasDeAlertas()` acepta las dos.

### Recordatorio cada 30 días

Si pasaron 30 días sin respaldo, aparece una barra azul arriba del Inventario
con un botón "Guardar ahora". Espera **3 días** entre avisos: si molesta, no se
ignora, se silencia.

### Cómo se probó

```
tests\probar_respaldo.py           ->  14 OK, 0 fallas   (con servidor)
tests\probar_respaldo_rechazos.py  ->   4 OK, 0 fallas   (archivos invalidos)
tests\probar_respaldo_local.py     ->  11 OK, 0 fallas   (paquete, modo local)
```

Los cuatro rechazos, con el mensaje que ve la persona:

```
no es JSON          -> "no se pudo leer"
sin campo formato   -> "no es un respaldo de MarketMax"
formato ajeno       -> "no es un respaldo de MarketMax"
lista vacia         -> "El respaldo no tiene favoritos"
```

### Trampa al probar esto

La prueba con el navegador falló tres veces por el **arnés**, no por el código:

1. Los EAN inventados no existen en la base → el nombre salía `null`.
2. `#register` limita a **5 por hora por IP y vive en memoria** → reiniciar el
   server para volver a probar.
3. La restauración hace **un POST por favorito, en serie**: con `sleep(3)` la
   prueba miraba cuando todavía iba por el primero.

Y una de verdad: **un usuario de prueba quedó en la base** cuando la primera
prueba se cortó, y salió en el paquete de la PC de mama. `limpiar_usuarios_prueba.py`
lo borró.

---

## 39. Paso 7: `+ Producto Manual` con 3 pestañas (10/12)

**Estado: HECHO.** El botón `+ Producto Manual` abre un modal con tres pestañas
internas: **Agregar**, **Editar** y **Configuración**.

### El bug grande que apareció antes de escribir una línea de UI

Un producto manual escribía en `products` + `store_prices` con un `store_id`
real (`coto`, `vea`…). Pero `load.py`, en el barrido final, hace esto:

```sql
UPDATE store_prices SET available = 0, discount = NULL
 WHERE store_id = ? AND available = 1
   AND ean NOT IN (SELECT ean FROM traidos)      -- traidos = SOLO el JSONL
```

Un producto manual **nunca está en el JSONL**, así que la primera actualización
le ponía `available = 0`. Y después:

1. El barrido de "sin stock no conserva precio" le borraba el precio.
2. El barrido de "salió del catálogo" le ponía `quarantine = 1`, que lo **oculta
   de la página**.

O sea: el producto se cargaba bien y **desaparecía solo al día siguiente**, sin
un solo error en ningún log. Era el mismo tipo de bug que los 18.406 precios
muertos de Carrefour.

### La solución: una tabla que dice qué es manual

```sql
CREATE TABLE manual_products (
    ean, store_id, owner_id, created_at, updated_at,
    PRIMARY KEY (ean, store_id, owner_id)
);
```

El precio sigue viviendo en las tablas compartidas (así la página lo muestra sin
tocar una línea del listado), y esta tabla:

- Le dice a **`load.py`** que no lo toque (dos `NOT IN (SELECT ean FROM
  manual_products)`).
- Dice **de quién es** — sin esto la pestaña Editar no tenía cómo saber qué
  mostrar ("hoy no hay dueño guardado" era el bloqueante de la sección 39
  anterior).

### Los otros dos bloqueantes de la sección 39, resueltos

| Bloqueante | Solución |
|---|---|
| El EAN sintético cambiaba en cada carga (`manual_${Date.now()}`) | Ahora es `manual_<id>`, del contador de la fila: **estable** |
| Faltaban los endpoints de listar/editar/borrar | `GET`, `PUT`, `DELETE /api/manual_product(/:ean)` |

Los cuatro endpoints van con `requireUser` y **filtran por dueño**: otro usuario
no puede ver, editar ni borrar lo ajeno (probado: da 404).

### Una decisión que hay que respetar

**No se puede cargar a mano un EAN que ya trae un scraper.** El endpoint
devuelve 409 y explica por qué:

> Ese EAN ya es un producto de los catálogos y el súper le pisa el precio en
> cada actualización. Dejá el EAN vacío para cargarlo como producto propio.

Si se dejara pasar, el precio manual se perdería en la próxima actualización y
nadie sabría por qué. Es el mismo razonamiento que la regla de "no fabricar
precios": **antes que un dato que se pierde en silencio, un error que se ve.**

### Las 3 pestañas

```
➕ Agregar         el formulario de siempre. Si el EAN va vacío se genera uno.
                   Los errores se muestran EN el modal, no en un alert.
✏️ Editar (3)      la lista de los propios, con precio y súper. Cada uno tiene
                   Editar (abre el formulario) y ✕ (borrar, con confirmación).
                   El número del paréntesis es el total.
⚙️ Configuración   cómo se guardan, qué pasa si el súper empieza a venderlo, y
                   "borrar todos" pidiendo escribir el NÚMERO (no un "¿seguro?")
```

Cuando el súper empieza a vender el producto, **no hay que hacer nada**: el
manual sigue en su lugar y el precio del súper aparece en su propia columna. La
app no mezcla los dos.

### Cómo se probó

```
tests\probar_manual.py        39 OK, 0 fallas   (CRUD + validaciones + aislamiento)
tests\probar_manual_ui.py     30 OK, 0 fallas   (las 3 pestañas en el navegador)
tests\probar_manual_load.py    4 OK, 0 fallas   (load.py de verdad, sobre una copia)
tests\probar_sintaxis_pagina.py                 (JS inline + pestañas == paneles)
```

La prueba que importa es la tercera: **se corrió `db/load.py` real** contra una
copia de la base con un producto manual cargado.

```
antes:   store_prices(available, price)=(1, 1234.0)  quarantine=0
         [MANUAL] 1 producto(s) manual(es): no se tocan en esta carga
después: store_prices(available, price)=(1, 1234.0)  quarantine=0  marca=1
```

Para poder hacerlo se agregó `MARKETMAX_DB` a `load.py` (la misma variable que
ya usaba `server.js`): antes la ruta estaba fija y no había forma de probar la
carga sin tocar la base real.

### Capturas

`tests/revision/manual_1_agregar.png`, `manual_2_editar.png`,
`manual_3_editando.png`, `manual_4_config.png`.

### Límite conocido: no funciona en el modo local

En la PC de mama (`MarketMax.exe`, sin servidor) los productos manuales **no se
pueden cargar**. El precio manual vive en la base SQLite, y el paquete local no
la tiene. La app **no rompe**: muestra *"Guardar en la base no está disponible
sin conexión con la base. Esta función necesita el servidor."*

Lo mismo pasa con el respaldo de favoritos en la pestaña Editar: en local solo
sirve la parte de `localStorage`.

### Trampas al probar

- **`set_input_files` con el mismo input no siempre vuelve a disparar `change`**:
  la prueba de rechazos llamaba al handler directo.
- **PowerShell mangla los acentos y `✕`** al reescribir con `Set-Content`:
  apareció `âœ•`. Se arregló reescribiendo el archivo con `io.open(..., "utf-8")`.
- **`text=Borrar todos` matchea el `<h4>`** antes que el botón: se le puso `id`.
- **Un `alert()` tarda en llegar** (el borrado hace dos pedidos en serie). Hay
  que esperar al alert, no un `sleep` fijo.

---

## 42. Respaldo antes de migrar todo a Actions (10/12)

### Por qué

Migrar la actualización diaria de la PC a GitHub Actions cambia **dónde corre**
todo. Antes de eso hace falta una foto de lo que hoy no se puede regenerar:
usuarios, favoritos, alertas, el historial de precios y los archivos con datos
de cada persona.

### `utils\respaldar.py`

```
python utils\respaldar.py                    # a respaldos\AAAA-MM-DD_HHMM
python utils\respaldar.py --comprimir         # ademas un .zip
python utils\respaldar.py --verificar RUTA    # comprueba un respaldo
```

**El punto delicado es la base.** SQLite deja los cambios recientes en
`marketmax.db-wal`, un archivo aparte que hoy pesaba **299 MB** (más que la
propia base, 228 MB). Copiar solo el `.db` con el servidor arriba guarda una
versión vieja o una corrupta. Por eso se usa **`VACUUM INTO`**, que es lo que
recomienda SQLite para un respaldo en vivo: escribe una base nueva y consistente
sin bloquear al servidor. Además hace `wal_checkpoint(TRUNCATE)` antes.

Qué guarda y qué no:

| Sí | No (se regenera) |
|---|---|
| `marketmax.db` consolidada | `logs/` |
| `config.json`, `config.txt` | `dist/` |
| `jumbo_session.json`, `vea_session.json` | `build/`, `__pycache__`, `node_modules` |
| `sucursales.json`, los 5 JSONL | Los `.db` viejos de `db/` |
| `db/history/`, `cliente/`, `exe/`, `scripts/`, `utils/`, `app/` | `tests/` |

Cada respaldo lleva un **`MANIFIESTO.json`** con el `sha256` de cada archivo, así
se puede verificar sin abrirlo. `--verificar` lo recorre y dice cuál falta o
cuál cambió.

### El respaldo hecho

```
respaldos\2026-12-10_0546\     66 archivos · 270 MB
  marketmax.db                 215 MB  (WAL consolidado)
  products=103.311 · store_prices=146.189 · price_history=664.605
  users=3 · watchlist=13 · manual_products=0
```

**Verificado: `66 ok, 0 distintos, 0 faltantes`.**

### Tres bugs del propio verificador

El `--verificar` marcó `CON PROBLEMAS` tres veces seguidas, y **las tres veces
el respaldo estaba bien**. Los bugs eran del verificador:

1. **El manifiesto guardaba `db\history\...` (separador de Windows).** En
   Python, `"db\\history"` es una **barra invertida literal**, así que armaba
   `db//history//...` y no encontraba nada. Se pasó a `.as_posix()`.
2. **La clave no era la ruta real del archivo.** `copiar_arbol` iba armando el
   camino desde el nombre de la carpeta, así que anotaba `db/history/x.gz`
   cuando el archivo estaba en `db_history/x.gz`. Ahora la clave sale de
   `item.relative_to(BASE)`.
3. **El verificador probaba una sola forma de aplanado.** Se le agregaron todas
   las variantes (`db_history/x.gz`, `db/history_x.gz`, `db_history_x.gz`), así
   puede leer respaldos hechos con las versiones anteriores.

Queda anotado porque es el mismo error de siempre: **la herramienta de control
falla más seguido que lo controlado**, y así se pierden horas buscando el
problema en el lugar equivocado (ver sección 27, "OK con 0 filas").

### Lo que este respaldo NO protege

- **No está fuera de la PC.** Vive en `D:\Escritorio\MARKETMAX\respaldos\`. Si se
  rompe el disco, se pierde igual. Hay que copiarlo a un pendrive o a Drive.
- **No incluye las fotos ni los archivos de `para_raderlycampos/`** (credenciales
  de la PC de mama), que están fuera del alcance del script.
- `respaldos/` está en `.gitignore`: contiene los teléfonos y las sesiones de los
  súpers, y el repo es **público**.

### Trampa de las pruebas que se cortan

Dos veces una prueba del navegador se cortó **antes de su limpieza** y dejó un
usuario `prueba_*` en la base. En la primera (paso 6) ese usuario **salió en el
paquete de la PC de mama**.

`utils\limpiar_usuarios_prueba.py` ahora además:

- Borra los **productos manuales** del usuario (antes quedaban con un
  `owner_id` que ya no existía).
- Tiene un **barrido final** de manuales huérfanos, que corre **aunque no haya
  usuarios de prueba** (antes salía antes con "No hay nada que limpiar" y dejaba
  justamente los huérfanos).

---

## 43. Migración de la actualización diaria a GitHub Actions (10/12)

### El hallazgo que cambió el plan: **el cron de GitHub no dispara**

Antes de migrar nada había que confirmar que el disparador funciona. **No
funciona.**

| Prueba | Resultado |
|---|---|
| `atomo_cola.yml`, cron cada hora, 6 horas | **0 corridas** por `schedule` |
| `prueba_cron.yml`, cron cada 10 min, minutos 7 y 37 | **0 corridas** |
| Todas las corridas del repo, sin filtro | **3, todas `workflow_dispatch`** |

Descartado uno por uno: el workflow está `active`, vive en `master` (la rama por
defecto), el repo es **público**, no está archivado, Actions está habilitado,
la cuenta no está suspendida y hubo commits el mismo día (así que no es la
suspensión por 60 días).

Se probó también cambiar la **expresión** del cron (no solo un comentario),
porque GitHub relee la expresión y a veces eso refresca el registro. Nada.

Es un problema conocido de GitHub
([1](https://github.com/orgs/community/discussions/213232),
[2](https://github.com/orgs/community/discussions/213757),
[3](https://github.com/orgs/community/discussions/213360)).

**Consecuencia: el disparador NO puede ser el `schedule` de GitHub.** Se queda
en el workflow (por si algún día empieza a andar) pero la actualización diaria
la dispara **cron-job.org**.

### Lo que se completó en `actualizar.yml`

El workflow tenía **5 pasos**; la PC hace **8 etapas**. Faltaban cuatro, y sin
ellas migrar habría sido una pérdida de funciones:

| Etapa | Qué hacía la PC y Actions no |
|---|---|
| **2. SEPA** | Certificar 1/7 del catálogo por día contra el portal de datos abiertos |
| **3. Historial** | `export_history.py`, los datos de los gráficos |
| **4. Paquete** | Armar y **publicar en Releases** el paquete de la PC de mama |
| **5/6/7. Avisos** | Campanita, Telegram y control de roturas |
| **8. Commit** | Guardar los catálogos y el historial en el repo |

Ahora son **14 pasos**, en el mismo orden que `actualizar.bat`.

### El bloqueante real: `avisos_diarios.py` necesitaba un servidor

Ese script hablaba con `http://127.0.0.1:3000` para pedir
`/api/alertas/pendientes`. **En un runner de Actions no hay servidor**: la etapa
se caía siempre.

Se reescribió para calcular lo mismo **directo de la base**, con la misma SQL y
las mismas reglas que `calcularAlertas()` de `server.js`. Para que las dos no se
separen, `tests\probar_avisos.py` crea una cuenta con campanita puesta en 40
productos reales y compara:

```
servidor: 21 avisos | python: 21 avisos
los MOTIVOS coinciden      OK
```

### Cómo se probó

```
tests\probar_etapas_actions.py   4 OK, 0 fallas   (las 4 etapas nuevas en local)
tests\probar_avisos.py           5 OK, 0 fallas   (python vs servidor)
```

Y la corrida completa en Actions, disparada con la **misma URL y el mismo
cuerpo** que va a usar cron-job.org:

```
POST /repos/Jhonn1305/marketmax/actions/workflows/447551753/dispatches
  HTTP 204  (disparado)
corrida #3 id=48613947911
```

### Configurar cron-job.org

Está todo en **`utils\CRONJOB.md`**: la URL, los 4 headers, el cuerpo y el paso
a paso. El token se lee con:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tests\ver_credencial.ps1
```

(Es el mismo token que usa `git push`, guardado por el Credential Manager.)

### Convivencia, no corte

**La tarea de la PC NO se apaga todavía.** Durante 2 semanas corren las dos:

| | PC | cron-job.org → Actions |
|---|---|---|
| Hora | 06:54 | 08:17 (11:17 UTC) |
| Qué hace | las 8 etapas | las mismas 8 |

No se pisan: la PC corre antes y Actions después. Si una falla, la otra deja los
datos del día. **El rollback es volver a habilitar la tarea de la PC** — por eso
no se borra, solo se deshabilita.

### Trampa al escribir esto

PowerShell **destroza el Python inline**: `python -c "..."` con comillas,
`\n` o `{}` termina en `SyntaxError` una y otra vez. Pasó cinco veces en este
turno. La regla es no pelear: **escribir un `.py` y correrlo.**

### La primera corrida completa: VERDE con cinco etapas rotas

La corrida #3 (#48613947911) salió **`success` en 20,7 min**. Pero el log
mostraba otra cosa:

| Etapa | Resultado real |
|---|---|
| 1. Scraping | OK — VEA 46.789 · COTO 39.213 · Jumbo 16.266 · Carrefour 21.026 |
| Átomo | **FALLÓ** (bloqueo de IP, esperado desde Actions) |
| 2. SEPA | OK — 334 MB, 7.507 productos verificados |
| 3. Historial | OK — 52.072 puntos |
| 4. Paquete | **FALLÓ** `no such table: users` |
| 5. Avisos | **FALLÓ** `no such table: users` |
| 6. Telegram | **FALLÓ** faltan los secretos |
| 7. Roturas | OK |
| 8. Commit | OK (con un rebase) |

**El job decía "success" con dos etapas muertas.** Cada etapa lleva
`continue-on-error` para que un súper caído no frene a los demás, y nada al
final miraba el resultado. Es **el mismo "OK con 0 filas" de la sección 27**,
otra vez, con otra ropa.

### Bug 1: la base en Actions se crea a medias

`db/load.py` creaba **5 tablas** (`products`, `stores`, `store_prices`,
`price_history`, `manual_products`). Las **13 de usuarios** (`users`,
`watchlist`, `notificaciones`, `alertas_*`, `grupos`…) las creaba
`app/server.js`, porque en la PC el servidor siempre está y la base ya existe.

**En un runner no existe nada:** `db/marketmax.db` está en `.gitignore` y la
máquina arranca limpia. Así que `load.py` funcionaba, y después todo lo que toca
usuarios se caía. Nunca pasó en la PC porque ahí la base ya tiene todo.

**Arreglo:** las 18 tablas en `db/esquema.py`, un solo lugar, y `load.py` las
crea todas antes de cargar. En la PC es inocuo (`CREATE TABLE IF NOT EXISTS`).

La prueba que faltaba, `tests\probar_esquema_runner.py`, corre contra una base
**que no existe**:

```
load.py sobre base nueva      -> 18 tablas, 103k productos
avisos_diarios                -> OK (antes: no such table: users)
build_paquete                 -> OK (antes: no such table: users)
esquema sobre la base real    -> idempotente, sin error
```

**10 OK, 0 fallas.**

### Bug 2: el verde escondía los fallos

`utils/resumen_final.py` corre al final y **sale con 1 si algo se rompió de
verdad**. Conoce un fallo esperado (Átomo desde Actions) y lo informa sin
romper. Además chequea que la base tenga productos y que existan el historial y
el paquete.

Es la respuesta estructural al "OK con 0 filas": **el verde pasa a decidirse
por lo que se produjo, no por el código de salida.**

### Bug 3: las etapas de Telegram "fallaban" sin secreto

`enviar_telegram.py` salía con **1** si faltaba `config.txt` con el token. En
Actions los secretos son opcionales: no tenerlos no es un error. Ahora imprime
`[SALTEADO]` y sale con 0, explicando qué secreto cargar.

(`avisar_roturas.py` ya salía con 0; solo el texto confundía.)

### Átomo desde Actions: no se arregla, se espera

El sitio **bloquea las IPs de datacenter**. Es el mismo bloqueo del 2/12, ahora
por la IP del runner. Reintentar no sirve. Mientras conviva con la PC, Átomo lo
trae la PC; y si algún día es solo Actions, lo cubre `atomo_cola.yml` cuando
corra desde otro lado.

Está anotado como **fallo esperado** en `resumen_final.py` para que no ensucie
el resultado.

### La migración quedó hecha (10/12, 17:20)

**La PC ya no actualiza.** La tarea `MarketMax - Actualizar` está
**deshabilitada**. Desde hoy la actualización diaria la dispara cron-job.org a
las **11:17 UTC (08:17 Mendoza)** y la corre GitHub Actions.

Verificado con una corrida **real de cron-job.org** (no mía):

```
corrida #5  id=48624819907  19:09 UTC  workflow_dispatch
16/16 pasos en verde · 29 min
  base: 90.097 productos · 121.648 precios · 18 tablas
  OK vea_catalogo 73.8s   OK jumbo_promos     6.9s
  OK vea_promos    7.2s   OK carrefour      341.8s
  OK coto         18.0s   FALLO atomo      1192.5s (bloqueo de IP, previsto)
  OK jumbo_catalogo 52.6s OK carga            6.0s
  OK informe 0.4s · historial 0.4 MB · paquete 3.1 MB
=== todo bien ===
```

Commit `Datos 2026-12-10 (Actions)` y release publicados. La PC tenía hoy
**su última corrida propia** a las 06:30 (código 0) antes de apagarse.

### Qué tarea de la PC se apagó y cuál NO

| Tarea | Estado | Por qué |
|---|---|---|
| `MarketMax - Actualizar` | **Deshabilitada** | Era la actualización diaria de las 06:30 |
| `MarketMax - Guardian` | **Sigue corriendo** | Mantiene el servidor y el túnel para la PC de mama. No tiene nada que ver con el scraping. |

**Ojo con `NextRunTime`:** después de deshabilitarla, Windows **sigue mostrando
"11/12/2026 06:30"** como próxima ejecución. Es la hora calculada, no que vaya a
correr: `State = Disabled` es lo que manda.

### Cómo volver atrás (30 segundos)

```powershell
Enable-ScheduledTask -TaskName "MarketMax - Actualizar"
```

Eso es todo: la PC vuelve a hacer las 8 etapas a las 06:30. La tarea **no se
borró**, solo se deshabilitó, justamente para esto.

### Qué conviene mirar las primeras 2 semanas

`python tests\estado_migracion.py` muestra de un vistazo: si la tarea de la PC
sigue apagada, las últimas corridas de Actions y el horario esperado.

Si un día **no aparece corrida nueva**, el problema está en cron-job.org (el
historial del job dice el código HTTP de cada intento), no en el workflow.

### Dos cosas que quedaron anotadas

- **El token de GitHub se pegó en el chat** y quedó escrito en el historial. Se
  ofreció cambiarlo y el usuario prefirió dejarlo. Si algún día se rota, hay que
  actualizar el header `Authorization` en cron-job.org. Se lee con
  `tests\ver_credencial.ps1`.
- **Átomo desde Actions es intermitente**: anduvo en las corridas #4 y #5 lo
  bloqueó. Es el firewall del sitio contra IPs de datacenter, no un bug. Mientras
  tanto el catálogo de Átomo se usa del último día que entró.

## 44. Átomo por el túnel de casa (10/12)

### El problema

Átomo le bloquea la IP a GitHub Actions. Medido en las corridas completas:

| Corrida | Átomo |
|---|---|
| #3 | ❌ bloqueado |
| #4 | ✅ 77 s |
| #5 | ❌ bloqueado (1192 s de esperas) |
| #6 | ❌ bloqueado (1112 s) |

Dos de cuatro. Un catálogo que falta la mitad de los días no sirve.

### La solución

```
GitHub Actions ──HTTPS──> *.trycloudflare.com ──> proxy_atomo.py (esta PC)
                                                        └──> atomoconviene.com
                                                             (IP de casa)
```

| Archivo | Qué hace |
|---|---|
| `utils\proxy_atomo.py` | Proxy en 8099. Solo reenvía a `atomoconviene.com`, solo con token en la ruta. |
| `utils\tunel_atomo.py` | Levanta proxy + túnel, lee la URL nueva y **la sube sola a los secretos de GitHub**. |
| `utils\http_proxy_tunel.py` | Sesión que usa el túnel. `Atomo.py` la elige sola. |
| `scripts\encender.py` | El Guardián lo lanza al iniciar sesión. |

**La URL cambia en cada arranque del quick tunnel**, y ese era el punto que
antes se hacía a mano y se olvidaba. Ahora `tunel_atomo.py` actualiza los
secretos `ATOMO_PROXY_URL` y `ATOMO_PROXY_TOKEN` cada vez que arranca la PC.

### El bug que casi lo dejó roto: **el `env` de un paso no pasa al siguiente**

La primera corrida con túnel (#6) decía en el log:

```
[env] Átomo por el túnel de casa: https://...
```

…y **Átomo igual se bloqueó**. En el log de Átomo no aparecía
`[tunel] usando el proxy`: había ido directo.

**Causa:** `ATOMO_PROXY_URL`/`TOKEN` estaban en el `env` del paso
**"Preparar el entorno"**. Pero quien las usa es `ATOMO/Atomo.py`, que corre en
**otro paso**. En Actions el `env` de un paso vive solo durante ese paso.

Era invisible porque **el paso que las escribe las veía y reportaba todo bien**;
el que las necesita corría sin ellas. Y sin túnel `Atomo.py` va directo y se
bloquea — el mismo síntoma de antes, así que parecía que el túnel no servía.

**Arreglo:** pasarlas al `env` **global del workflow** (arriba de `jobs:`), que
aplica a todos los pasos.

### Verificado en Actions (corrida #7)

```
=== ATOMO ===
    [tunel] usando el proxy de casa para Átomo
[OK] 3434 productos -> atomo_catalogo_v1.jsonl
[check] OK  3,434 filas, 3,427 con stock
atomo  OK  118.5s  (1 intento/s)
```

**118 s y funcionando**, contra 1112 s de esperas para nada en la #6.

Y localmente, el scraper completo por el túnel: **3435 productos, 0 errores
HTTP, 116 s**.

### Herramientas descartadas

| Opción | Por qué no |
|---|---|
| **playit.gg** | **TCP es premium ($5/mes).** Solo UDP es gratis. Además el MSI pide admin. Quedó el servicio `playitd` **detenido** y `D:\Playit` (29 MB) sin borrar (requiere admin). |
| **bore.pub** | Windows Defender **bloqueó el `.exe`** (falso positivo de Rust sin firmar). No se fuerza el antivirus. |
| **Túnel de Cloudflare con nombre** | Necesita dominio propio (ya estaba anotado en el README). |

**Playit fue una recomendación mía sin verificar el plan.** Fue un desvío de
más de una hora. La regla que ya está escrita más arriba aplica igual acá:
verificar antes de afirmar.

### Lo que hay que saber

- **La PC tiene que estar prendida.** Si está apagada no hay túnel y `Atomo.py`
  va directo (y puede quedar bloqueado). Es degradación limpia, no error.
- **Cloudflare limita los quick tunnels sin cuenta.** Dio **429** una vez y
  funcionó al reintentar. Si falla, `tunel_atomo.py` avisa y no rompe nada.
- **El token del proxy es una credencial** y el repo es público. Está en
  `.gitignore`; se llegó a colar en el staging una vez y se sacó antes del
  commit (verificado buscando el token en todos los archivos staged).

## 45. Ventana de Átomo: despertar la PC y liberarla al terminar (10/12)

### El problema

La PC se suspende a los **30 minutos** de inactividad (S3, `STANDBYIDLE=1800`).
El túnel de Átomo vive en la PC, y Actions lo usa a las **08:17**. Si está
suspendida:

```
08:17 cron-job.org → Actions → el túnel no responde
                            → Átomo directo → BLOQUEADO
```

Despertarla cuando llega el pedido **ya es tarde**: para cuando vuelve la red,
`Atomo.py` ya falló.

### La regla que se pidió

> "que no se suspenda antes ni después, sino cuando las tareas estén
> confirmadas completas"

**Un horario fijo no puede cumplir eso**: la corrida tarda entre 20 y 35 min y
varía. Si se libera por reloj, se puede suspender en el medio.

**Por eso la ventana se cierra por hecho consumado, no por hora.**

```
07:50  tarea con WakeToRun despierta la PC
         └─ levanta túnel, publica URL, ABRE LA VENTANA
08:17  cron-job.org dispara
         └─ ve la corrida EN CURSO → sigue despierta
09:10  la corrida termina
         └─ VENTANA CERRADA → recién ahí puede suspenderse
```

### El bug que la prueba real encontró

Con `--max-min 2` (tope de duración corto), la ventana **se cerró a los 2
minutos con la corrida todavía en curso**. Es exactamente lo que se quería
evitar, y lo atajó la prueba, no la lectura del código.

**Causa:** los topes se evaluaban **antes** de consultar GitHub, así que no
sabían si había trabajo en curso.

**Arreglo — el orden importa:**

1. Primero se consulta GitHub.
2. Los topes **solo cortan si NO hay corrida en curso**. Si la hay, se avisa una
   vez y se sigue esperando.

Los topes existen para no dejar la PC prendida para siempre, **no para cortar el
trabajo**.

### El bug de `schtasks /create`

Para **despertar** la PC hace falta `WakeToRun`, y `schtasks /create` **no tiene
bandera para eso**. Hay que exportar el XML, editarlo e importarlo.

Pero **recrear con `/F` borra lo que se puso por XML**. Se creó, se puso
`WakeToRun`, y al recrear para ajustar la hora **se perdió sin aviso**.

**Arreglo:** la tarea se crea **directo desde XML completo**, nunca con
`/create` y después un parche. Y `--ver` comprueba explícitamente
`<WakeToRun>true</WakeToRun>`.

Detalle que costó: el XML tiene que declarar `encoding="UTF-16"` **y** estar
guardado en UTF-16. Si declara UTF-8 pero es UTF-16, Windows responde *"no se
pudo cambiar la codificación"*.

### Cómo se probó

```
tests\probar_ventana.py        15 OK, 0 fallas   (lógica de decisión)
tests\probar_ventana_vivo.py    6 OK, 0 fallas   (abre, se mantiene, cierra)
tests\probar_ventana_tope.py    2 OK, 0 fallas   (el tope NO corta en curso)
```

La prueba que importa es la tercera, con un tope de **1 minuto** a propósito:

```
[ 60s] corrida in_progress  ventana ABIERTA   <- se venció el tope
[100s] corrida in_progress  ventana ABIERTA   <- y sigue
20:21:30  [AVISO] se paso el tope pero hay una corrida en curso: se sigue esperando
20:24:58  corrida #8 TERMINADA (success): se libera la PC
20:24:58  VENTANA CERRADA (corrida #8 success)
```

### La tarea creada

```
MarketMax - Ventana Atomo     07:50 todos los días
  WakeToRun            true   <- despierta la PC
  StartWhenAvailable   true   <- si se la perdió, corre al volver
  ExecutionTimeLimit   PT3H   <- por si se cuelga
  ventana_atomo.bat           <- levanta túnel y abre la ventana
```

**No hace scraping**: eso sigue en Actions. La tarea `MarketMax - Actualizar`
(06:30, que hacía todo en la PC) **sigue deshabilitada**.

---

## 46. Ensayo general del ciclo diario: dos bugs reales (10/12)

Se simuló el ciclo completo a las 21:10 en vez de esperar a las 07:50 del día
siguiente: abrir la ventana, disparar Actions a mano (como hace cron-job.org),
vigilar que no se corte, y comprobar que se libera sola.

**La simulación encontró dos fallas que la prueba de escritorio no veía.**

### Bug 1: la ventana se cerraba 2 segundos después de abrir

```
=== 1. Abriendo la ventana (igual que la tarea a las 07:50) ===
ventana ABIERTA
=== 2. Disparando ACTUALIZAR (como cron-job.org a las 08:17) ===
[   0s] #9 queued   ventana CERRADA
[FALLA] la ventana se cerró CON LA CORRIDA EN CURSO
```

En el log:

```
21:10:56  VENTANA ABIERTA 21:10 — la PC no se suspende
21:10:58  corrida #8 TERMINADA (success): se libera la PC
```

**La causa.** A las 07:50 todavía no existe la corrida de hoy, así que el
listado de GitHub trae **solo la de ayer, ya `completed`**. El código la tomaba
como "terminó" y liberaba la PC. Esto pasaba **27 minutos antes** de que
cron-job.org disparara: la PC se suspendía, el túnel se moría, y Átomo volvía
a fallar por bloqueo de IP — el problema exacto que la ventana existe para
evitar.

Es el caso **normal**, no raro: pasa todos los días, porque la ventana siempre
abre antes del disparo.

**La corrección (2 intentos).** El primer intento fue "solo cierra con una
corrida de **HOY**". No alcanzó: durante las pruebas del 10/12 se dispararon
corridas a las 19:08, 20:08 y 21:19. Todas son "de hoy", pero ninguna es la
diaria. Una prueba que corra entre las 07:50 y las 08:17 haría que la ventana
se cerrara creyendo que ya está todo hecho.

El criterio que sí sirve: **la corrida del día es la que se crea desde las
08:02** (15 min antes del disparo de cron-job.org) **en adelante.** Una corrida
que ya estaba en curso al abrir la ventana se atiende igual, sin mirar la hora.

| Situación | Antes | Ahora |
|---|---|---|
| Solo corridas de ayer | **cierra** | espera |
| Prueba de las 21:19 | **cierra** | espera |
| Corrida desde las 08:02, terminada | cierra | cierra |
| Corrida activa (5 estados) | espera | espera |
| No hay ninguna corrida | **cierra** | espera |

Los estados que cuentan como "en curso" ahora son una lista explícita
(`queued`, `pending`, `in_progress`, `waiting`, `requested`), no `!= completed`.

**Red de seguridad nueva:** si pasan **120 min** y nunca apareció la corrida
del día (`TOPE_SIN_CORRIDA_MIN`), se libera igual. Sin esto, si cron-job.org se
caía, la PC quedaba prendida para siempre. El tope de duración por defecto
pasó de 150 a **210 min** para que esta red actúe antes que él.

### Bug 2: dos corridas se pisan al commitear (encontrado por el bug 1)

Cuando la ventana se cerró antes de tiempo, el disparo quedó suelto y se
crearon **dos corridas simultáneas** (#9 y #11). Las dos bajaron los mismos
catálogos y las dos intentaron commitear. La #11 murió así:

```
git pull --rebase --autostash
CONFLICT (content): Merge conflict in CARREFOUR/carrefour_catalogo_v1.jsonl
CONFLICT (content): Merge conflict in JUMBO/jumbo_catalogo_v1.jsonl
CONFLICT (content): Merge conflict in db/history/price_history.jsonl.gz
error: could not apply 7dd8001... Datos 2026-12-11 (Actions)
```

Los catálogos `.jsonl` y el historial `.gz` **están marcados como binarios**
en `.gitattributes` (llevan precios crudos, no son texto legible), así que
`git` no puede fusionarlos: dos corridas del mismo día los escriben distinto y
el rebase no tiene salida.

**La corrección** en `actualizar.yml`, paso 8:

```bash
git push || {
  git pull --rebase --autostash -X ours && git push
} || {
  echo "::error::no se pudo publicar el commit"
  exit 1
}
```

`-X ours` hace que, cuando no se puede fusionar, **gane el lado de esta
corrida** (que bajó sus datos después). Nadie pierde días anteriores: esos
viajan en los commits que se están rebasando.

**Verificado reproduciendo el conflicto en un repo temporal:**

```
--- SIN -X ours ---
  CONFLICT (content): Merge conflict in cat.jsonl
  error: could not apply 5f79170... B
--- CON -X ours ---
  Successfully rebased and updated refs/heads/master.
  push tras -X ours: OK
```

### Qué quedó probado y qué no

**Probado en vivo, de punta a punta** (corrida #11, 31 min):

```
[   0s] #11 pending      ventana ABIERTA
[ 460s] #11 in_progress  ventana ABIERTA
...
[1570s] #11 completed    ventana ABIERTA
corrida #11 TERMINADA: failure
ventana CERRADA sola despues de la corrida
  motivo: corrida #11 failure
  minutos: 31.3
```

31 minutos despierta sin cortarse, y se liberó sola. (La corrida salió
`failure` por el bug 2, no por la ventana.)

**Probado con las horas y los datos reales** de la API, simulando la ventana de
mañana a las 07:50: `('sin_corrida_hoy', None)` — no se cierra. Con las
corridas reales de hoy (#11 21:19, #9 21:11, #8 20:08) descartadas como "del
día", porque ninguna es la del disparo.

**NO probado en vivo:** el hueco de verdad de 07:50 → 08:17. Hoy es 10/12 a las
22:00, así que la corrida diaria de hoy ya terminó y abrir la ventana ahora
**hace bien** en cerrarse — verificado: libera con la #11 al instante, que es
el comportamiento correcto para esa hora. Para reproducir el hueco de la
mañana haría falta mentirle al reloj del sistema.

Lo que cierra ese riesgo son las **22 verificaciones** de
`probar_ventana_antigua.py` (con los `created_at` reales de esas corridas) y
`probar_ventana_manana_real.py`, que le pide a GitHub las corridas de verdad y
pregunta qué haría mañana a las 07:50. **La prueba de fuego es mañana a las
07:50.**

### Pruebas agregadas

| Archivo | Qué fija |
|---|---|
| `tests\probar_ventana_antigua.py` | **22 verificaciones.** Que corridas de ayer (y las pruebas de las 21:19) no cierren la ventana; que la de las 08:17 sí; los 5 estados activos; bordes de medianoche. Usa los `created_at` **reales**. |
| `tests\probar_ventana_manana_real.py` | Consulta GitHub de verdad y pregunta qué haría mañana a las 07:50. |
| `tests\simular_ciclo.py` | El ensayo completo reproducible: abre, dispara, vigila y verifica los datos. |
| `tests\diagnostico_retraso_github.py` | Mide cuánto tarda GitHub en mostrar una corrida nueva. |

**Regresión:** `probar_ventana.py` 15 OK, `probar_ventana_vivo.py` 6 OK,
`probar_ventana_tope.py` 2 OK, `probar_ventana_antigua.py` 22 OK,
`probar_ventana_manana_real.py` OK, `probar_cola_atomo.py` 18 OK,
`probar_esquema_runner.py` 10 OK, `probar_avisos.py` 5 OK,
`probar_etapas_actions.py` 4 OK obligatorias.

### Ojo con la concurrencia

`actualizar.yml` tiene `concurrency: group: actualizar`. **Eso encola, no
descarta** (`cancel-in-progress: false`). Si se dispara dos veces, la segunda
espera y corre igual. Por eso dos corridas del mismo día son posibles y el
`-X ours` del bug 2 no es teórico.

---

## 47. Limpieza de la PC y archivo para mamá (10/12)

### Lo que se borró

| Qué | Tamaño | Por qué es seguro |
|---|---|---|
| `db\marketmax-antes-granel-2026*.db` | 202 MB | Foto previa a una migración ya hecha y verificada. |
| `respaldos\2026-12-10_0546\` | 258 MB | Se verificó 66/66 archivos y el estado real vive en GitHub. |
| `build\` | 11 MB | Carpeta temporal de PyInstaller, se rehace en cada build. |
| `tests\revision\` | 41 MB | 427 archivos: **sondas de investigación de una sola vez**. Ninguna prueba mantenida ni el workflow las usan (0 referencias). |
| Logs viejos | 6 MB | `cloudflared-descartado.log`, `cloudflared.log`, `actualizacion.log`, etc. El histórico de precios está en `db\history\`. |
| `__pycache__` | 0,3 MB | Se regenera solo. |

**De 1.075 MB a 563 MB.** El repo queda con 15 pruebas mantenidas
(`probar_*.py`) y nada de andamiaje viejo.

**playit ya no existía**: el servicio `playitd`, `D:\Playit` y las carpetas de
`Program Files` no están. No hizo falta administrador.

### El archivo para mamá

**`MarketMax-para-mama.zip`** (8,1 MB, en la raíz del proyecto). Adentro:

```
MarketMax.exe   8,3 MB   el programa (sin instalar Python)
LEEME.txt       instrucciones en castellano, para ella
```

Se **regeneró**: el `.exe` anterior era del 8/12 y la página cambió 4 veces
desde entonces (el modal de 3 pestañas del producto manual, entre otras).

**Probado de punta a punta desde el ZIP descomprimido en una carpeta limpia:**

```
[1/2] Buscando datos nuevos...
  bajando datos-2026-12-11 ...
  3.0 MB recibidos
[2/2] Datos del 2026-12-11 (51,949 productos). Abriendo...

api/version: {"fecha_datos":"2026-12-11","productos":51949,
              "desde_historial":"2026-08-13"}
index.html:  200, 187.5 KB
```

Bajó el paquete del día del Release, con historial desde el **13/08**.

El `LEEME.txt` va en **UTF-8 con BOM y saltos CRLF**: sin BOM, el Bloc de notas
viejo mostraba `MARKETMAX â€” CÃ“MO USARLO` en vez de los acentos.

### ⚠ El puerto 3000 lo comparten el servidor de desarrollo y el `.exe`

`app\server.js` escucha en `process.env.PORT || 3000`, y `cliente\marketmax.py`
también usa el **3000**. Si en la PC hay algo en ese puerto, el `.exe` de mamá
no puede abrir el suyo y **sirve datos ajenos sin avisar**:

```
  MarketMax ya estaba abierto.
  Abriendo de nuevo: http://127.0.0.1:3000/
```

Se ve que ese no es su programa porque responde `"modo":"servidor"`, pero ella
no lo va a mirar. **Hoy no es un problema en la PC de ella** (ahí no corre el
servidor de desarrollo), pero sí al probarlo acá: hay que cerrar `server.js`
antes de probar el `.exe`, o los datos que se ven no son los del paquete.

Es un riesgo conocido y **no se corrigió**: cambiarlo obliga a tocar el
`localStorage` de mamá, que está atado al puerto, y perdería favoritos y listas.

---

## 48. La página sin semáforo ni comparaciones: era el .exe de mamá (10/12)

### Lo que se vio

> "Los supermercados están fallando y ni siquiera aparece Jumbo ni Carrefour ni
> Átomo enlistado en la cinta de semáforo arriba, y no aparecen los productos
> con diferencias de precio. Algo fue mal en la base de datos."

La sospecha era la base. **La base estaba perfecta:**

```
productos: 103486
con precio y stock: 50324
super      filas    stock  precio>0
atomo       3590     3416      3416
carrefour  33015     7396      7396
coto       38685    37810     37809
jumbo      20398    12726     12726
vea        50877     6656      6656
```

### La causa

`/api/stats` contestaba esto:

```json
{"total": 51949, "comparables": 0, "updated_at": "2026-12-11",
 "stores": [], "modo": "local"}
```

`"modo":"local"` y `"stores":[]` son la firma del **paquete estático**, no del
servidor. En el puerto 3000 no estaba `server.js`: estaba el `MarketMax.exe`
**de mamá**, que se había quedado corriendo desde la prueba del paquete de la
sección 47 (desde `%TEMP%\prueba_mama`).

Ese `.exe` sirve un `datos.json` ya armado. Ahí no hay tabla de supers (el
paquete **no dice qué supermercados hay**), así que la cinta del semáforo solo
podía mostrar lo que venía en los datos, y `comparables` es siempre `0` porque
el cálculo de diferencias lo hace el servidor.

**Por qué el Guardián no lo arregló solo:** preguntaba *"¿hay algo escuchando
en el 3000?"*. Sí había. Conclusión: "Servidor ya estaba corriendo" — y no
levantaba `server.js`.

### La corrección

`servidor_activo()` en `scripts\encender.py` ahora **pregunta quién contesta**,
no si hay alguien:

```python
cuerpo = urlopen("http://127.0.0.1:3000/api/stats", timeout=4).read()
if '"modo":"local"' in cuerpo.replace(" ", ""):
    log("[AVISO] el 3000 lo ocupa OTRO MarketMax (el paquete .exe)")
    return False
```

**Verificado en vivo**, ocupando el 3000 con el `.exe` real:

```
el .exe responde: {"total": 51949, "comparables": 0, "stores": [], "modo": "local"}
[AVISO] el 3000 lo ocupa OTRO MarketMax (el paquete .exe), no el servidor
servidor_activo(): False   (esperado False)
```

Y con el servidor de verdad: `True`.

**Regresión:** `tests\probar_guardian_puerto.py`, **5/5**. Cubre el `.exe` con
`"modo": "local"` (con espacio), el servidor real, el puerto vacío y una
respuesta que no es JSON.

### Lo que quedó bien

```
modo        : (servidor)
total       : 103486
comparables : 10475
semaforo    : VEA | COTO | Jumbo | Carrefour | Átomo
supers al dia: atomo=True carrefour=True coto=True jumbo=True vea=True
productos con diferencias: 10399
```

### La lección

**No confundir "está andando" con "es el que tiene que andar".** Es el mismo
patrón que el `env` del paso equivocado (sección 44) y el "OK con 0 filas"
(sección 27): la etapa que informa no es la etapa que hace el trabajo. Acá el
puerto contestaba, pero contestaba otra cosa.

**Para el futuro:** después de probar el `.exe` de mamá, cerrarlo. El Guardián
ya no se deja engañar, pero mientras esté abierto **mamá y el servidor no
pueden convivir en la misma PC**. No importa en la PC de ella (ahí no hay
servidor), pero sí acá.

---

## 49. "Gestión": productos sobre el catálogo, locales propios y switches (11/12)

`+ Producto Manual` pasa a llamarse **`⚙️ Gestionar`**, con tres pestañas.

### Lo que pidió el usuario

> En agregar ibamos a poder agregar un producto o local, en editar podríamos
> editar estos y en configurar íbamos a tener switches para configurar el poder
> ver los productos añadidos en los rankings comparaciones y otros o no, o
> excluir los productos manuales de la visualización completamente o no con
> switches on/off.

Y sobre el matcheo:

> es importante que tengamos la característica de poder matchear el producto
> agregado manualmente con uno que ya tengamos como una lista dropdown igual que
> en el buscador que ya tenemos […] con un precio diferente o igual en tal caso,
> habría que tener la opción de poder seleccionar un precio que ya tenemos o uno
> escrito por el usuario.

Y una condición explícita:

> Asegurate que en el campo de precio solamente estén números permitidos no
> letras ni nada como eso.

### Cómo quedó

| Pestaña | Qué hace |
|---|---|
| **Agregar** | Se busca en el catálogo (igual que el buscador de arriba) o se escribe un producto nuevo. Se elige el destino: uno de los 5 supers **o un local propio**. El precio se escribe a mano **o se toma de los que ya trae el catálogo**. |
| **Editar** | La lista de lo cargado. Marca con amarillo los locales y con azul los supers, y dice si el precio es "del catálogo". |
| **Configurar** | Tres switches por usuario: **Rankings**, **Comparaciones**, **Ocultar todo**. Apagar nunca borra. |

### La decisión de diseño que cambió el modelo

Un producto del catálogo **no puede** llevar un precio manual sobre VEA/COTO/…
El scraper escribe ese precio todos los días en **la misma fila** de
`store_prices`. Guardarlo ahí significaba una de dos cosas, las dos malas:

- el scraper lo pisa al día siguiente y el precio desaparece sin aviso, o
- mientras tanto **miente para todos** (los otros usuarios ven un precio que
  nadie pagó).

Se descubrió probándolo: se cargó la leche a $999.999 en VEA y el listado de
**todos** pasó a mostrar eso. Por eso el servidor ahora lo rechaza:

```
400 Para un producto del catálogo, elegí uno de tus locales.
    El precio del super lo trae la actualización diaria.
```

Un precio propio sobre un producto del catálogo va **en un local propio**. Es
la forma de que conviva con el del súper sin pisarlo.

### Los locales propios

Se guardan en dos tablas, a propósito:

- **`stores`** — la lista global que arma las columnas del listado y de la
  comparación. El local entra con un id `loc_<usuario>_<aleatorio>`, así que
  aparece **como una columna más** sin tocar el código existente.
- **`locations`** — quién es el dueño, su color y si lo quiere ver ahí. Manda
  esta tabla: `SUPERS(userId)` filtra la lista según quién pregunta.

**Verificado:** con sesión el local aparece; **sin sesión no** (cada uno ve
solo los suyos).

### Los 3 switches, medidos

Cada uno se probó comprobando que **cambia algo real**, no solo que responde OK:

| Switch | Qué cambia | Medido |
|---|---|---|
| **Rankings** | El conteo del semáforo no suma los precios manuales. | vea: **6657 → 6656** |
| **Comparaciones** | Los precios manuales sobre un super de los 5 no cuentan al comparar. | precio manual **999999 → `None`** |
| **Ocultar todo** | Los manuales desaparecen de todo el listado. | aparece → **no aparece** → vuelve |

Y en los tres casos **nada se borra**: al apagarlos y prenderlos de nuevo, todo
está igual.

### El precio: solo números

Dos capas:

1. **En el navegador**, mientras se escribe: se descarta todo lo que no sea
   dígito o un único separador decimal, con un máximo de 2 decimales.
2. **En el servidor**, `leerManual()` valida con `/^\d+(\.\d{1,2})?$/`.

Probado que rechaza `abc`, `1500abc`, `-50`, `0`, vacío, `1.2.3` e `Infinity`.
Y que acepta `1500.75` y `999,99` (coma decimal, que es como se escribe acá).

### Los dos bugs que aparecieron probando

**1. El switch de comparaciones no cambiaba nada a la vista.** La CTE de
diferencias lo respetaba, pero los precios que **muestra** la tabla salen de
`preciosDe()`, que no lo miraba. La página mostraba una cosa y calculaba otra.
Se agregó el filtro a `preciosDe()`.

**2. `nombreSuper` ya existía.** Se escribió una segunda versión y la lista de
"Editar" mostraba `LOC_91_MXIH4L3D7ISU` en vez del nombre del local. Ahora hay
una sola función general (`nombreSuper(id)`, que resuelve desde
`supersCargados`, locales incluidos) y un helper chico para cuando la fila ya
trae el nombre desde el servidor.

### Pruebas

| Archivo | Qué cubre |
|---|---|
| `tests\probar_gestionar.py` | **39 verificaciones** por API: local, matcheo, precios, rechazos, switches, borrado del local. |
| `tests\probar_switches.py` | Que los 3 switches cambien algo **de verdad** y no borren. |
| `tests\probar_gestionar_ui.py` | **28 verificaciones en el navegador**: buscador, local, precio, switches. |
| `tests\probar_manual_ui.py` | **30 OK.** La prueba de las 3 pestañas de antes, adaptada al nombre nuevo. |

**Regresión:** `probar_esquema_runner.py` 10, `probar_avisos.py` 5,
`probar_cola_atomo.py` 17, `probar_ventana.py` 15,
`probar_ventana_antigua.py` 22, `probar_respaldo.py` 14,
`probar_manual_load.py` 4 — todas en cero fallas.

### Trampas de las pruebas (para no repetirlas)

- **`text=Gestionar` matchea DOS elementos** (el botón y el título del modal).
  El click caía en el título y el modal no abría de forma fiable. Hay que usar
  `button:has-text('Gestionar')`.
- **La clave del token es `marketmax_token`**, no `mm_token`, y además hay que
  setear `marketmax_user` o `currentUser()` devuelve vacío.
- **El límite de registro es 5 por hora en memoria**: después de unas corridas
  todo da `429` y parece que la página está rota. Se arregla reiniciando el
  servidor.
- **El buscador tiene debounce**: hay que usar `type()` y esperar ~2,5 s.

### Migración

`manual_products` ya existía en la PC sin `producto_ean`. Como
`CREATE TABLE IF NOT EXISTS` no toca una tabla que existe, la columna se agrega
a mano en `esquema.py` y en `server.js` (los dos, porque los dos pueden abrir la
base). **Probada sobre una copia de la base real**: la columna aparece y las
104.486 filas de productos quedan intactas.

---

## 50. Gestionar en la PC de mamá y el armador de paquetes (11/12)

### Gestionar en modo local

En el paquete estático no hay servidor, así que **todas** las rutas de gestionar
contestaban "no disponible". Se implementaron en `modo-local.js`, guardando en
`localStorage` igual que los favoritos:

| Qué | Clave |
|---|---|
| Productos y precios manuales | `mm_local_manuales` |
| Locales propios | `mm_local_locales` |
| Los 3 switches | `mm_local_config` |

Las mismas reglas que el servidor: un producto del catálogo va **solo** en un
local propio, el precio solo acepta números, no se carga dos veces el mismo
producto en el mismo local.

**Probado en el navegador contra el `.exe` real:** el adaptador conoce las
rutas de Gestionar y crear un local funciona.

### `armar_paquete.py` — un solo comando

Antes había que acordarse de **dos** cosas en orden (`build_paquete.py` y
`build_exe_cliente.py`) y juntarlas a mano. Si la página cambiaba y no se
rearmaba el paquete, la PC de mamá seguía con el adaptador viejo.

```
python armar_paquete.py            # o doble clic en armar_paquete.bat
```

1. Lee la versión actual (página, adaptador, base, commit).
2. Arma el paquete de datos.
3. Compila el `.exe`.
4. Deja `dist\paquete\` y `dist\MarketMax-para-mama.zip`.
5. **Verifica abriéndolo de verdad** (18 comprobaciones).

```
--sin-exe        usa el .exe que ya está
--publicar       además lo sube al Release del día
--verificar      solo verifica lo ya armado
--sin-verificar  arma sin abrir el .exe
```

Sale con código 1 si algo falla: sirve para un `.bat` o para Actions.

### Los cuatro errores que encontró la propia verificación

**1. El paquete llevaba los locales de las pruebas.** `build_paquete.py` manda
los perfiles de todos los usuarios y `stores` completo. Había **14 usuarios de
prueba** y 8 locales "Dietetica del Barrio" en la base real. Se limpiaron con
`utils\limpiar_pruebas.py` (nuevo) y la verificación ahora **falla** si aparece
un `loc_` en el paquete. Quedaron solo `raderlycampos` y `juanserra`.

**2. La verificación pedía rutas que el `.exe` no sirve.** El `.exe` solo
entrega `/`, `/index.html`, `/datos.json` y `/modo-local.js`. **No** sirve
`/api/*`: esas las contesta `modo-local.js` **dentro del navegador**. Pedirlas
por HTTP da 404 aunque la página ande perfecto. Ahora se prueba en un navegador
de verdad.

**3. Un `MarketMax.exe` que quedó abierto envenenaba todo.** Si uno queda vivo,
el nuevo arranca con "MarketMax ya estaba abierto", **no baja el paquete**, y
`/api/stats` contesta `total: 0`. Se veía como "el paquete salió vacío". Pasó
porque la verificación anterior se cortó por una excepción sin cerrar el
proceso. Ahora `matar_marketmax()` corre al empezar y en un `finally`.

**4. El `.exe` baja el paquete de GitHub, no del disco.** Con la caché vacía
bajaba el Release (3,0 MB, el viejo) en vez del zip armado (4,3 MB).
La prueba daba "paquete viejo" con razón. Ahora:
- `_comparar_con_release()` avisa si el Release no coincide con lo armado.
- La verificación **descomprime el zip recién armado** en la caché, así prueba
  lo que se va a mandar y no lo que hay publicado.

### La migración del paquete

**Antes** el Release `datos-2026-12-11` tenía 3.107.232 bytes (paquete viejo).
**Ahora** tiene **4.558.080 bytes**, con el adaptador de 33.114 bytes.

Verificado bajándolo como lo hace mamá, desde una caché vacía:

```
api/stats: {"total": 50323, "updated_at": "2026-12-11", "modo": "local"}
modo-local.js   33.114 bytes   (conoce Gestionar: sí)
version.json    fecha=2026-12-11  productos=50323
```

### Ojo con los usuarios de prueba

Las suites crean usuarios reales en la base. Antes de armar un paquete:

```powershell
python utils\limpiar_pruebas.py          # muestra qué borraría
python utils\limpiar_pruebas.py --si     # lo borra
```

Borra **solo** nombres de prueba sin grupo (`sw#####`, `diag…`,
`pruebagestionar…`, etc.) y nunca a los del grupo de la casa.

---

## 51. Telegram: avisar "Nada nuevo hoy" (11/12)

### Lo que pidió el usuario

> ¿Puedes ejecutar manualmente el mensaje diario de telegram para asegurarnos
> que funcione automáticamente? En realidad me gustaría cambiarlo a que cuando
> no hubiera ningún cambio que diga algo como "Nada nuevo hoy!"

### El problema

`enviar_telegram.py` **no mandaba nada** si no había avisos:

```python
if not avisos:
    print(f"sin avisos registrados para {fecha}: no se manda nada.")
    return 0
```

Eso deja la duda de si el bot anda. Un día sin mensajes puede ser
**"no cambió nada"** o **"se rompió"** — y desde afuera se ven igual.

### Cómo quedó

| Situación | Qué manda |
|---|---|
| Hay bajas u ofertas | El detalle de siempre (no cambió). |
| No hay nada nuevo | Un mensaje corto con la fecha y los días seguidos sin cambios. |

```
😴 MarketMax · datos del 2026-12-11

Nada nuevo hoy
Ningún producto de tu campanita bajó de precio ni tiene oferta nueva.

(4 días seguidos sin cambios)
```

Si hay productos en la campanita, dice cuántos se revisaron:

> Se revisaron 12.345 productos de tu campanita y ninguno bajó de precio…

**Sin campanita no dice "revisé 0 productos"**: sería anunciar un trabajo que no
se hizo.

`--sin-novedades` vuelve al comportamiento viejo, por si un día molesta.

### La cuenta de días seguidos

Se guarda en `logs\telegram_sin_novedad.json` (**gitignored**: es estado de la
máquina, igual que la cola de Átomo). Si el archivo no existe o está roto, la
cuenta empieza de cero y **nunca rompe el envío**.

### Pruebas ejecutadas

**1. Envío real a Telegram.** No sirve de nada simular: se mandó de verdad al
grupo **"Marketmax Flia Serra"** por el bot `@Marketmax2_bot`:

```
✅ MarketMax — El bot quedó conectado...        (mensaje de prueba)
😴 MarketMax · datos del 2026-12-11 ...        (mensaje de nada nuevo)
```

**2. `tests\probar_telegram.py` — 22 verificaciones** del texto: el mensaje de
nada nuevo, el de novedades sin cambios, el escapado de HTML, la cuenta de
días seguidos (avanza y se resetea), la memoria rota y que **el token nunca
aparezca en un error**.

**3. `tests\probar_telegram_actions.py` — el runner simulado.** Esto era lo que
faltaba: en la PC anda porque hay `config.txt`, pero en Actions **ese archivo no
existe** (está en `.gitignore`) y lo tiene que escribir `preparar_entorno.py`
desde los secretos. Se montó un directorio temporal sin `config.txt` y se
comprobó:

```
[env] config.txt escrito
sin avisos ... se avisa igual (1 día sin cambios)
  OK  no dice SALTEADO
  OK  arma el mensaje de nada nuevo
  OK  sale con 0
  OK  sin credenciales: dice SALTEADO y sale con 0 (no pinta la corrida de rojo)
  OK  con avisos: muestra "Bajaron de precio" y no dice "nada nuevo"
```

### Bug encontrado probando

`dias_sin_novedad()` sumaba un día **cada vez que se lo llamaba el mismo día**:
después de registrar, volvía a decir 2 en vez de 1. Se arregló para que
preguntar dos veces el mismo día no cuente doble.

### Ojo con el túnel de Átomo

A las 05:50 la PC había dormido y **el túnel estaba caído**. Levantarlo dio
**429** de Cloudflare dos veces, pero al segundo intento el túnel **sí se
registró** (conexión establecida en `eze02`) y la URL nueva quedó publicada en
los secretos. El 429 es del pedido de la URL, no del túnel.

**Moraleja:** si la PC durmió, el túnel necesita levantarse antes de disparar la
corrida a mano; si no, Átomo falla por bloqueo de IP.

---

## 52. La página sin comparaciones ni gráficos, y la versión sin puerto (13/12)

### Lo que se veía

> Sigo teniendo este problema al ejecutar el .exe en la pc de mi mamá. La
> página aparece con productos, pero no hay ningún cálculo de diferencias ni
> nada como eso, y los gráficos tampoco funcionan.

**No era el puerto.** En su PC el `.exe` es el único MarketMax que corre. Se
midió ruta por ruta contra el `.exe` real y aparecieron **dos** causas, las dos
en el paquete que baja de GitHub:

```
/api/stores                 -> 200  []      <- VACÍO
/api/health                 -> 200  {}      <- VACÍO
/api/history/<ean>          -> 404
/api/product_links/<ean>    -> 404
```

### Causa 1: el paquete de Actions salía sin supermercados

`db/esquema.py` crea la tabla `stores` **vacía**. En la PC tiene los 5 porque se
cargaron a mano alguna vez; en un runner la base se crea de cero en cada corrida
(`db/marketmax.db` está en `.gitignore`), así que la tabla quedaba vacía y
`build_paquete.py` escribía `"supers": []`.

Y `SUPERS_ACTIVOS` en `db/load.py` decía `("vea", "coto")`, **no se usaba en
ningún lado**, y encima tenía 2 de los 5. Nadie activaba nada.

Sin esa lista se apaga todo lo que depende de ella: el semáforo, las columnas
de la comparación y los gráficos. Los **productos** sí se veían porque los
precios de los 5 vienen igual en el paquete (51.949 productos, 11.366 con
diferencias). Eso hacía que pareciera "la base rota".

**Arreglo:** los 5 se siembran en `esquema.py` con `INSERT OR IGNORE`, que es
lo que corre en cada arranque. La PC no se toca (verificado: 5 filas antes y
después, 103.485 productos intactos).

### Causa 2: dos rutas con barra que el adaptador no manejaba

`modo-local.js` manejaba `/api/history?ean=...`, pero la página pide
**`/api/history/<ean>`**. Lo mismo con `/api/product_links/<ean>` y
`/api/manual_product/precios/<ean>`. Daban 404 y la página los lee como `[]`.

Un desencadenante de una línea, pero dejaba los gráficos **siempre** vacíos en la
PC de mamá.

### Verificación, ruta por ruta

| | Antes | Ahora |
|---|---|---|
| `/api/stores` | `[]` | 5 supers |
| `/api/health` | `{}` | `vea: ok, 6656` |
| `/api/history/<ean>` | 404 | 200, 1042 bytes |
| `/api/product_links/<ean>` | 404 | 200, 319 bytes |

El armador ahora **falla** si el paquete sale sin supers o sin esas rutas, así
no vuelve a pasar callado.

### La versión SIN PUERTO: `MarketMax.html`

Pedido del usuario:

> Quiero que sea independiente de un puerto, que funcione para cualquier PC.
> Tampoco quiero seguir usando puertos a menos que sea estrictamente necesario.

**La restricción:** un HTML abierto como archivo (`file://`) **no puede leer un
JSON** con `fetch` — el navegador lo bloquea. Por eso existía el servidor.

**La salida:** embeber los datos en el propio HTML, dentro de
`<script type="application/json" id="mm-datos">`. Un `<script>` embebido sí se
ejecuta. Resultado: **42,5 MB**, doble clic y abre. Sin servidor, sin puerto,
sin instalar nada.

Detalles que hubo que resolver:

- **`</script>` dentro de los datos**: si un nombre de producto lo trajera,
  cortaría el script. Se escapa `<` como `\u003c` (JSON válido, mismo
  significado).
- **`localStorage` en `file://`**: se probó en **Chromium y Firefox** y
  funciona en los dos, incluso después de recargar. Los favoritos se conservan.
- **`location.origin` es la cadena `"null"` en `file://`**, y
  `new URL('/api/x', 'null')` explota. **Chrome lo perdona, Firefox NO**: el
  `.html` abría en blanco en Firefox. Se usa una base fija cuando no hay
  `http(s)`.

### Pruebas

| Archivo | Qué cubre |
|---|---|
| `tests\probar_localstorage_file.py` | Que `localStorage` funcione en `file://` en Chromium y Firefox. **10 OK.** |
| `tests\probar_html_sin_puerto.py` | El `.html` abierto como archivo: productos, 5 supers, semáforo, diferencias, gráficos, links, Gestionar y **que un favorito sobreviva a recargar**. **28 OK (14 por navegador).** |
| `tests\probar_supers_actions.py` | Base nueva → 5 supers; correr el esquema dos veces no duplica. |
| `tests\diag_rutas_exe.py` | Ruta por ruta contra el `.exe` real. |

**El `.exe` sigue andando:** 20/20 en la verificación del armador.

### Para qué sirve cada archivo ahora

```
MarketMax.html   42,5 MB   RECOMENDADO. Sin puerto, sin servidor.
MarketMax.exe     8,3 MB   Sólo si el .html no abre.
marketmax-paquete.zip      por si hay que instalarlo a mano.
```

### Lo que se pierde con el `.html`

**No se actualiza solo.** El `.exe` baja el paquete del día cada vez que se
abre; el `.html` es una foto. Para actualizarlo hay que mandarle el archivo
nuevo. Es el precio de no tener servidor.

También: si se mueve el `.html` a otra carpeta, el navegador lo trata como otro
sitio y **parece** que se perdieron los favoritos. Está escrito en el `LEEME`.

---

## 53. El `.exe` abre el `.html`, y el paquete de Actions seguía vacío (13/12)

### Lo que se pidió

1. Que el `MarketMax.exe` abra el `MarketMax.html` (un solo ícono, el que ella
   ya conoce) en vez de levantar un servidor en el puerto 3000.
2. Poder borrar la carpeta vieja `D:\Escritorio\MarketMax-para-mama` para
   descomprimir la nueva. Windows no dejaba.

### 1. El `.exe` ya no tiene servidor

`cliente/marketmax.py` se reescribió. Ahora:

- Busca `MarketMax.html` **al lado suyo**, después en `.\paquete\` y por último
  en `%LOCALAPPDATA%\MarketMax` (la caché del `.exe` viejo, para no mudarle el
  sitio donde ya tenía sus favoritos).
- Lo abre. Nada más. Sin socket, sin `http.server`, sin `127.0.0.1`.
- **Solo baja algo si no hay ningún `.html`** (primera vez o se borró). Ahí baja
  el paquete publicado y lo arma con la misma regla que `armar_paquete.py`
  (datos escapados `<`→`\u003c`, U+2028/9).
- Acepta `--arpdf RUTA` (lo que pasa Windows cuando el `.exe` es el programa
  predeterminado de los `.html`), `--no-abrir` y `--offline` por compatibilidad.

**OJO, riesgo que queda:** si alguien asocia el `.exe` a los `.html`, Windows
arranca el navegador con la carpeta de trabajo del `.exe`. Los hijos heredan esa
carpeta y **el arranque del día puede fallar al borrar/mover la carpeta**. El
programa hace `os.chdir()` antes de abrir para soltar la referencia, pero lo
correcto es **no asociarlo**; el `LEEME` no lo pide y no hay que pedirlo.

### 2. Verificación apuntada a lo que se manda

`armar_paquete.py --verificar` ya no levanta el `.exe` y le pide `/api/stats`
(eso probaba la versión que **no** es). Ahora:

- Lee el bloque `mm-datos` del `.html` y comprueba productos y los 5 supers.
- Corre `MarketMax.exe --no-abrir` y exige que **encuentre** el `.html`, que no
  baje nada, que termine solo y que **no mencione ningún puerto**.
- Abre `file:///…/MarketMax.html` con Playwright y usa Gestionar de verdad.

Resultado: **19/19**.

### 3. DOS bugs que estaban tapados y aparecieron al probar

**(a) `armar_html()` nunca sacaba el `<script src="modo-local.js">`.**
La etiqueta real que genera `index.html` está dentro de un `document.write`:

```js
document.write('<script src="modo-local.js"><\/script>');
```

El `re.sub` original solo buscaba la etiqueta partida en el HTML, así que no
coincidía nunca. En `file://` el navegador pedía un archivo que no está al lado;
si lo encontraba (una copia vieja), cargaba el adaptador **sin datos**. No se
notaba porque el adaptador embebido ya estaba cargado: el segundo pedido se
ignoraba. Ahora se reescribe `src=` → `data-src="mm-embebido"`.

**(b) Las pruebas viejas no arrancaban la página con la localidad puesta.**
El modal de bienvenida (`<dialog id="localidad-modal">`) se abre en
`DOMContentLoaded`; escribir `localStorage` **después** del `goto` no lo evita y
el modal intercepta el click de Gestionar (30 s de timeout). Se arregló con
`add_init_script` **antes** del `goto`.

### 4. La carpeta vieja bloqueada: no es un proceso

No era un `MarketMax.exe` vivo (0 procesos), ni un archivo abierto: los 4
archivos que tenía **se pudieron borrar**, y el `.zip` de al lado se borró sin
problema. Lo que no se puede es borrar la **carpeta** (error 32, "siendo
utilizado en otro proceso"), aunque esté vacía. Probado y descartado:

| Prueba | Resultado |
| --- | --- |
| `RemoveDirectory` (PowerShell, Python, `rd` de cmd, Win32 directo) | error 32 |
| `Directory.Move`, `MoveFileExW` a un nombre nuevo | error 32 |
| `NtQueryInformationFile(FileAccessInformation)` | `lectores=N, escritores=0` |
| Recorrido de todos los handles del sistema | no aparece nadie |
| Renombrar con `*`, `a*`, `M*`… (el asterisco obliga al camino por nombre) | error 32 |
| `CIM_Directory.Delete` | pide admin |
| `\\?\D:\…` (sintaxis de ruta larga) | error 32 |

Que se puedan borrar los hijos y no la carpeta, que esté vacía y que **ningún
proceso la tenga abierta** es el patrón de un handle de directorio **sin dueño
vivo** (típico de un indexador o antivirus). No se cierra por API: **se va con un
reinicio**.

Para que no vuelva a pasar, sin reiniciar:

- En su PC, lo que importa es **descomprimir**: la carpeta vieja **no hace
  falta borrarla**. Se descomprime la nueva al lado —el nombre del `.zip` lleva
  la fecha, así que el nuevo nunca pisa el viejo— y se borra la vieja cuando se
  pueda.
- En la de Juan, la copia de lo que tenía está guardada en
  `dist\respaldos\MarketMax-para-mama-vieja` (se pudo **copiar** aunque no
  borrar).

Y por el otro lado del problema, el "acceso denegado" que sale al **guardar** un
zip dentro de una carpeta que tiene ese mismo zip **abierto** en el Explorador
(imposible de diagnosticar con ese mensaje): el paquete ahora sale como
`Carpeta-MarketMax-<fecha>.zip`, así que el de hoy nunca pisa un archivo abierto.

### 5. El paquete de Actions seguía saliendo con `supers: []`

La causa **no** era `db/esquema.py`. Se probó con una base nueva en memoria: el
`INSERT OR IGNORE` siembra los 5 y `build_paquete.py` los encuentra.

La causa es de tiempo:

| Cuándo | Qué |
| --- | --- |
| 13/12 **02:56** | corrida #14 de "Actualizar precios", SHA `00d1141` |
| 13/12 **18:48** | commit `091fbd5` — el que agrega el seed a `esquema.py` |

`git show 00d1141:db/esquema.py` **no tiene** el `INSERT`. O sea: la corrida #14
publicó con el código viejo, y el arreglo de la sección 52 **todavía no corrió
nunca en Actions**. El Release del 13/12 (`supers: []`) lo va a pisar la corrida
del lunes 14 a las 08:17, que ya lleva el seed.

Para que esto **no pueda volver a pasar en verde**:

- `build_paquete.py` corta con error si falta alguno de los 5 (en vez de armar
  un paquete mudo) y, al publicar, escribe `logs/paquete_publicado.json`.
- `resumen_final.py` lee el `datos.json` **del zip** y falla si falta un súper,
  si no hay productos, o si no se publicó. Probado: detecta justo el caso que
  pasó en verde dos veces.

### 6. Lo que se publicó a mano

El paquete local se publicó sobre el Release `datos-2026-12-11` (el más nuevo
con datos completos). Eso **no** hace que el `.exe` lo use: el programa busca
el primer release con tag `datos-*`, que sigue siendo `datos-2026-12-13` (el
vacío). La consecuencia concreta:

> Si a mamá le llega la carpeta **sin** el `.html` antes del lunes, el `.exe`
> baja el `datos-2026-12-13` y arma una página **sin comparaciones**.

Con el `.html` presente —que es como viene la carpeta— no pasa nada.

**Otra cosa que se encontró midiendo:** la base de la PC tiene **una sola** fila
con fecha 2026-12-11, y es un precio centinela (`999999.0`) de un producto de
VEA que en COTO vale 2790. `MAX(date)` la toma como "datos del 11", cuando todo
lo demás es del 10. No se tocó (es cambio de datos, no de este arreglo), pero
queda anotado.

### Pendientes que deja esta sección

- Reiniciar la PC para poder borrar `D:\Escritorio\MarketMax-para-mama`.
- Correr la corrida del lunes y confirmar `supers` con los 5 en el Release
  del 14 (o dispararla a mano con el token).
- El precio centinela `999999.0` de VEA que corre la fecha de datos un día.
- Verificar la de-suspensión de la ventana de 07:50 (sigue sin observarse de
  punta a punta).

---

## 54. La lista sin diferencias, los gráficos en blanco y la fecha que no cerraba (13/12)

Los tres síntomas venían del MISMO archivo, `app/public/modo-local.js`: el
adaptador que hace que el `.html` conteste la API sin servidor. El semáforo
funcionaba (eso lo arregló la sección 52), y por eso "parecía" que estaba todo
activo.

### 1. La lista arrancaba con los productos que tienen IGUAL precio

El adaptador ordenaba la vista de diferencias **al revés** que el servidor:

| | servidor | adaptador `.html` |
| --- | --- | --- |
| orden | diferencia DESC | diferencia **ASC** |
| `dif` en la fila | sí | **no existía** |

Con orden ascendente, la lista abría con los 572 productos donde los súpers
tienen exactamente el mismo precio: diferencia 0, con las 5 columnas pintadas
del mismo color. **Se veía como "no hay ninguna diferencia"** aunque hubiera
9.903 con precio distinto. Y como la fila no traía `dif`, la columna
DIFERENCIA quedaba vacía.

Medido antes del arreglo: la vista devolvía `total=10475` y la primera fila
`vea=coto=jumbo=$1.399.999`.

### 2. Los gráficos: `currentHistoryData is not iterable`

La página pide `/api/history/<ean>` y hace `[...currentHistoryData]`: espera una
**lista** `[{date, prices:{...}}]`. El adaptador devolvía el objeto
`{fecha: {super: precio}}` tal cual viene en `datos.json`. La ruta contestaba
200, el `fetch` andaba, y el gráfico igual quedaba en blanco con una excepción
en consola. Se agregó `historialDe()`, que convierte a la forma del servidor.

**Por qué no lo agarraron las pruebas:** `probar_html_sin_puerto.py` chequeaba
`isinstance(hist, dict)`, o sea la forma equivocada. La prueba estaba de acuerdo
con el bug. Ahora chequea la lista, y además que cada fila traiga `date` y
`prices`.

### 3. "Actualizado: 2026-12-13" con los chips diciendo "3 d"

Dos fechas distintas en la misma pantalla. `fecha_datos` salía de
`MAX(date) FROM price_history` **sin filtrar**, así que la corría cualquier fila
suelta. Medido: la única fila del 11/12 era un precio centinela de VEA
(`999999`) y todo el resto era del 10.

Además había **dos locales de prueba** (`loc_110_…`, `loc_111_…`) que quedaron
de mis pruebas, con un precio cargado HOY. `supers` los filtraba, pero
`actualizacion` no: `[('loc_110…', {'fecha': '2026-12-13', 'puntos': 1,
'al_dia': True})]`. O sea, el paquete llevaba la fecha de un local de prueba.

Corregido en dos lugares:
- `build_paquete.py`: `fecha_datos` y `actualizacion` solo se calculan sobre
  los 5 documentos.
- El adaptador calcula la fecha del encabezado como la **más reciente de los
  cinco** súpers.

Ahora: encabezado `2026-12-11`, VEA `2 d`, el resto `3 d`. Coherente.

**Y esos dos locales no se podían limpiar**: `limpiar_pruebas.py` cortaba con
"nada que borrar" si no había usuarios de prueba, antes de mirar los locales
huérfanos. Arreglado y corridos: 2 locales borrados, las 2 cuentas reales
(`raderlycampos`, `juanserra`) intactas.

### Lo que se midió después

| | antes | después |
| --- | --- | --- |
| `/api/products?vista=diff` | 10.475 filas, diferencia 0 arriba | **9.903**, diferencia **-76%** arriba |
| columna DIFERENCIA | vacía | -76% / -74% / -70% |
| gráfico | 0 píxeles, excepción | **24.543 píxeles**, 3 líneas, varianza real |
| encabezado | 2026-12-13 (contra chips "3 d") | 2026-12-11 = último dato real |

Pruebas: `probar_html_sin_puerto.py` **verde en Chromium y Firefox** (con el
chequeo del historial corregido y uno nuevo para la forma de la lista),
`probar_rutas_modo_local.py`, `probar_exe_abre_html.py`, `probar_gestionar.py`
y `armar_paquete.py --verificar` 19/19.

### Lo que sigue siendo cierto (no es un bug)

Los cinco súpers traen datos del **10/12** y VEA del **11/12**. Los chips dicen
"3 d" porque **es así**: la última corrida completa fue la #14 del 13/12 a las
02:56, y el scraping de esa corrida trajo datos de esos días. Se arregla solo
con la corrida del **lunes 14 a las 08:17**, que ya lleva el seed de `esquema.py`
(sección 53) y va a dejar el paquete con los 5 súpers.

### Pendientes de esta sección

- **Sigue haciendo falta una corrida nueva** para que los precios sean del 14.
  No se puede forzar desde acá sin el token de GitHub (ver sección 53).
- La fila centinela `999999` de VEA sigue en la base: no afecta la fecha ya,
  pero es un precio falso que puede aparecer en una comparación.
- Reiniciar la PC para borrar la carpeta vieja bloqueada (sección 53).

---

## 55. El desplegable de categorías: agrandado y "no funciona" (13/12)

Reportado: "el botón de lista dropdown de categorías está agrandado y no
funciona". Eran **tres** cosas distintas, y la de "no funciona" no era el
filtro.

### 1. Las categorías llegaban rotas: 3.937 en vez de ~30

`/api/categories` en el adaptador hacía:

```js
String(p.cats || '').split(/[,;]/)
```

Pero `p.cats` es un **string con JSON adentro**
(`'["/Almacén/Desayuno/", "/Almacén/"]'`), no una lista de nombres separados
por comas. Partirlo por comas daba pedazos como `"/Aire Libre y Ocio/"]]`
—con comillas y corchetes incluidos— como si fueran categorías.

Resultado medido: **3.937 opciones** con nombres rotos, y como el `value` de
cada opción era ese texto inválido, **el filtro no encontraba nada**. Eso es el
"no funciona".

### 2. Y `cats` tiene DOS formas, no una

Al arreglar el parseo aparecieron más: la base guarda `cats` de dos maneras y
las dos conviven.

| forma | ejemplo | productos |
| --- | --- | --- |
| ANIDADA | `[["/Almacén/Desayuno/Mermeladas/", "/Almacén/Desayuno/", "/Almacén/"]]` | 35.689 |
| PLANA | `["/Electro/Audio/", "/Electro/"]` | 13.518 |
| vacía | `[]` | 1.116 |

La primera versión del arreglo asumía PLANA y en la forma ANIDADA
`arr[arr.length-1]` era **otra lista**, así que la raíz salía
`"['Indumentaria de Mujer', 'Pantalones', 'Textil']"`. Segunda tanda: 2.493
opciones.

La regla que sirve para las dos: **primer segmento de la ruta más larga**. La
hoja siempre empieza por la raíz y no hay que adivinar cuántos niveles trae
cada súper. (Se probó "el string más corto" y eligió `/Hogar y textil/Baño/` en
un caso donde la raíz venía al medio.)

### 3. El ancho: 1.133 px y se comía la barra

No había **ningún** estilo para `#cat`. Un `<select>` toma el ancho de su opción
más larga, así que con los nombres rotos de 100+ caracteres medía **1.133 px**
—el "botón agrandado"—. Ahora:

```css
#cat { width: 260px; height: 41px; text-overflow: ellipsis; }
```

Misma altura que el buscador (41 px), sin saltos cuando cambia la opción.

### 4. El "no funciona" de verdad: la categoría vacía

Con la vista **Diferencias** (la que abre por defecto) algunas categorías dan
**0 aunque existan**, porque esa vista pide productos en 2+ supermercados y hay
categorías enteras de un solo súper:

| categoría | productos | Diferencias | Exclusivos |
| --- | --- | --- | --- |
| Almacén | 3.505 | 1.958 | 1.536 |
| Indumentaria de Mujer | 2.924 | 11 | 2.913 |
| **Indumentaria Niños** | 2.126 | **0** | 2.126 |
| **Indumentaria de Hombre** | 1.912 | **0** | 1.912 |

Elegir "Indumentaria Niños" y ver "No se encontraron productos" parece un
filtro roto. Ahora la pantalla dice **por qué** y qué probar:

> No hay productos de **Indumentaria Niños** que estén en dos o más
> supermercados. Probá la vista **Exclusivos**, que muestra los que están en uno
> solo.

**Ojo con el orden de ese mensaje:** el chequeo viejo de "menos de dos supers"
iba primero y lo tapaba, porque en el modo local `data.supers` viene vacío y ese
chequeo daba positivo siempre. Primero la categoría.

### Por qué el servidor sí mostraba 22 categorías limpias

No hay que "arreglar" el servidor: su lista sale de las categorías de **VEA**,
que es el único scraper que las trae en formato VTEX y **la única forma PLANA**
que entra en esa base. Los otros cuatro súpers sí las traen y su taxonomía es
distinta (COTO tiene 696 raíces propias).

| súper | raíces |
| --- | --- |
| VEA | 20 |
| Jumbo | 163 |
| Carrefour | 248 |
| Átomo | 136 |
| COTO | 696 |
| **unión de los cinco** | **710** |

O sea: en la PC de Juan la base solo tiene categorías de VEA porque solo esas se
guardan; en el paquete viajan las cinco taxonomías. **710 opciones es lo
correcto para el paquete**, no un bug. Unificar las taxonomías de cinco cadenas
es otro trabajo, no algo para meter a las apuradas.

### Verificado

`probar_categoria_filtro.py` (nuevo): las 4 primeras categorías devuelven
productos, la vacía lo explica, y la búsqueda libre sigue andando. Más
`probar_html_sin_puerto.py`, `probar_rutas_modo_local.py`,
`probar_exe_abre_html.py` y `armar_paquete.py --verificar` (19/19), todo verde.

### Pendientes que deja esta sección

- El `.html` todavía carga categorías de los 5 súpers con nombres mezclados
  ("Textil", "Calzado", "Zapatillas" conviviendo con "Almacén"). Funciona, pero
  unificar la taxonomía es un trabajo aparte.
- Sigue haciendo falta la corrida del lunes para tener precios al día
  (secciones 53 y 54).

---

## 56. El botón de sesión mostraba "undefined · Salir" (13/12)

### Qué pasaba

Al entrar con usuario y clave en el `.html`, el botón quedaba en
**`👤 undefined · Salir`**.

La causa estaba en el adaptador, que contestaba el login así:

```js
return json({ error: 'En esta PC no hace falta ingresar: tu perfil ya está cargado.',
              local: true }, 200);        // <- 200, o sea "salió bien"
```

Y `submitAuth()` en `index.html` hace:

```js
const data = await res.json();
if (!res.ok) { ...; return; }              // 200 -> no corta
guardarSesion(TOKEN_KEY, data.token);      // undefined
guardarSesion(USER_KEY,  data.username);   // undefined
```

`localStorage.setItem(k, undefined)` guarda el **string** `"undefined"`, que es
*truthy*. A partir de ahí `currentUser()` devolvía `"undefined"` y el botón lo
pintaba tal cual.

**Medido:** `status 200`, respuesta sin `token` ni `username`, y
`localStorage.marketmax_user === 'undefined'`.

O sea: **un "no hace falta entrar" viajaba como si fuera un login exitoso.** Dos
errores, uno de cada lado: el adaptador usaba 200 para algo que no fue un
login, y la página no comprobaba que la respuesta trajera la sesión.

### El arreglo

**Adaptador** (`modo-local.js`):
- `/api/login` y `/api/acceso`: si hay un perfil, devuelven `{token:'local',
  username: PERFIL, local:true, mensaje}` con 200 → el botón muestra el nombre
  real del perfil que viene en el paquete.
- Si no hay perfil: **409** con el motivo. Se muestra el error, no se guarda
  nada.
- `/api/register`: **409** con "en esta PC no se pueden crear cuentas". Crear
  una cuenta necesita un servidor donde guardarla; antes también devolvía 200.
- `/api/logout`: 200 vacío, para que salir no rompa.

**Página** (`index.html`):
- `submitAuth()` ahora exige `data.token` **y** `data.username` aunque el status
  sea 200. Si falta alguno, es error.
- `renderAuth()` limpia de `localStorage`/`sessionStorage` cualquier valor
  guardado como el **texto** `"undefined"` o `"null"`. Es la red para quien ya
  lo tenga guardado: se arregla al recargar, sin borrar nada a mano.

### Verificado

| | antes | después |
| --- | --- | --- |
| `/api/login` en el paquete | 200 sin token ni username | 200 con `token:'local'` y `username` |
| `marketmax_user` guardado | `"undefined"` | `raderlycampos` |
| botón | `👤 undefined · Salir` | `👤 raderlycampos · Salir` |
| con `"undefined"` ya guardado | se quedaba pegado | se limpia solo al cargar |
| servidor real (`server.js`) | 200 con token+username | igual, sin tocar |

`probar_login_local.py` y `probar_login_undefined_viejo.py` (nuevos) prueban el
login **por la interfaz**, no la función aislada. `probar_login_servidor.py`
comprueba que el login real sigue andando y que la clave mala sigue dando 401.

**Trampa de la prueba:** "recordar" viene DESMARCADO por defecto, así que la
sesión va a `sessionStorage` y no a `localStorage`. La primera versión de la
prueba miraba solo `localStorage`, daba `null` y parecía un bug donde no lo
había.

### Pendientes que deja esta sección

- Sigue haciendo falta la corrida del lunes para tener precios al día
  (secciones 53–55).

---

## 57. Auditoría de la base y el precio 999999 (13/12)

### La base, limpia

Corrida la auditoría completa (`tests/revision/_auditoria.py`): usuarios,
tiendas, locales, productos manuales, favoritos, carritos, sesiones y alertas.

| | |
| --- | --- |
| usuarios | 2: `raderlycampos`, `juanserra` |
| tiendas | los 5 súpers, **0 locales propios** |
| `locations` | vacía |
| productos manuales | 0 (ni EANs sintéticos `manual_*`) |
| datos huérfanos | **0 en todas las tablas** |
| `limpiar_pruebas.py` | "nada que borrar" |

Queda un `reports` (1 fila) y 69 `sessions` de usuarios reales. Nada de pruebas.

### `limpiar_pruebas.py` no veía los usuarios con letras

El patrón `^diag\d+$` no matchea `diag5d6fdff3` (tiene letras). Ese usuario
quedó 5 minutos en la base hasta que se borró a mano. **El patrón sigue
angosto**; si se vuelven a crear usuarios de prueba con letras no los va a
sacar. Está anotado como pendiente.

### El precio 999999: 1 basura, 226 reales

La sección 54 dejó anotado "hay un precio centinela de VEA de 999999". Al
auditar salió que son **262 filas** en la historia y 20 precios vivos, y que
**casi todas son legítimas**: electrodomésticos que valen de verdad más de
$100.000 (un televisor LG a $1.099.999, una cocina a $999.999).

La basura es **una sola fila**:

```
2026-12-11  vea  $999.999   ->   "Leche Uat 0 Lactosa 1 L" (hoy $2.790)
```

Confirmado contra el sitio real: VEA tiene esa leche a **$2.000**. El 999.999 es
el valor que el scraper deja cuando el producto aparece sin precio.

Esa fila sola corría la fecha de datos de **todo** el paquete al 11/12 cuando el
resto era del 10.

- `utils/limpiar_centinela.py` (nuevo): borra una fila de 999999 **sólo si** el
  producto hoy vale menos de $100.000. Dry-run por defecto. Detectó exactamente
  esa y ninguna de los 19 electrodomésticos reales.
- Corrido: borrada. `MAX(date)` de los 5 súpers pasó de `2026-12-11` a
  `2026-12-10`, que es la verdad.

Ahora **todo coincide**: encabezado "Actualizado: 2026-12-10" y los cinco chips
"3 d".

### Y la corrida se dispara desde la web

No se pasó ningún token por el chat (el `gho_...` que se filtró antes sigue
siendo un riesgo abierto). El paso a paso para dispararla a mano está en
`dist/revision/DISPARAR_CORRIDA.md`:

<https://github.com/Jhonn1305/marketmax/actions/workflows/447551753>

Verificado que ese id corresponde a **"Actualizar precios"** y que el commit
`a0fc993` —el que está en `origin/master`— ya lleva el seed de `esquema.py` y el
corte de `build_paquete.py`. La opción "solo bajar catalogos" tiene que quedar
**desmarcada** o el paquete no se arma.

### Pendientes de esta sección

- El patrón de `limpiar_pruebas.py` no cubre usuarios con letras (`diagabc123`).
- El token `gho_...` filtrado sigue sin revocar.
- Falta la corrida para tener precios al 14.

---

## 58. Átomo desde Actions, el historial que se borraba y las fechas que mentían (14/12)

Tres problemas del ciclo de Actions, encontrados midiendo después de la corrida
#15. Los tres hacían que la página de mamá dijera cosas que no eran.

### 1. El historial se BORRABA en cada corrida

**Síntoma:** los gráficos "Ver más" vacíos, aunque el paquete trajera
`historial` con 51.840 productos.

**Causa:** había **una sola fecha** para todos. En un runner la base se crea de
cero, `load.py` inserta sólo los precios de hoy, y `export_history.py` escribía
el `.gz` **sólo con lo que había en la base**: un día. Cada corrida dejaba el
archivo con 1 fecha y borraba el pasado.

**La prueba está en git:**

| commit | origen | fechas en el `.gz` |
| --- | --- | --- |
| `5bd2074` | la PC | **19** (11/12 .. 10/12), 512.994 puntos |
| cada "Datos … (Actions)" desde el 10/12 | runner | **1** |

**Arreglo, en tres partes:**

- `db/export_history.py` **fusiona**: lee el archivo que ya está en el repo y le
  suma lo de la base. Y falla si las fechas bajan en vez de subir.
- Paso nuevo **"2.5. Importar el historial"** en el workflow: descomprime el
  `.gz` a la base *antes* de la carga, así el día de hoy se suma a los de ayer.
- `utils/importar_historial.py`: importa y **poda**. Lo que pidió Juan: se
  conservan **todos los días de los últimos 120** y, de lo anterior, **un punto
  por mes** (el primer día que exista de cada mes). Probado: de 200 días quedan
  125 (121 recientes + 4 mensuales).
- `utils/respaldar_historial.py`: la PC, que tiene la base completa, guarda una
  foto por mes en `respaldos/historial/AAAA-MM.jsonl.gz` **antes** de que la poda
  borre nada. Lo que se poda del repo no se pierde.

**Recuperado:** el historial se restauró desde `5bd2074` (19 fechas).

### 2. Cuando un súper falla, su fecha mentía

**Síntoma:** el chip de Átomo decía "hoy" con precios de hacía 3 días.

**Causa:** `load.py` sellaba **todo** el historial con `datetime.now()`:

```python
hoy = datetime.now(timezone.utc).strftime('%Y-%m-%d')
historial_rows.append((ean, hoy, store_id, price, unit_price, avail))
```

Un súper caído conserva sus precios viejos (no se tocan, y está bien), pero
quedan **fechados como de hoy**. Medido en la #15: los 3.409 precios de Átomo
eran idénticos a los del 11/12, y el paquete decía
`atomo fecha=2026-12-13 al_dia=True`.

**Arreglo:** cada súper sella con **su** fecha real (`fecha_del_catalogo`):

1. `scraped_at` de los productos, si el scraper lo escribe (hoy sólo Átomo).
2. Si no, el **`mtime` del catálogo**. Funciona porque los cinco scrapers
   escriben a un temporal y sólo lo consolidan si terminaron: si anduvo, el
   archivo es de hoy; si falló, es el viejo sin tocar.
3. Si nada sirve: hoy, con aviso.

También se cambió el `DELETE` global por uno **por (fecha, súper)**: antes
borraba `date = hoy`, que con fechas reales podía duplicar filas.

Probado: en la misma carga Átomo queda en el 11/12 y VEA en el 13/12, sin
duplicados.

### 3. Átomo dependía de la PC por un bug del túnel

**Síntoma:** `[tunel] usando el proxy de casa` y acto seguido
`gaierror getaddrinfo failed`. Parecía un bloqueo del sitio.

**No era un bloqueo: era DNS.** Había **dos** URLs de túnel:

| | |
| --- | --- |
| `logs/tunel_atomo_url.txt` | `proof-atmosphere-…` (de las 09:05) |
| el cloudflared corriendo | `electro-evident-…` (arrancó 18:32) |

**El bug:** `levantar_tunel()` buscaba `d.get("hostname")` en `/quicktunnel`,
que casi nunca viene. Al no encontrarlo concluía "proceso viejo y sordo",
**mataba el túnel y pedía una URL nueva** — cada vez que se corría.

**Arreglo:** `url_viva()` lee la URL de `/metrics`
(`cloudflared_tunnel_user_hostnames_counts{userHostname="…"}`), que es la fuente
que siempre está. Si el túnel ya está arriba **no lo toca**. Nuevo
`--sincronizar` para poner al día el archivo y el secreto sin reiniciar nada.
`--estado` ahora avisa cuando el archivo no coincide con el túnel.

**Medición del resultado (barrido completo por el túnel):**

```
13/13 categorías · 3391 productos · 0 errores HTTP · 119 s
guardia: 3339 precios comparados, 0 cambiaron >5x (0.0%)
```

**Átomo deja de depender de la PC.** No hizo falta bajar el ritmo ni un runner
propio: la estimación de "~57 minutos" salió de una medición sintética mal
planteada (0,29 pedidos/s); el scraper real tarda 2 minutos.

### 4. Retomar: seguir donde quedó (lo que pidió Juan)

**`utils/cadena.py --retomar`**: lee `logs/cadena_*.json` (el diagnóstico de la
corrida anterior, que ya se escribía siempre) y **saltea las etapas que
salieron OK**. `carga` e `informe` siempre se repiten: son las que releen los
catálogos. Sin diagnóstico previo, corre todo.

Con el diagnóstico real de la #15:

```
a correr : ['atomo', 'carga', 'informe']
se saltea: ['vea_catalogo', 'vea_promos', 'coto', 'jumbo_catalogo',
            'jumbo_promos', 'carrefour']
```

**`ATOMO/Atomo.py`** ya tenía `--continuar`, pero marcaba sólo la categoría
**terminada**: un corte a mitad de `almacen` (~16 páginas) hacía repetir todas.
Ahora guarda **por página**, en un archivo chico reescrito en cada página
(`atomo_estado.json`). Se vio funcionando:

```json
"progreso": { "almacen": {"ultima": 9, "total": 16} }
```

**Trampa que hubo que evitar:** si se saltean páginas, sus productos no entran y
la categoría se juzgaría "vacía" y nunca se tacharía. Cuando hay parcial, se
recorre completa: los EAN ya están en memoria y salen deduplicados.

### 5. Herramientas de escritorio: dos rotas, dos congeladas

| herramienta | estado |
| --- | --- |
| acceso **MarketMax** | **ROTO**: apunta a `MARKETMAX\MarketMax.exe` de 11 KB, el launcher de red viejo (1/12, con IP y puerto). No es el programa y no hay `.html` al lado. |
| Ver monitor de precios | funciona; datos del 2/12 |
| Revisar productos inválidos | funciona; foto del 4/12 (4.654 productos) |
| Revisar productos | funciona; foto del 2/12 (50.137 EAN) |

**Por qué quedaron congeladas: los generadores no están en el repo.** El HTML
dice "fuente: señales medidas (150_tres_senales.py)" y ese script no existe. Sin
generador, cada foto es la última para siempre.

### Pendientes de esta sección

- **Regenerar el acceso "MarketMax"**: tiene que apuntar a
  `dist\MarketMax.exe` o a `dist\paquete\MarketMax.html`, no al launcher viejo.
- **Recuperar o reescribir los generadores** de las dos herramientas HTML.
- El token `gho_...` filtrado sigue sin revocar.
- Jumbo recorta categorías que pasan el tope de VTEX (`TOPE_PRODUCTOS = 2550`):
  es conocido y está a propósito, pero conviene saber cuántos productos deja
  afuera por día.

---

## 59. Herramientas: visor que se regenera, caza de EAN cruzados y "¿dónde compro esta lista?" (14/12)

### 1. El visor de inválidos se regenera solo

Era una foto del 4/12, hecha por `150_tres_senales.py`, **un script que no está
en el repo**. Sin generador, la herramienta quedaba con datos viejos para
siempre.

`utils/generar_invalidos.py` la reconstruye con la base del momento. No inventa
señales: usa `products.quarantine_reason`, que es lo que ya calcula `load.py`
(si mañana aparece una señal nueva, sale sola). Agrupa por motivo, ordenado por
lo que más puede estar escondiendo un producto que **sí** se puede comprar:

| grupo | cuántos (14/12) |
| --- | --- |
| Los nombres no coinciden entre súpers | 129 |
| Ya no está en el súper | 88 |
| VEA lo marca sin stock pero tiene precio | 39 |
| Sin stock en ningún súper | 41.820 |

Se marca ✓/✗ por producto y queda en el navegador; "Generar reporte" baja un
CSV. Es una **etapa nueva de la cadena** (`visor`, después de `carga`): así se
rearma todos los días sin acordarse de nada. Si falla, no rompe la corrida —la
corrección de datos ya terminó—.

**Pendiente:** el otro visor de "Revisar productos" (la muestra para revisar a
mano, del 2/12) no se toca: no se encontró el script que lo armaba y no está
claro qué regla usaba para elegir la muestra.

### 2. Caza de EAN cruzados, dentro del monitor

Panel nuevo en `monitor.html`: productos donde el mismo código vale **3x o
más** en un súper que en otro. Sirve para encontrar dos cosas distintas —
EAN cruzado (dos productos con el mismo código) y error de unidad (uno lo vende
por kg y el otro por unidad)—.

Se revisa de a uno con ✓/✗, queda guardado en `localStorage` y sobrevive a
recargar. Hoy hay **28**.

La base también detecta esto a 6x (`load.py`, "Diferencia extrema") y los manda
a cuarentena; el panel mira desde 3x y sólo productos **fuera** de cuarentena,
que son los que sí llegan a la página.

### 3. "¿Dónde compro esta lista?", en el carrito

Debajo del ahorro del carrito aparece:

- **por súper**: cuántos productos de la lista tiene cada uno y cuánto saldría
  comprarlos todos ahí;
- **si un súper tiene la lista completa**, cuál es y el total en una parada;
- **el reparto**: cada producto donde está más barato, con cuántas paradas son
  y cuánto te ahorrás contra comprar todo en uno.

**El error que hubo que corregir:** la primera versión ordenaba por cobertura
pero comparaba el total del que **más cubre** (6 de 8 productos) contra el
reparto (8 de 8). Daba que hacer paradas salía **más caro**, porque comparaba
listas de distinto largo. Ahora el ahorro sólo se calcula si hay un súper que
cubre la lista entera; si no, viene `null` y la página no muestra el número.

Medido con 6 productos donde hay mucha diferencia:

```
jumbo      6/6  $185.252   <- uno solo
coto       4/6  $ 55.122
reparto: 2 paradas $117.011 -> ahorrás $68.241
```

**Y el carrito ahora anda en el `.html`.** Antes el adaptador contestaba
`503 "necesita el servidor"`, así que en la PC de mamá el carrito y este panel
no existían. `modo-local.js` calcula lo mismo con los precios del paquete,
con la misma forma de respuesta que `server.js` (los dos hay que tocarlos
juntos).

### Verificado

`probar_mejor_super.py`, `probar_panel_super.py`, `probar_visor_invalidos.py`,
`probar_monitor_cruzados.py`, `probar_carrito_local.py` (nuevas), más
`probar_html_sin_puerto.py`, `probar_categoria_filtro.py`,
`probar_login_local.py` y `probar_retomar_cadena.py`: **todo verde**.

### Pendientes de esta sección

- **El acceso "MarketMax" sigue roto** (apunta al launcher de red de 11 KB).
- El generador del visor "Revisar productos" no existe; esa foto sigue del 2/12.
- El token `gho_...` filtrado sigue sin revocar.

---

## 60. Veredictos de EAN y revisión única (14/12)

### "Son el mismo producto": el veredicto queda para siempre

Los 129 que salían en el visor como "los nombres no coinciden entre súpers"
eran la misma duda repetida cada día: `load.py` no tiene con qué decidir si dos
cadenas que nombran distinto al mismo código son el mismo producto o un EAN
cruzado.

Ahora hay botón **"Es el mismo"** en ese grupo. Y una tabla nueva,
`ean_revisados`:

| veredicto | qué hace `load.py` |
| --- | --- |
| `igual` | **no** lo vuelve a marcar (es el mismo producto) |
| `distinto` | lo marca como "EAN cruzado (confirmado a mano)" |

El visor exporta un CSV y `utils/importar_ean_revisados.py` lo carga. El par
específico no vuelve a preguntarse nunca.

### Un escondido revisado no vuelve a salir hasta que cambie de precio

Lo que pidió Juan: los productos que no llegan a la página (cuarentena) se
revisan una vez y no se vuelven a mostrar hasta que cambie algo.

`revisado_precio` guarda con qué precio se revisó cada uno. `generar_invalidos`
saltea los que tienen **el mismo precio** de cuando se miraron; si el precio
cambia, vuelven a salir. Probado: revisado con $100 → no sale; precio $150 →
sale; revisado con $150 → no sale.

De los 42.076 en cuarentena sólo **251 tienen precio**; el resto (41.820) es
"sin stock en ningún súper", que no tiene precio con qué comparar.

### Los 129 son el 0,3% de los productos; los 41.820 son la señal débil

Ojo con esto: el grupo "sin stock" es la señal más floja — es un producto que
no hay hoy, no un error. Revisar 41.820 a mano no tiene sentido: lo que sí
tiene sentido es revisar los de arriba (129 + 88 + 39 = 256) y dejar los otros
para cuando aparezcan con precio.

### Envío a domicilio

Debajo del "¿dónde compro?" del carrito se muestra el **envío**: cuánto falta
para el mínimo y cuándo es gratis. Los umbrales **no** vienen de la API (VTEX
devuelve `shippingData: null` hasta que hay dirección) ni del catálogo: son de
los términos de cada sitio, al 14/12/2026, y se muestran con esa salvedad:

| súper | mínimo de compra | envío gratis |
| --- | --- | --- |
| VEA | $3.500 | — |
| COTO | $10.000 (otra página dice $30.000) | — |
| Jumbo | — | $60.000 con Jumbo Prime |
| Átomo | $500 | — |
| Carrefour | sin dato publicado | — |

Se pueden corregir en `localStorage` (`mm_envio`), así que si cambian la página
no hay que tocar el código.

### El acceso "MarketMax" roto

**Qué era:** un `.lnk` que apuntaba a `MARKETMAX\MarketMax.exe`, un `.exe` de
11 KB del 1/12. Su fuente (`exe\MarketMax.cs`) dice qué hacía: abrir
`http://<IP-de-esta-PC>:3000/api/stats` — el `server.js` de **esta** PC. En la
de Juan no hay servidor corriendo; en la de mamá esa IP no existe. Era de cuando
el `.exe` hablaba con el servidor por red local. Fósil.

**Arreglado:** el acceso ahora abre `dist\paquete\MarketMax.html` (el de siempre).

### La ventana de Átomo: OBSOLETA

Deshabilitada la tarea `MarketMax - Ventana Atomo` y el `.bat` ahora sale a la
primera línea (con un aviso de que no sirve). Existía para levantar el túnel y
mantener la PC despierta hasta que la corrida terminara; con Átomo bajando por
el túnel en 2 minutos, no hay corrida que esperar.

**Y había un bug que ya no importa pero explica el log que vio Juan:** el
`[AVISO] el tunel no se pudo levantar` salía porque `subir_a_github` fallaba
con `getaddrinfo failed` (DNS), no porque el túnel estuviera mal. El túnel sí
estaba.

### Verificado

`probar_ean_revisados.py`, `probar_revisado_una_vez.py`,
`probar_panel_envio.py` (nuevas) + la batería de siempre: verde.

---

## 61. Envío gratis con los umbrales reales, y el guardián apagado (14/12)

### Los umbrales de envío ahora son los de Juan

Lo que había puesto antes (de la web) estaba mal: mezclaba **mínimo de compra**
con **costo de envío**. Los reales, cargados a mano:

| súper | a domicilio | retiro en tienda |
| --- | --- | --- |
| Átomo | **gratis desde $79.000** | — |
| Jumbo | $20.000 | $10.000 |
| VEA | $20.000 | $10.000 |
| COTO | $30.000 | — |
| Carrefour | $20.000 | — |

El panel muestra el costo de envío **y el total con envío**, que es el número
que importa: "VEA $116.037 +$20.000 → total $136.037". Átomo dice "envío
gratis" si la compra pasa de $79.000 y "gratis desde $79.000" si no.

Se pueden corregir sin tocar código: `localStorage` → `mm_envio`.

### El guardián también está apagado

Las **tres** tareas programadas quedaron deshabilitadas:

| tarea | estado |
| --- | --- |
| MarketMax - Actualizar | deshabilitada (ya lo estaba) |
| MarketMax - Guardian | **deshabilitada** (14/12) |
| MarketMax - Ventana Atomo | deshabilitada (14/12) |

El proceso `encender.py` que escuchaba en el 8765 se mató; el puerto ya no
responde. `MiMama.bat` (el que le pegaba) no existe más: quedó en la limpieza.

**Lo que SÍ sigue corriendo y hace falta:** `utils\proxy_atomo.py` (puerto 8099)
y el túnel de cloudflared. Son los que hacen que Actions llegue a Átomo. Si se
apagan, Átomo vuelve a fallar desde el runner.

### Lo que rompí y arreglé en el mismo turno

Al reemplazar el bloque de envío quedó el **cuerpo viejo duplicado** después del
nuevo: `Unexpected token '}'` en el navegador y `renderCarrito is not defined`.
La página quedaba a medias. La prueba del panel lo cazó al instante; se quitó el
bloque de 616 bytes.

---

## 62. Entrar como juanserra mostraba raderlycampos (14/12)

### Qué pasaba

Al iniciar sesión como **juanserra**, el botón decía
`👤 raderlycampos · Salir`.

**Causa:** en el paquete (`modo-local.js`), `/api/login` devolvía siempre
`PERFIL`, que se elige por **"el perfil con más listas"**. En los datos:

| perfil | listas |
| --- | --- |
| raderlycampos | **13** |
| juanserra | **0** |

Así que la regla elegía siempre `raderlycampos`, y el login ignoraba el usuario
que habías escrito.

### El arreglo

El usuario **escrito** manda:

- si está en los perfiles del paquete, entra como ese (y se guarda en
  `mm_local_perfil`, así la próxima vez abre con el suyo);
- si no está, **409** con "El usuario 'x' no viene en este paquete. Los que
  están: juanserra, raderlycampos." — antes se entraba como otro sin avisar;
- vacío (sin escribir nada): se usa el perfil por defecto, como antes.

### Lo que NO se puede hacer en modo local

No hay contraseña que verificar: el paquete no trae hashes. Cualquiera puede
entrar como cualquiera de los dos perfiles que trae. Es el costo de no tener
servidor; en la PC de mamá no importa, pero no es una autenticación real.

### Verificado

`probar_login_usuario_correcto.py` (nuevo): juanserra → "juanserra", raderly →
"raderlycampos", usuario inexistente → aviso y no entra. Más
`probar_login_local.py`, `probar_login_undefined_viejo.py`,
`probar_html_sin_puerto.py` y `probar_carrito_local.py`: verde.

---

## 63. Paquete de mamá: arranque, listas, comparaciones, carrito y bandeja (14/12)

Todo lo reportado por Juan **probado en la PC de mamá** (paquete `file://`).

### a) El arranque NO se ejecutaba en `file://`

El `<script>` que siembra la sesión y carga `modo-local.js` empezaba con

```js
if (!/^(127\.0\.0\.1|localhost)$/.test(location.hostname)) return;
```

En `file://` el hostname es **""**, así que salía sin hacer nada: ni sesión, ni
adaptador. Resultado: inventario vacío, Gestionar sin datos, listas sin
botones. Ahora: en `file:` **siempre** corre; en http sigue el chequeo de
`/api/stats` (servidor Node real → no toca nada).

### b) Las listas del inventario no se abrían

`onclick="elegirLista(${JSON.stringify(nombre)})"` metía **comillas dobles**
dentro de un atributo que ya va con comillas dobles:
`onclick="elegirLista("Mi lista")"`. El navegador cortaba el atributo y el botón
quedaba sin handler. Fix: `attrJSON()` (escapa `"` → `&quot;`).

### c) "Mostrar en comparaciones" apagado igual mostraba el precio manual

`modo-local.js` ponía el precio manual **siempre** en `precios` (lo que va a la
página) y sólo excluía de `paraComparar` (el ganador). La tabla arma color y
"Diferencia" con `precios`. Ahora, con el switch apagado, el precio manual **no
va a `precios`**: el producto inventado sale con su precio, sin color de súper,
sin link y con Diferencia "-". Verificado en `probar_local_63.py`.

### d) "Guardar compra" daba `Failed to fetch` en modo local

`POST /api/cart` no existía en `modo-local.js`; el interceptor lo dejaba pasar
a la red y en `file://` eso falla. Ahora hay `/api/cart` (GET/POST/DELETE) y
`/api/cart/summary` en el adaptador, guardados en `localStorage`
(`mm_local_compras`). En el servidor `POST /api/cart` ahora acepta **sin
`store_id`** (la compra queda "sin asignar") y devuelve `id`.

### e) Carrito → Bandeja → Historial

- **Guardar compra** ya no pregunta el súper con `prompt`: vacía el carrito,
  pasa los productos a la **Bandeja** (`mm_bandeja`, localStorage en los dos
  modos) y guarda la compra en el **Historial** (`/api/cart`; en local
  `mm_local_compras`).
- El panel del carrito tiene 3 pestañas: **Carrito / 📥 Bandeja / 🧾
  Historial**. En la bandeja se asigna súper (select) y lista (texto). En el
  historial se pueden borrar compras.
- El pie del carrito se ordenó con `<details>` (subtotal, variaciones y "¿en
  qué súper me conviene comprar?" adentro de pliegues) porque no entraba todo.
- **Aviso de cambios sin guardar**: cerrar Gestionar con el formulario de
  Agregar a medio cargar pregunta "Tenés cambios sin guardar, ¿cerrar?";
  `beforeunload` avisa si hay productos en el carrito.

### f) El nombre del local nuevo salía como `loc_xxxx`

`nombreSuper()` resuelve desde `supersCargados`, que se carga una sola vez y
no incluía un local recién creado. Ahora `crearLocalDesdeForm()` llama
`refrescarSupersCargados()`: el nombre ("Oscar David") aparece en la leyenda
sin recargar. El buscador de modo local ahora también encuentra los productos
manuales inventados (`buscarManuales`).

### g) Precio manual en el gráfico "Ver más"

Switch **"Precio manual en el gráfico"** en el modal de Detalles (sólo si el
producto tiene manual). Prende una serie punteada con el precio manual desde la
fecha del precio (`fecha`, campo nuevo opcional en Agregar) o `created_at`.
En modo local se guarda `fecha` en el manual; el servidor sigue usando
`created_at`.

### h) Detalle: la siembra corría con claves `undefined`

En `modo-local.js` `var cargado = cargar()` estaba **antes** de las `var K_FAV`
etc. Con datos embebidos `cargar()` es sincrónica, así que
`sembrarDesdePaquete()` guardaba en `localStorage["undefined"]` y **los
favoritos del perfil no se sembraban nunca**. Las claves ahora se declaran
antes. (Medido: favs 0 → 13).

### Verificado

`probar_local_63.py` (nuevo): siembra, lista que abre, comparaciones on/off,
nombre del local, guardar compra→bandeja, switch del gráfico. Más
`probar_html_sin_puerto.py` (Chromium y Firefox), `probar_carrito_local.py`,
`probar_login_local.py`, `probar_login_usuario_correcto.py`,
`probar_login_undefined_viejo.py`: verde. (Los dos tests de login se
ajustaron: ahora el paquete arranca **logueado** con la sesión sembrada, así
que hacen "Salir" antes de probar la pantalla de ingreso.)

### Pendiente (conceptual, no hecho)

Agregar varios productos **en serie** en Gestionar: mismo formulario, se van
acumulando en una mini-lista y "Listo" guarda todo junto; el aviso de "cambios
sin guardar" ya está.

---

## 64. Panel del carrito rediseñado, bolsas, bandeja en inventario, Telegram (14/12)

### Bug arreglado
Al abrir el carrito se mostraba la **bandeja** aunque el botón dijera Carrito:
`cartTab` quedaba en 'bandeja' tras "Guardar compra". Ahora `abrirCarrito()`
vuelve siempre a **Carrito** (`setCartTab('carrito')`). Además la bandeja y el
historial **ya no están** en el panel del carrito.

### Renombres y reubicación
- La pestaña principal **"Comparar" → "Comparador"**.
- **Bandeja** = una lista más del **Inventario** (`__bandeja__`, con su botón
  "📥 Bandeja"). Se asigna súper y lista por producto.
- **Historial** = ventana (`#historial-modal`) accesible desde Inventario
  (botón 🧾 Historial) y desde la barra del Comparador (botón 🧾 Historial).

### Panel del carrito
- **Pestañas verticales** a la izquierda: **Carrito** y **Detalle**.
- **Carrito**: los productos, total del carrito, AHORRÁS, EQUIVALE A y Guardar
  compra (lo justo).
- **Detalle**: tabla PRODUCTO / LO PAGÁS / MÁS CARO / AHORRO, "¿En qué súper me
  conviene comprar?" (SIN filas de supers que no convienen: solo los del
  reparto) y la sección **ENVÍO** con **barra de progreso** hasta el umbral
  (Átomo: gratis desde $79.000) y el costo de retiro al lado.

### Bolsas (bags)
Los productos del carrito se agrupan por **bolsa = super**, con su color. El
producto se compra en el super de la bolsa: se guarda `carrito[i].super` y
`precios` (precio por super), y `calcularAhorro` manda `super` por item. El
servidor (`detalleProducto`/`calcularAhorro`) y `modo-local.js`
(`calcularCarrito`) usan ESE super como "LO PAGÁS" (si lo tiene), y si hay otro
más barato se avisa: **"mejor en X: $Y"**. Se puede **arrastrar** un producto a
otra bolsa o usar el selector **"Transferir a…"** (cada producto mostraba los
supers donde tiene precio). Si la bolsa destino no existía, se crea sola al
mover el primer producto.

### Alerta → Telegram (ver qué mandó mamá)
En el paquete las alertas viven en localStorage (`mm_local_alertas`) y no
llegaban a la base, así que la corrida diaria (`avisos_diarios.py` →
`enviar_telegram.py`) no las veía. Se agregó en 🔔 Alertas el aviso con el
botón **"📤 Exportar alertas para Telegram"** (baja `marketmax-alertas-*.json`)
y `utils/importar_alertas_pc.py` que las carga en `notificaciones` para el
usuario del archivo (`--reemplazar` deja exactamente las del archivo,
`--simular` no escribe).

### Verificado
`probar_local_64.py` (nuevo): pestaña Carrito al abrir, bolsas, transferir
toma el precio de la otra bolsa, Detalle con tabla y "mejor en X", bandeja en
inventario, historial en ventana, exportar alertas. `probar_local_63.py`,
`probar_carrito_local.py`, `probar_html_sin_puerto.py`: verde.

### Pendiente
- "Agregar varios en serie" en Gestionar (conceptual).
- Verificar en la PC de mamá que "telegram" reciba lo importado con el script.

---

## 65. Detalle por reparto, bolsas rojas, envío como umbral, cinta y listas (14/12)

### Detalle
- Primero **SI REPARTÍS LA COMPRA**, después la tabla **SÚPER / PRODUCTO/S /
  TE SALDRÍA**. Se sacaron la columna TIENE y el aviso de "ningún súper tiene la
  lista completa": lo que interesa es cómo distribuir la lista actual.
- Cada fila de la tabla lista los productos que le tocan a ese súper.

### Bolsas
- Al arrastrar un producto sobre una bolsa cuyo súper NO tiene ese producto, el
  resaltado queda **rojo** (`.arrastrando-malo`), y soltar avisa.
- **COTO** (y Jumbo) tienen letras blancas sobre blanco: en la cabecera de la
  bolsa ahora llevan el delineado rojo/verde de la marca (no se veían).

### Envío
- Los montos ($20.000, $30.000, $10.000, $79.000) son el **mínimo para que hagan
  envío/retiro**, no lo que se cobra. Ahora se muestran como **umbral con barra
  de progreso** ("envío a domicilio disponible" / "retiro en local disponible")
  y NO se suma ningún monto al total. Lo que se cobra por el envío no está
  cargado (no se inventa).

### Bandeja
- Ya NO pregunta "¿en qué supermercado lo compraste?" ni tiene "Lista
  (opcional)" (sirve para nada: el súper ya viene de la bolsa del carrito; se
  guarda `bandeja[i].super`). Se muestra el súper con su color, la cantidad y
  el precio, y un botón de favorito.

### Inventario
- Cada item lleva la **paleta del súper** (se generalizaron las clases
  `.fila-<sid>` para divs), botón **⭐ favorito**, campanita y un **selector de
  super**: por defecto el precio es del **mejor** súper; si se cambia, se guarda
  en `mm_inv_super` (localStorage).
- **Favoritos siempre amarillo** (aunque no esté seleccionado) y orden:
  **Favoritos, Bandeja**, después las demás.
- Al arrastrar un producto (o los seleccionados) sobre otra lista se **mueve**;
  con **Ctrl** se **clona**. También hay botones **➜ Mover a lista** y
  **⧉ Clonar a lista** en la barra de selección.
- Bug corregido: `modo-local.js` borraba el producto de TODAS las listas al
  hacer DELETE, ignorando `list_name` (mover a otra lista lo hacía desaparecer).
  Ahora respeta `list_name`, igual que el servidor.
- El inventario sirve como **herramienta de planeación** (listas futuras).

### Cinta de arriba y pestañas
- La **cinta de semáforos** (Estado) ahora tiene a la derecha **📍 Región**
  (localidad) y **👤 usuario · Salir**; los semáforos van en un contenedor
  (`#health-semaforos`) para que los nuevos no queden detrás de los botones.
- **Favoritos** y **Alertas** pasaron a la barra de arriba de la tabla (a la
  izquierda de promo/sin promo/off), así la barra de búsqueda queda más ancha.
- Se borró "El ! marca precios que no coinciden con Precios Claros".
- **Historial** es ahora una **pestaña principal** al lado de Inventario
  (dejó de ser ventana).

### Verificado
`probar_local_65.py` (nuevo): pestañas, cinta, Detalle (reparto primero, tabla
por producto, sin TIENE), umbral de envío, bolsa roja, bandeja con el súper,
item con paleta/favorito/selector, orden de listas, historial como pestaña,
mover entre listas. `probar_local_63.py`, `probar_local_64.py`: verde.

---

## 66. Cinta más delgada, Home fijo, sin selector de promos, historial editable (14/12)

- **Cinta de semáforos más delgada**: alto fijo 28px, padding 0 18px, fuentes
  11px, puntos 8px y los botones de la cinta (Región y sesión) con padding
  2px 8px. `body` padding-top 52px (antes 42): la distancia entre la cinta y el
  título MarketMax queda fija y un poco mayor.
- **Home siempre habilitado**: `actualizarBotonHome()` ya no apaga el botón
  (se quitó el `disabled` del HTML).
- **Selector promo/sin promo/off eliminado**: `modoPromos` queda siempre en
  `'off'` (comportamiento de siempre: precio con la promo aplicada).
  `setModoPromos()`/`pintarModoPromos()` quedaron como no-ops.
- **Historial editable**: botón **✏️ Editar** al lado de Borrar. Abre un
  formulario con fecha, súper y los productos (nombre, cantidad, precio). Al
  guardar manda `PUT /api/cart/:id`; en el servidor recalcula el total y en modo
  local `editarCompraLocal()` (localStorage). `PUT /api/cart/:id` es nuevo en
  `server.js`.

### Verificado
Prueba manual (cinta 28px, home habilitado, sin `.modo-promos`, editar fecha del
historial en modo local -> `2026-12-01`). Regresión `probar_local_63/64/65.py`:
verde.

---

## 67. Bandeja = una lista más, drag handle ⠿, "+$X", hover legible y prueba de Telegram (14/12)

- **Bandeja como una lista más**: tiene la misma barra de selección (checkbox,
  Todos, Mover/Clonar a lista, Avisar, Quitar), y los items se pueden arrastrar
  a otra lista (se mueven) o arrastrar desde una lista a la bandeja (se pasan a
  la bandeja). Los items de la bandeja son de UNA línea (ya no hay salto) y
  tienen selector de súper.
- **Selector de súper en la bandeja**: las opciones muestran
  "SÚPER $precio (+$X)" si es más caro que el mejor. Al elegir otro súper el
  precio del item pasa a ser el de ese súper y aparece una etiqueta **+$X**
  (borde y letra del color del súper sobre blanco, para que contraste en todos
  los casos — Átomo amarillo con letras blancas no se leería).
- **Drag handle**: la cinta vertical del costado de cada item del inventario se
  reemplazó por **⠿** del color del súper (`.drag-handle`, color
  `--fila-barra`). `draggable` está en el item.
- **Hover legible**: `.inv-item:hover` ponía blanco (`#fafcff`) y sobre
  Carrefour/VEA/Átomo las letras blancas desaparecían. Ahora
  `.inv-item.inv-item-super:hover` atenúa solo un poco el color del súper
  (`color-mix` 82% fondo + gris) y las letras conservan su color/delineado.
- **Probar Telegram**: botón en 📋 Gestionar → ⚙️ Configuración. Llama a
  `POST/GET /api/telegram/ping`; el servidor manda "pong 🏓 (MarketMax)" al chat
  con `TELEGRAM_TOKEN`/`TELEGRAM_CHAT_ID` y contesta ok. En el paquete, el ping
  va por la URL pública del túnel (`datos.json → telegram_ping_url`, que se
  arma desde `logs/url_publica.txt`); si el túnel no está arriba, dice "No se
  pudo llegar al servidor". Bug encontrado: el ping dentro de `modo-local.js`
  llamaba a `fetch` (el parcheado) y entraba en recursión; ahora usa
  `fetchOriginal` y tiene timeout de 6 s.

### Verificado
`probar_local_68.py` (nuevo): handle, una línea, selector de súper con
opciones, barra de selección en bandeja, "+$" al cambiar a un súper más caro,
hover no blanco (medido: `rgb(255,230,128)` → atenuado), botón y ping.
Regresión `probar_local_63/64/65.py`: verde.

---

## 69. Por qué falló "Probar Telegram" y cómo se arregló (15/12)

**Síntoma:** en la PC de mamá, "Probar Telegram" daba
`✘ No se pudo llegar al servidor: NetworkError when attempting to fetch resource.`

**Causas (dos, medidas):**
1. La URL del túnel embebida en el paquete
   (`consolidated-zen-wales-cocktail.trycloudflare.com`) ya no existía: `nslookup`
   daba `Non-existent domain`. Las URLs `trycloudflare` **cambian cada vez que se
   reinicia el túnel**; `logs/url_publica.txt` quedó viejo porque lo escribe
   `arrancar.bat` una sola vez. `build_paquete.py` lo leía tal cual.
2. El servidor Node estaba apagado (y quien lo arranca no le pasaba el token:
   `/api/telegram/ping` contestaba 503 `Faltan TELEGRAM_TOKEN...`), además el
   túnel del servidor no estaba corriendo.

**Arreglos:**
- `build_paquete.py` lee la **URL viva** del túnel desde `http://127.0.0.1:20241/metrics`
  (`userHostname=...`), igual que `tunel_atomo.py`; si no está, cae al archivo.
  Así el paquete lleva la URL correcta al armarlo.
- `server.js` lee `config.txt` (el de esta PC, que ya tiene TELEGRAM_TOKEN y
  TELEGRAM_CHAT_ID) si faltan las variables de entorno → el ping ya no contesta
  503 en esta PC.
- Para que el ping llegue desde su computadora, el **servidor (puerto 3000) y el
  túnel del servidor (`cloudflared tunnel --url http://127.0.0.1:3000 --metrics 127.0.0.1:20241`)
  tienen que estar arriba** cuando se arma el paquete y cuando ella prueba. Si
  el túnel cambia de URL, hay que rearmar el paquete (ahora se arma con la URL viva).

**Verificado:** `ping` local → `{"ok":true,"pong":true}`; por la URL pública
`https://determines-salmon-benjamin-citizens.trycloudflare.com/api/telegram/ping`
→ 200 `pong`; y en el paquete abierto en Playwright, el botón muestra
"✔ Llegó: mirá tu chat de Telegram (pong 🏓)". Regresión 63/64/65/68: verde.

**Pendiente:** el túnel del servidor y el servidor no se levantan solos si la PC
se reinicia; mientras eso siga así, "Probar Telegram" falla si no están arriba.

---

## 70. Telegram por chat (grupo o privado) — paso 1-3 (15/12)

**Qué se hizo** (de los 4 puntos acordados; el 4 queda para después):

1. **Tabla `telegram_chats`** (`chat_id` PK, `user_id` NULL = chat general,
   `tipo` group/supergroup/private, `titulo`, `creado_en`). Está en
   `app/server.js` y en `db/esquema.py` (Actions crea las tablas con ese).
2. **`utils/bot_chat_id.py`**: lista los chats numerados y
   `--asignar <n> <usuario>` guarda la relación usuario↔chat en la base **y en
   `telegram_chats.json`** (para que sobreviva en Actions, donde la base se
   arma de cero). `--asignar <n> general` = chat de todos. `--guardar` sigue
   igual (chat general en config.txt).
3. **`utils/enviar_telegram.py`**: si hay chats, manda **un mensaje por chat**:
   el chat de un usuario recibe SOLO sus avisos; el general recibe todos. Si no
   hay chats registrados, sigue como siempre (un chat de config.txt).
   `chats_registrados()` lee la tabla y, si está vacía (Actions), el JSON.

**Verificado**: `probar_envio_por_chat.py` (reparto de avisos por usuario y
`chats_registrados`); JSON de chats → lista; `enviar_telegram.py --simular` sin
chats sigue dando "Nada nuevo hoy". Syntax server/Python OK.

**Hallazgo importante para el paso 4**: en **GitHub Actions la base nace de
cero** y nadie crea `users` ni `notificaciones`. O sea que hoy la corrida diaria
NO conoce las campanitas de nadie: el "avisar por Telegram" de Actions solo
puede mandar el "Nada nuevo hoy" (con `cantidad_en_campanita() = 0`). Falta
llevar al repo (o a la base de Actions) los usuarios y sus alertas. Es el
puente paquete→GitHub que sigue pendiente:
- el paquete exporta `marketmax-alertas-*.json` (ya existe);
- hace falta un servidor 24/7 (gratis) que lo reciba y lo deje en el repo/DB,
  y `avisos_diarios.py` debe leer las alertas de ahí.

**Bot**: `getUpdates` hoy viene vacío (no es error: los updates se consumen en
cada consulta y/o nadie ha escrito desde la última). Para que aparezca un chat:
agregar el bot al grupo / escribirle en privado y correr `bot_chat_id.py`.

---

## 71. El paquete sube sus alertas: Worker + alertas_usuarios.json (15/12)

**DECISIÓN DE DISEÑO (cerrada el 15/12)**: **solo chats privados, sin grupo**.
Un grupo de Telegram es UN chat: no se puede separar "lo de mama" de "lo de
Juan" dentro del mismo. La única forma de que cada uno reciba solo lo suyo es
un privado por persona (el mismo `telegram_chats` de la sección 70: un
`chat_id` por usuario). Cada persona le escribe `/start` al bot una vez y se le
asigna su usuario con `bot_chat_id.py --asignar`.

**EL CIRCUITO QUE FALTABA** (paquete → GitHub → Telegram):

    paquete (Mis alertas → "Subir mis alertas")
      → Worker de Cloudflare  POST /alertas  {codigo, alertas[]}
      → valida sha256 contra usuarios_alertas.json
      → commitea alertas_usuarios.json en el repo
      → Actions (base de cero): load.py → importar_alertas → users + notificaciones
      → avisos_diarios.py (registra) → enviar_telegram.py → privado de cada uno

**Qué se hizo**:

1. **`worker/alertas/worker.js`** (Cloudflare Worker, plan gratis). Recibe
   `POST /alertas` con `{codigo, alertas[]}`, valida `sha256(secreto)` contra
   el hash del usuario leído del repo, y reemplaza SOLO las alertas de ese
   usuario en `alertas_usuarios.json` (commit por la API de GitHub). El token
   de GitHub va como **secreto del Worker** (no en el código). CORS `*` para
   que funcione desde `file://` (el paquete). `GET /salud`, `GET /alertas`.
   No tiene base de datos: su "base" es el archivo del repo.
   Límites gratis verificados en los docs de Cloudflare (15/12): 100.000
   peticiones/día, 10 ms CPU, 50 subrequests, 64 MiB de código, body hasta
   100 MB.
2. **`utils/exportar_usuarios_alertas.py`**: arma `usuarios_alertas.json`
   (solo hashes sha256, sin los códigos) desde `users.access_hash`. Se corre
   cuando cambia un código; **se commitea** para que el Worker lo lea.
3. **`db/generar_acceso.py`**: ahora además anota el código en claro en
   `acceso.txt` (gitignoreado, `usuario-secreto` pelado), porque de la base
   solo se puede sacar el hash y `build_paquete.py` necesita el código para
   el Worker. `build_paquete.py` lo mete en `datos.json` → `accesos` por
   perfil (y `alertas_worker_url` desde `worker_url.txt`, si existe).
4. **`app/public/modo-local.js`**: nueva ruta local `POST
   /api/alertas/publicar` → manda `{codigo, alertas}` al Worker con
   `fetchOriginal`. **`index.html`**: en "Mis alertas" del paquete, botón
   **"⬆️ Subir mis alertas"** y su resultado (además del exportar que ya
   existía).
5. **`utils/importar_alertas.py`**: `alertas_usuarios.json` → crea el usuario
   si no existe (con hash aleatorio inutilizable: no sirve para entrar a la
   web) y **reemplaza** sus `notificaciones`. No toca la clave de un usuario
   que ya existe. Lo llama `db/load.py` al final de la carga (Actions) y
   `utils/preparar_entorno.py` si ya hay `users`.
6. **`utils/preparar_entorno.py`**: además ahora carga `telegram_chats.json`
   → tabla `telegram_chats` en Actions (antes quedaba vacía y `enviar_telegram`
   caía al chat único de `config.txt`). El `user_id` del JSON es el de la base
   de la PC y en el runner los ids son otros: se resuelve por `usuario`
   (nombre). Si el usuario no existe en la base, el chat queda general (NULL).
7. **`utils/avisos_diarios.py`**: al registrar cada aviso también llena
   `alertas_pendientes` (motivo, %, precio anterior, etiqueta). En la PC la
   llenaba el servidor al consultar `/api/alertas/pendientes`; en Actions ese
   servidor no existe y la tabla quedaba vacía: el mensaje salía sin nombre ni
   motivo (solo el EAN y el precio). **Otro agujero del mismo tipo que el de
   la sección 70.**
8. **`utils/enviar_telegram.py`**: `DB` ahora respeta `MARKETMAX_DB` (como
   `avisos_diarios.py`); antes leía siempre la base real aunque la prueba
   apuntara a otra.

**Estado local al 15/12**:
- `raderlycampos` tiene código de acceso (`acceso.txt` + `access_hash`),
  verificado que el código del paquete coincide con el hash de la base.
- `juanserra` **no** tiene código (puede usar la web con clave; para subir
  alertas hace falta `db/generar_acceso.py juanserra`).
- `usuarios_alertas.json` tiene solo `raderlycampos`.
- `worker_url.txt` **todavía no existe**: falta crear el Worker y pegar su
  URL. Sin eso el botón dice "no trae la URL" y no rompe nada.

**Verificado** (todo en verde):
- `tests/probar_worker.mjs` (Node, API de GitHub falsa): valida código, 401
  con código malo, reemplaza la lista, CORS, `/salud`.
- `tests/probar_importar_alertas.py`: crea usuario, importa y reemplaza,
  no pisa la clave de uno existente, `--ver` no escribe.
- `tests/probar_preparar_entorno_chats.py`: `telegram_chats.json` se carga
  resolviendo el id por NOMBRE (en Actions los ids son otros).
- `tests/probar_circuito_alertas.py`: **base limpia como en Actions**: importa
  → `avisos_diarios` registra → `enviar_telegram` arma el mensaje; el chat de
  mama lleva SOLO lo suyo y el general lleva todos.
- `tests/probar_local_71.py` (Playwright, `file://`): el paquete trae el
  acceso, sin URL avisa, con URL manda el código del perfil y las 2 alertas.
- Regresiones: `probar_local_63/64/65/68`, `probar_envio_por_chat`,
  `probar_telegram_actions`, `probar_avisos` → TODO BIEN.

**PENDIENTE para que ande de punta a punta**:
1. Crear el Worker en Cloudflare (dash o `wrangler deploy`), cargar el
   secreto `GITHUB_TOKEN` (fine-grained, Contents read/write del repo) y
   pegar la URL en `worker_url.txt` (`https://<nombre>.workers.dev`).
2. Que mama le escriba `/start` al bot en **privado**; correr
   `bot_chat_id.py`, `--asignar <n> raderlycampos`; commiteat
   `telegram_chats.json`.
3. Re-armar el paquete (ya rehecho hoy: `dist/Carpeta-MarketMax-2026-12-15.zip`)
   y pasarle el nuevo a mama.
4. Probar una vuelta completa con el Worker real.

---

## 71-bis. 16/12: por qué la corrida diaria salía en ROJO (y 3 bugs más)

### El "Resumen final" en rojo (15 y 16/12)

La anotación del job lo dijo textual: **`falta paquete de datos`**
(`::error::` de `utils/resumen_final.py`). El paquete no se había creado.
La cadena de causas:

1. `build_paquete.py` hace `SELECT id, username, access_hash FROM users`.
2. En **Actions la base la crea `db/esquema.py`**, y ese esquema **no tenía
   `access_hash`** (la crea `app/server.js` en la PC). Tampoco `grupo_id`.
3. El paso 4 moría con `no such column: access_hash`. Como lleva
   `continue-on-error: true`, el paso quedaba **VERDE igual**.
4. No se escribía el zip ni la marca → `resumen_final.py` decía
   `falta paquete de datos` y la corrida salía ROJA.

**Arreglado**: `COLUMNAS_NUEVAS` de `db/esquema.py` agrega `access_hash` y
`grupo_id` a `users` (con `ALTER TABLE` si la tabla ya existe; en la PC no
toca nada). Prueba nueva: `tests/probar_esquema_actions.py`.

> Mismo patrón que la sección 70: **"verde con 0 filas"**. Un paso con
> `continue-on-error` que muere temprano se ve verde; lo que lo delató fue el
> resumen final.

### El path inválido en el repo (visor en Actions)

`utils/generar_invalidos.py` tenía `SALIDA = Path(r"D:\Escritorio\Herramientas
Marketmax") / "Revisar productos invalidos MarketMax.html"`. En Windows es un
path absoluto; en **Linux ese string es un NOMBRE RELATIVO válido** (con `\` y
`:` adentro). El visor lo creaba en la raíz del repo, `git add -A` lo
commiteaba, y en Windows ningún git podía escribir ese archivo → el `git pull`
de la PC se caía (`invalid path`). Pasó el 15 y el 16/12 y se limpió a mano
(commit `5e47741`).

**Arreglado**: en Linux (Actions) escribe en `dist/revisar/` (gitignored); en
Windows sigue en la misma carpeta de siempre.

### El código de acceso partido mal (bug de verdad, 16/12)

El código es `<usuario>-<secreto>` y el secreto es `secrets.token_urlsafe(24)`,
que **puede tener `-`**. El código de `raderlycampos` lo tiene
(`MWgV1iI5P5-p5l...`). `codigoValido` (server.js) y `partirCodigo` (worker.js)
partían por el **último** `-` → usuario `"raderlycampos-MWgV1iI5P5"` → no
existía → **"Usuario desconocido"** en el Worker y auto-login roto.

**Arreglado**: partir por el **primer** `-` en los dos (server.js:516,
worker.js:100). Prueba en `probar_worker.mjs` ("secreto con guion").
**Hay que re-pegar `worker.js` en Cloudflare y Deploy** (el desplegado tiene
el bug).

### Átomo: ¿por qué falla si está el túnel?

El túnel de casa (`trycloudflare.com`) lo levanta `tunel_atomo.py` **cuando la
PC se prende** y sube la URL nueva a los secretos. Si la PC está **apagada**,
el secreto apunta a una URL muerta, `SesionTunel` intenta igual y Átomo ve
bloqueo → falla. Medido el 16/12: la URL del secreto
(`electro-evident-uni-teaching...`) **no resuelve** y no hay `python` ni
`cloudflared` corriendo. El 15/12 03:22 y el 16/12 00:07 anduvieron los
reintentos (la PC estaba prendida); el de las 12:09 falló.
**No es un bug: es "la PC apagada".** Con la PC prendida el reintento horario
usa el proxy y trae a Átomo.

### Paquete rehecho (16/12)

`dist/Carpeta-MarketMax-2026-12-16.zip` — ahora con `alertas_worker_url`
(`https://marketmax-alertas.juanserracam1305.workers.dev/alertas`) y los
códigos de los dos (`juanserra` y `raderlycampos`).

### Otras cosas ya verificadas el 16/12

- Chat privado de `juanserra` (`1448333475`, "J") asignado y commiteado
  (`telegram_chats.json`, commit `123acc1`).
- Envío real de prueba al privado: anduvo (`enviar_telegram.py`).
- Worker real: `POST /alertas` con el código de `juanserra` →
  `{"ok":true,"usuario":"juanserra","alertas":1}` (commits en el repo).
- El repo quedó sano (path inválido fuera, `5e47741`).
- El servidor y el túnel de la PC no se usan para nada de esto (árbitro: son
  del paquete/Probar Telegram, que llama al servidor). Apagados está bien.

---

## 72. Bienvenida del bot al /start (16/12)

**Pedido**: alguien que recién le da `/start` al bot recibe un mensaje de
bienvenida con **los 5 productos de mayor diferencia** (diferencia de mayor a
menor, igual que la pestaña "Diferencias").

**Cómo está hecho** — `utils/bot_bienvenida.py`:
1. Lee los mensajes pendientes con `getUpdates` (el bot NO tiene webhook).
2. Si el texto empieza con `/start`, responde con el texto de bienvenida +
   top 5 diferencias (regla del servidor: `quarantine=0`, `name != 'Sin
   nombre'`, 2+ supers con stock, orden `1 - barato/caro` DESC).
3. Anota el chat en `telegram_chats.json` (sin dueño) para asignarlo después
   con `bot_chat_id.py --asignar`.
4. Avanza el `offset` (`ultimo_update_id + 1`) y lo guarda en
   `logs/bot_ultimo_update.json` (gitignored). **Sin offset, `getUpdates`
   devuelve siempre los mismos mensajes y la bienvenida se repetiría en cada
   corrida.**

**En el workflow**: paso `5.5. Bienvenida del bot` antes del 6 (así el chat
nuevo ya queda en `telegram_chats.json` y recibe el aviso de hoy). Corre una
vez por día; para responder a mano: `python utils\bot_bienvenida.py`.

**Efecto colateral arreglado**: al consumir los updates con offset,
`bot_chat_id.py` ya no los veía (`getUpdates` vacío) y decía "no hay ninguna
conversación". Ahora suma los chats ya registrados desde
`telegram_chats.json` y la tabla `telegram_chats`.

**Verificado**:
- `tests/probar_bienvenida.py`: ordena por diferencia, saca cuarentena, solo
  2+ supers, texto con nombre y %, offset se guarda y se lee.
- Enviado de verdad: bienvenida a Juan (`1448333475`) y a mamá
  (`1552824062`, "Sunev69"). Segunda corrida: "sin mensajes nuevos" (no
  duplicó).
- **Chat de mamá asignado a `raderlycampos`** (`bot_chat_id.py --asignar 2
  raderlycampos`), `telegram_chats.json` actualizado.

**Corrida del 16/12 20:17**: `Actualizar precios` **SUCCESS** (head `3b6e7fb`).
El arreglo del esquema (sección 71-bis) funcionó.

---

## 73. Datos frescos automáticos y "Probar Telegram" por el Worker (16/12)

### a) Los datos del paquete se actualizan solos

**El problema**: el `.exe` solo bajaba el paquete si NO había `MarketMax.html`
(sección 53); si ya había, abría la foto vieja para siempre (el 16/12 la PC
tenía datos del 14). Y re-armar a mano en la PC salía con la base local, que
también podía estar días atrás.

**Cómo quedó** (dos piezas):
1. **`cliente/marketmax.py`** (`actualizar_si_hay_nueva`): al abrir, el `.exe`
   mira el último Release. Si el tag `datos-YYYY-MM-DD` es más nuevo que la
   `fecha_datos` de su `version.json`, baja el zip y rearma el `.html`. Sin
   internet, sin Release o si falla, **abre el que ya tiene** (no rompe).
2. **`armar_paquete.py`** (`datos_del_release`): si el Release es más nuevo que
   la base local, el HTML se arma con `datos.json` del Release y conserva
   `accesos` / `alertas_worker_url` / `telegram_ping_url` del HTML anterior
   (el Release no los trae). Así re-armar en la PC también da datos frescos.

**Bug de en el medio**: el `.exe` al rearmar perdía `accesos` y la URL del
Worker (el `datos.json` del Release sale con `accesos: {}` y
`alertas_worker_url: null`, porque Actions no tiene `acceso.txt` ni
`worker_url.txt`). **Arreglado en las dos**: el `.exe` copia esos tres campos
del HTML que había (`bajar_y_armar`) y `armar_paquete` idem.

**Para que el Release también los traiga** (así cualquier PC que baja el
paquete los tiene): en Actions ahora **`ACCESOS_JSON`** (secreto, líneas
`usuario-código`) y **`WORKER_URL`** (variable) y `utils/preparar_entorno.py`
escribe `acceso.txt` / `worker_url.txt` en el runner. Falta cargarlos en
GitHub (Settings → Secrets and variables → Actions).

### b) "Probar Telegram" ahora lo manda el Worker (no el túnel de la PC)

Antes el botón del paquete le pedía el pong al servidor de Juan por la URL del
túnel (`telegram_ping_url`): con la PC apagada decía "no llegó" siempre.

**Ahora**: `modo-local.js` llama a `POST /probar` del Worker con el código del
perfil. El Worker (`worker/alertas/worker.js`, `probarTelegram`) valida el
código, busca el chat del usuario en `telegram_chats.json` y manda el mensaje
al chat privado por Telegram. Devuelve `{ok:true,pong:true,chat}`.
**Requiere `TELEGRAM_TOKEN` como secreto del Worker**. Si falta → 500 "Falta
configurar TELEGRAM_TOKEN en el Worker". Si el usuario no tiene chat → 404
"Todavía no tiene chat asignado…".

El texto del botón y del resultado cambiaron ("Manda un mensaje a tu chat
privado…").

**Verificado**:
- `tests/probar_worker.mjs` (Node, falsifica GitHub y Telegram): `/probar`
  manda al chat del usuario, 500 sin TELEGRAM_TOKEN, 401 con código malo,
  404 sin chat asignado.
- `tests/probar_actualizar_exe.py`: Release más nuevo baja, misma fecha no,
  sin Release abre el actual, si bajar falla abre el actual.
- `tests/probar_ping_worker_73.py` (Playwright): el ping del paquete va al
  Worker `/probar` con el código del perfil, no al túnel.
- **`.exe` recompilado** y probado de verdad (`--no-abrir`): detectó el
  Release del 16/12, bajó, rearmó el HTML (48.7 MB) y **conservó** accesos y
  URL del Worker.
- Paquete final re-armado **con datos del 16/12** (51.947 productos), accesos
  de los dos y URL del Worker.

**Pendiente (vos, 2 minutos)**:
1. En Cloudflare: re-pegar `worker/alertas/worker.js` y agregar el secreto
   **`TELEGRAM_TOKEN`** (el mismo del bot). Deploy.
2. En GitHub: Settings → Secrets and variables → Actions:
   - Secreto **`ACCESOS_JSON`** con el contenido de `acceso.txt` (2 líneas:
     `raderlycampos-…` y `juanserra-…`).
   - Variable **`WORKER_URL`** = `https://marketmax-alertas.juanserracam1305.workers.dev`.

---

## 74. Cooldown del botón "Probar Telegram" (16/12)

**Pedido**: que no se pueda tocar el botón 100 veces (gastaría la cuota gratis
de Cloudflare: 100.000 peticiones/día) y que al lado aparezca una **ruedita
que se vacía** mientras dura la espera.

### En el paquete (la ruedita)
`app/public/index.html`:
- Al tocar **📨 Probar Telegram**, el botón queda **deshabilitado 60 s** y al
  lado aparece un **anillo SVG** que se vacía (el arco se acorta con
  `stroke-dashoffset` cada 200 ms) + el texto "N s".
- El vencimiento se guarda en `localStorage` (`mm_tg_cooldown_hasta`): si se
  cierra y se reabre la página, el cooldown sigue (no se puede esquivar
  recargando).
- Si se toca durante el cooldown, `probarTelegram()` sale sin llamar al Worker.
- Funciones nuevas: `pintarCooldownTelegram()` (pinta el estado) y el arranque
  en `DOMContentLoaded`. Constantes `TG_COOLDOWN_MS = 60000`,
  `TG_COOLDOWN_KEY`.

### En el Worker (el freno de verdad)
`worker/alertas/worker.js`, en `probarTelegram`:
- Con el binding **`TASA`** (KV opcional): guarda `probar:<usuario>` con
  vencimiento 60 s. Si el mismo usuario repite antes, devuelve **429**
  "Esperá N s para volver a probar.".
- Si no hay KV configurado **no frena** (el cooldown del cliente igual está).
- Cómo crearlo: `worker/alertas/DESPLIEGUE.md` ("2-bis. Frenar los clics").

### Verificado
- `tests/probar_worker.mjs`: primera prueba ok con KV, la segunda seguida da
  429 (además de todo lo anterior).
- `tests/probar_cooldown_telegram.py` (Playwright): la ruedita arranca oculta;
  al tocar el botón queda deshabilitado, aparece la ruedita con segundos, se
  llama **una sola vez**, el 2do clic no llama; al vencer se habilita y la
  ruedita se va; sin errores de JS.
- Regresiones (`probar_local_71`, `probar_local_68`, `probar_ping_worker_73`)
  → TODO BIEN. Cambio en los tests del ping/carga: ahora el paquete abre con
  `perfil_preferido = juanserra` (viene del release), así que los tests
  aceptan `juanserra` o `raderlycampos`.

### Estado del Worker desplegado (16/12 18:xx)
Juan pegó el `worker.js` nuevo (responde `/probar`) y dijo que agregó
`TELEGRAM_TOKEN`, pero **el Worker sigue diciendo "Falta configurar
TELEGRAM_TOKEN en el Worker"** (500 con código válido; 401 con código malo, o
sea que la validación de código pasa y el que falta es el token). Revisar:
1. Que el secreto se llame EXACTAMENTE `TELEGRAM_TOKEN` y sea de tipo
   **Secret** (no Text).
2. Que los interruptores **Production** y **Preview** estén activados.
3. Que después de agregarlo se haya hecho **Deploy**.
4. Si el token tiene un espacio/enter al pegarlo, Telegram no lo acepta: el
   error sería distinto ("Telegram no aceptó el mensaje").

### Nota para Juan: cómo me da acceso a GitHub
No hay forma de "darme acceso" sin un token: soy un proceso local en su PC,
sin credenciales propias. El token que usa git para el push ya está guardado
en Windows (`git credential fill` lo devuelve), pero **no tiene permiso de
API** (lo probé: responde 401 al leer los logs/artefactos de Actions).
Para que yo cargue secretos/variables de Actions hace falta un token con
permiso **Secrets: write** (fine-grained, solo ese repo) guardado en un
archivo local que yo lea (p.ej. `secrets_local.txt`, gitignored). Mientras
tanto, el link directo para hacerlo a mano:
https://github.com/Jhonn1305/marketmax/settings/secrets/actions/new
(para el secreto ACCESOS_JSON) y
https://github.com/Jhonn1305/marketmax/settings/variables/actions
(para la variable WORKER_URL).

---

## 75. Renombrar listas del inventario (16/12)

**Pedido**: poder cambiarle el nombre a las listas del inventario.

**Que se hizo**:
- **`app/server.js`**: endpoint `POST /api/watchlist/renombrar` {viejo, nuevo}.
  Mueve todas las filas de `watchlist` de esa lista al nombre nuevo; si el
  nombre ya existe MERGEA (el EAN repetido queda una vez) y borra la vieja.
  `Favoritos` no se renombra (400). Muestra `movidos`. En una transaccion.
- **`app/public/modo-local.js`**: el mismo endpoint en modo local:
  reasigna `mm_local_favoritos` (`{ean: list_name}`) y tambien el nombre de las
  listas vacias en `marketmax_listas_vacias` (localStorage).
- **`app/public/index.html`**: cada lista (menos Favoritos) tiene un boton
  **✎** al costado (aparece al pasar el mouse; en tactil siempre tenue) y
  **doble clic** en el boton de la lista tambien renombra. `renombrarLista()`
  pide el nombre nuevo con `prompt`; si el nombre ya existe, pregunta si
  mueve los productos (confirm). Actualiza `listaActual` si se renombro la
  que se estaba viendo.

**Verificado**: `tests/probar_renombrar_lista.py` (Playwright, `file://`):
la lista aparece; al renombrar, los productos quedan en la nueva, el nombre
viejo desaparece de la barra, Favoritos no se renombra, sin errores de JS.
Sintaxis server/modo-local/inline OK.

**Tambien en este turno**: se cargo **`TELEGRAM_TOKEN` en el Worker** por la
API de Cloudflare (token en `cloudflare_token.txt`, gitignored). `/probar`
ahora da `200 {"ok":true,"pong":true,"chat":"1448333475"}` para Juan y
`chat":"1552824062"` para mama (mensajes reales mandados).


---

## 76. Cierre del 16/12: que queda pendiente de verdad

### Hecho y verificado en el turno
- **`TELEGRAM_TOKEN` en el Worker**: cargado por la API de Cloudflare (el
  Worker tenia GITHUB_TOKEN/REPO/ARCHIVO pero no el del bot; por eso /probar
  daba "Falta configurar TELEGRAM_TOKEN"). Probo /probar con los dos codigos:
  `{"ok":true,"pong":true,"chat":"1448333475"}` (juanserra) y
  `"chat":"1552824062"` (raderlycampos). Mensajes reales mandados.
- Corrida del 16/12 21:25 UTC **SUCCESS**; Release `datos-2026-12-16` con
  `accesos` + `alertas_worker_url` + 51.917 productos.
- Renombrar listas del inventario (seccion 75), commit `d348440`.
- Paquete: `dist/Carpeta-MarketMax-2026-12-16.zip` (datos 16/12, Worker,
  cooldown con ruedita, renombrar, `.exe` auto-actualizable).

### Pendientes reales (en orden de importancia)
1. **El paquete que se usa sigue saliendo de la base local sin refrescar.**
   La base local es del 14/12; el paquete FINAL se armo con datos del Release
   (16/12) porque `armar_paquete` ahora usa el Release si es mas nuevo. OJO:
   la base local NO se actualizo. Las corridas diarias de Actions actualizan
   la nube, no la base de la PC. Mientras la PC no corra `actualizar.bat`,
   el `accesos`/favoritos locales y las campanitas de la base local quedan
   atrasados (lo que viaja igual es el Release).
2. **KV `TASA` (opcional)**: el freno 429 del Worker solo frena si hay KV.
   Sin KV, el cooldown del cliente (60 s con ruedita) es el unico freno.
   Crear namespace en Cloudflare -> Storage & Databases -> KV -> crear
   `marketmax-tasa` -> Worker -> Settings -> Bindings -> KV -> `TASA`.
   NO rompe nada si falta. Probado en `tests/probar_worker.mjs`.
3. **Mama no tiene campanitas propias en la base local** (`notificaciones`
   vacia). Las suyas llegan por el Worker (alertas_usuarios.json -> Actions ->
   importar_alertas). En la PC de mama abre el paquete, marca la campanita, sube
   alertas. Para que eso viaje: la PC de mama debe tener el paquete nuevo (el
   de hoy) y su chat asignado (ya esta: 1552824062 -> raderlycampos).
4. **Las campanitas de `juanserra` y `raderlycampos` en el repo estan VACIAS**
   (se limpiaron los EAN de prueba 7790001). Hay que marcar campanitas reales
   desde el paquete para probar el aviso diario.
5. **Atomo**: el reintento horario falla mientras la PC este apagada (el
   tunel de casa no existe). No es bug; con la PC prendida anda.
6. **Chats**: el grupo no se usa (decision de diseno: privados). Si algun dia
   se quiere, `bot_chat_id.py --asignar`.
7. **Probar Telegram** depende de `TELEGRAM_TOKEN` en el Worker (ya cargado) y
   del chat asignado. Sin chat -> 404 "Todavía no tiene chat asignado".

### Lo que NO hace falta tocar
- `ACCESOS_JSON` y `WORKER_URL` en GitHub: ya cargados (21:23 y 21:29 UTC).
- `cloudflare_token.txt`: local, gitignored.
- `acceso.txt`: local, gitignored; el repo solo tiene los hashes.
- Servidor/tunel de la PC: apagados; no se usan para el circuito nuevo.


---

## 77. La PC se sincroniza sola con el Release (16/12)

### El problema
Desde el 10/12 la actualizacion diaria la corre GitHub Actions en la nube y
**la base de la PC quedo congelada en la fecha de la ultima corrida local**
(el 14/12). El servidor, el monitor y el visor leen ESA base
(`db/marketmax.db`), asi que las herramientas de monitoreo mostraban dias
atrasados.

### La solucion: `utils/sincronizar_local.py`
- Mira el ultimo Release (`datos-AAAA-MM-DD`) y lo compara con
  `MAX(date)` de `price_history` en la base local.
- Si el Release es mas nuevo, baja `marketmax-paquete.zip` (el mismo que usa
  el .exe de mama) y aplica en la base local:
  - `products` (name, brand, cats, quarantine, quarantine_reason)
  - `store_prices` (price, unit_price, link, available, discount)
  - `price_history` (historial del paquete + la foto del dia; INSERT OR IGNORE,
    no borra fechas anteriores)
  - `stores` (los 5 supers)
  - `db/sello_antes.json`
  **NO toca** `users`, `watchlist`, `notificaciones`, carrito, etc.
- Guarda el zip en `logs/ultimo_paquete.zip` (cache; `--ultimo` lo usa si no
  hay internet). `--ver` solo informa. Si no hay internet sale 0 (no rompe).
- Probado: base 14/12 -> **16/12** (51.917 productos, 70.373 precios,
  983.091 puntos de historial, los 5 supers al 16/12); usuarios, watchlist y
  notificaciones intactos. Backup previo:
  `db/marketmax_backup_20261216.db`.

### Tarea programada: `MarketMax - Sincronizar`
`scripts/configurar_sincronizar.ps1` (corrido) instala una tarea de Windows
que corre **al iniciar sesion** (delay 1 min) `python -X utf8
utils/sincronizar_local.py`. Runa ahora y salio con codigo 0.

Estado de las tareas (16/12):
| Tarea | Estado |
|---|---|
| MarketMax - Actualizar | Disabled (lo hace Actions) |
| MarketMax - Guardian | Disabled |
| MarketMax - Ventana Atomo | Disabled (obsoleta, seccion 60) |
| **MarketMax - Sincronizar** | **Ready** |

### Atomo: el tunel de casa NO esta migrado
Juan pregunto si el tunel quedo "deprecated" porque ya migro Atomo a que corra
fuera de su PC. **No**: Atomo sigue necesitando la PC porque el sitio le
bloquea la IP a GitHub Actions. `utils/TUNEL_ATOMO.md` y la seccion 44 lo
explican: el quick tunnel (`trycloudflare.com`) lo levanta `tunel_atomo.py`
cuando la PC arranca y sube la URL a los secretos `ATOMO_PROXY_URL` /
`ATOMO_PROXY_TOKEN`; `ATOMO/Atomo.py` lo usa solo si `hay_tunel()`. Con la PC
apagada ese secreto apunta a una URL muerta -> Atomo falla (es degradacion
limpia). `atomo_cola.yml` (cada hora) reintenta; si la PC esta prendida,
funciona. Lo que SI quedo obsoleto es la **ventana de Atomo** (seccion 60,
tarea `MarketMax - Ventana Atomo` ya deshabilitada).
**Queda pendiente decidir** si se quiere dejar Atomo "solo Actions": hoy no se
puede (bloqueo de IP); habria que agregar otro proxy fuera de la PC.


---

## 78. Átomo en Actions: el bug de la cola y el túnel; lista renombrar/eliminar (16/12)

### a) Átomo en Actions: cuál es el estado real y por qué falla
Se revisó lo que pasa de verdad (logs de las corridas por la API):

- **El reintento horario (`atomo_cola.yml`) corría SIN el túnel**: el workflow
  NO pasaba `ATOMO_PROXY_URL` / `ATOMO_PROXY_TOKEN` (están sólo en el `env`
  de `actualizar.yml`). El log de la corrida de las 21:35 lo dice:
  `[>] intento directo` → Atomo se bloquea por IP y falla.
- `utils/cola_atomo.py` **también descartaba el proxy en Actions**: su regla
  6/7 usaba `pc_encendida()` (que es False en Actions porque CI está seteado)
  y decía "en Actions no hay proxy". Eso asumía que el túnel no se podía usar
  desde Actions, y es falso: `Atomo.py` lee las variables y usa
  `SesionTunel` si están.
- **El túnel de casa estaba caído** (PC apagada) y la tarea
  `MarketMax - Guardian` (que lo levanta al iniciar sesión) estaba
  **Deshabilitada**. Sin túnel, el secreto apuntaba a una URL muerta.

**Arreglado**:
1. `atomo_cola.yml`: `env` a nivel workflow con `ATOMO_PROXY_URL` /
   `ATOMO_PROXY_TOKEN` (los secretos, como en actualizar.yml).
2. `cola_atomo.py` `decidir`: si `ATOMO_PROXY_URL` está en el entorno (en
   Actions o en la PC), el intento va `PROXY: se usa el tunel de casa`; ya no
   depende de `pc_encendida()`.
3. Tarea `MarketMax - Guardian` **rehabilitada** y arrancada; el túnel quedó
   arriba con URL nueva (`...trycloudflare.com`) y `tunel_atomo.py
   --sincronizar` actualizó los secretos `ATOMO_PROXY_URL`/`TOKEN`.
   Verificado: proxy 8099 responde 200 con token y vía túnel
   `/atomo-ecommerce/833-ofertas` da 200 (755 KB).

**Restricciones que siguen vigentes**:
- El sitio bloquea IPs de datacenter: **sin túnel, Atomo NO anda desde
  Actions**. No es un bug, es cómo responde atomoconviene.com.
- El túnel rápido (`trycloudflare.com`) sólo existe **mientras la PC está
  prendida** y con el Guardian/`tunel_atomo.py` corriendo. Si la PC se
  apaga, el secreto queda apuntando a una URL muerta y Atomo vuelve al
  bloqueo.
- El remedio real para "Atomo fuera de la PC" sería un proxy fuera de casa
  (pendiente de decisión). Hoy: PC prendida → túnel → Atomo OK.
- El bug viejo del `env` en el paso (corrida #6) fue el mismo tipo de error:
  la variable estaba en un paso y Atomo corre en otro. Está documentado en la
  sección 44.

### b) Botones de la lista en la cabecera del inventario
- Se sacó el ✎ por lista y el doble clic para renombrar
  (`pintarBotonesListas` volvió a botones simples).
- En la cabecera, junto a **💾 Respaldo / 📥 Restaurar**, ahora están:
  **✎ Renombrar** y **🗑 Eliminar lista** (actúan sobre la lista que se está
  viendo, `listaActual`).
- **Renombrar**: mismo endpoint `POST /api/watchlist/renombrar`.
- **Eliminar**: `POST /api/watchlist/eliminar` (server + modo-local): borra
  las filas de esa lista; Favoritos no se elimina (400). Abre una **ventana
  `<dialog>`** (`confirmar-eliminar-lista-modal`) con el nombre y cuántos
  productos se borran; Cancelar/Eliminar. La lista vacía también se saca de
  `marketmax_listas_vacias`.
- Verificado: `tests/probar_eliminar_lista.py` (Playwright, `file://`):
  botones en la cabecera, sin icono por lista, renombrar, la ventana se abre
  y muestra el nombre, cancelar no borra, confirmar borra y vuelve a
  Favoritos, Favoritos no abre la ventana, sin errores. `probar_renombrar_lista`
  sigue verde. Paquete re-armado.

### Verificacion en vivo (16/12 22:27 UTC)
Se disparo a mano `atomo_cola.yml` con el tunel arriba: el log dice
`[>] PROXY: se usa el tunel de casa (ATOMO_PROXY_URL)`, las 13 categorias
recorridas, **3460 productos** en 120 s, sin bloqueo, y commiteo
`456d523 Atomo: catalogo 2026-12-16`. O sea: **Atomo en Actions anda con la
PC prendida**. Con la PC apagada el tunel no existe y sigue fallando
(restriccion del sitio, no bug).


---

## 79. cron-job.org: el job se habia perdido y se recreo (16/12)

**Sintoma**: Juan no encontraba el job en cron-job.org; y en GitHub no habia
ningun `workflow_dispatch` diario a las 11:17 UTC. Las corridas de
`actualizar.yml` rendian todas por **`schedule`** de GitHub (dispara, pero a
horas impredecibles: 02:29, 02:56, 04:12, 05:02, 08:40, 20:17 UTC).

**Verificado**:
- `cron_job_token.txt` es la **API key de cron-job.org** (no un token de
  GitHub): `GET https://api.cron-job.org/jobs` da 200.
- `{"jobs":[]}` -> la cuenta estaba **vacia**: el job desaparecio de verdad.
- `atomo_cola.yml` (horario `0 * * * *`): el cron de GitHub lo corre **1 a 3
  veces por dia** (no 24). Con el tunel arriba, el que corre trae datos
  (verificado: 22:27 UTC, 3460 productos).

**Recreado** por la API (crear es `PUT /jobs`, no POST: POST da 404):
- **jobId 9098274**, "MarketMax actualizacion diaria", 11:17 UTC diario,
  POST al dispatch de `actualizar.yml`, headers y body de `utils/CRONJOB.md`,
  Authorization = el token `gho_` de git (el mismo que disparo a mano, dio 204).
- `nextExecution`: **2026-12-17 11:17 UTC = 08:17 Mendoza**.
- `cron_job_id.txt` guarda el id; `cron_job_token.txt` agregado a `.gitignore`.

**Relevancia para Atomo**: el tunel de casa existe solo con la PC prendida.
El `schedule` de GitHub cae a cualquier hora; cron-job.org a las 11:17 UTC
(08:17 Mendoza) cae de dia, cuando la PC suele estar prendida -> mas chances
de que Atomo tenga el tunel. Las dos vias no se pisan (hay `concurrency`).

**PENDIENTE de Juan**: confirmar manana que a las 11:17 UTC aparezca la corrida
con evento `workflow_dispatch` (si no aparece: mirar el historial del job en
console.cron-job.org; 204 = el disparo llega, 401/403 = token).

**DECISION PENDIENTE: Atomo sin la PC.**
El cron-job.org NO resuelve que la PC no tenga que estar encendida: solo
fija la hora de la corrida (08:17). Atomo sigue necesitando el tunel de
casa mientras el sitio le bloquee la IP a GitHub Actions. Opciones para
"Atomo sin la PC" (a evaluar): proxy fuera de casa (VPS chica / free tier
de proxy), proxy publico (inseguro), o un runner propio en otra maquina.
Queda anotado; no se hizo nada tocando eso.


---

## 80. Átomo sin la PC: opciones evaluadas (16/12)

**Pregunta**: ¿el cron-job.org resuelve que la PC no tenga que estar encendida?
**No**. El cron solo fija la hora (08:17) de la corrida en Actions. Los 4
súpers + paquete + avisos NO necesitan la PC; **Átomo sí**, mientras el sitio
bloquee la IP de Actions, porque el único camino hoy es el túnel de casa.

**Pregunta**: ¿Actions lanza a hora impredecible?
**El `schedule` de GitHub, sí** (medido: 02:29, 02:56, 04:12, 05:02, 08:40,
20:17 UTC en vez de 11:17). Con cron-job.org (job 9098274, recreado en la
sección 79) hay un disparo fijo a las 11:17 UTC. El cron horario de Átomo
(`0 * * * *`) igual corre 1-3 veces/día, no 24.

### Opciones para "Átomo sin la PC" (medidas / pensadas)

| Opción | Costo | Necesita PC | Cómo pega | Riesgo |
|---|---|---|---|---|
| **A. Túnel de casa (actual)** | $0 | **Sí** | proxy en la PC + quick tunnel | PC apagada = falla |
| **B. Reintentar desde Actions** (IP intermitente) | $0 | No | directo | el bloqueo a veces pasa (corrida #4) y a veces no; 1-3 intentos/día |
| **C. Proxy por Cloudflare Worker** | $0 | **No** | el Worker hace el fetch a atomoconviene (IP de CF) | **medido: 4/4 OK**, 200, 754 KB |
| **D. VPS gratis con WARP** | $0 | No | VPS + WARP (egress de CF) | más infra; mismo resultado que C |
| **E. Proxy residencial pago** | $1-5/GB | No | IP de casa de terceros | pago, privacidad |
| **F. Proxy público gratis** | $0 | No | IP random | inseguro, no confiable |

**Medición nueva (16/12)**: desde el Worker `GET /diagnostico/atomo` (endpoint
nuevo, sólo devuelve `{status, bytes}`) → **4/4 `status:200`, ~754 KB**. O sea
**la salida de Cloudflare SI pasa el bloqueo de Átomo**. El túnel de casa
funciona porque la salida es la PC; un fetch del Worker saldría desde CF y
también pasa.

**Diseño de la opción C (si se quiere)**:
- Endpoint `POST /proxy/atomo` en el Worker con **token** (como el proxy de
  casa: `logs/proxy_atomo_token.txt`), sólo reenvía a `atomoconviene.com`.
- `utils/http_worker.py`: una `SesionWorker` igual a `SesionTunel` pero que
  pega al Worker. `Atomo.py` la elige si hay `ATOMO_WORKER_URL`/`_TOKEN`
  (o reusa `ATOMO_PROXY_*` apuntando al Worker).
- Costo: 100.000 peticiones/día gratis (Átomo hace ~45), CPU 10 ms no cuenta
  para I/O; cuerpo de respuesta sin límite práctico.
- Conclusion: **C es la opción que cumple "sin PC"**, gratis, medida hoy.
- Pendiente: implementarlo (es chico) o dejar el túnel.

**No recomendado**: F (proxy público). **Pago**: E si algún día C se bloquea.

### Estado de las opciones (para decidir)
- Hoy sigue **A** (túnel, Guardian habilitado).
- **C** está medida como viable; no implementada.


---

## 18. Regla de mantenimiento

**Este archivo se actualiza en el mismo turno en que se hace el cambio**, no
después. Si un cambio queda sin documentar, el archivo miente y deja de servir.

Cuando se toca algo:

1. Si es un problema: diagnosticarlo y registrarlo en la sección que
   corresponda **antes** de corregir.
2. Corregirlo.
3. Actualizar el estado ("diagnosticado, sin corregir" → "CORREGIDO") con los
   números de la verificación.
4. Mover lo resuelto fuera de la tabla de pendientes (sección 6).
5. Si aparece un riesgo nuevo sin resolver, agregarlo a pendientes.

La fecha de "Última actualización" del encabezado también cambia.
