# MARKETMAX — Estado del proyecto

Última actualización: 4/12/2026
Comparador de precios de supermercados regionalizado a **Mendoza, Argentina**.
Cinco cadenas: **VEA, COTO, Jumbo, Carrefour y Átomo**.

```
scrapers Python → JSONL → SQLite → servidor Node/Express → página web
                                      ↓
                              túnel Cloudflare
```

Actualización automática diaria a las **08:00**.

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

**A vigilar — Jumbo:** antes había 4.664 descuentos (40%), ahora 701 (6%). La
muestra de 300 proyectaba ~370, así que el endpoint devuelve más de lo esperado,
pero no se puede descartar que se estén perdiendo promos reales.

**Corregido el 4/12 — promos desincronizadas:** los dos casos reportados (Pack
KREA de Jumbo y Gorro URB de VEA) tuvieron la misma raíz. Ver secciones 5, 6 y
7: el paso de promociones SÍ corría a diario, pero el rastro de lo que pasó el
18/11 se perdió. Para que no vuelva a pasar en silencio, el informe diario
(sección 8) ahora reporta **descuentos vencidos y nuevos** de cada corrida.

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
