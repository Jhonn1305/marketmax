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
