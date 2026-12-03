# ÁTOMO — Diagnóstico y plan de acción

Fecha: 2/12/2026. Todo lo de abajo está **medido contra el sitio real**, no supuesto.
Cada número salió de una sonda; las sondas quedan en `tests/atomo/`.

---

## 1. Dónde vive el sitio (y por qué esto importa)

| Dato | Valor real |
|---|---|
| Dominio | **`atomoconviene.com`** (sin `.ar`) |
| Reales | `www.atomoconviene.com.ar` y `atomoconviene.com.ar` **NO EXISTEN** (DNS) |
| `atomo.com.ar` | 301 → `https://atomoconviene.com/` |
| Raíz | 301 → `/atomo-ecommerce/` |
| **Base de todo** | **`https://atomoconviene.com/atomo-ecommerce/`** |
| IP | `143.198.180.33` (DigitalOcean) |
| Servidor | Apache/2.4.41 (Ubuntu), PHP (cookie `PHPSESSID`) |
| Plataforma | **PrestaShop** (tema `atomoonline`) |
| Zona | **"Supermercado Online en Mendoza"** — es local, no nacional |

**Aviso del documento anterior**: decía `atomoconviene.com.ar`. Es falso, el DNS no resuelve.
La sonda de noviembre quedó vieja.

---

## 2. Lo que se puede leer del listado (sin entrar a cada producto)

Cada `<article class="product-miniature">` ya trae **todo**:

| Dato | De dónde sale | Fiabilidad |
|---|---|---|
| **EAN** | final de la URL: `...--7798430090038.html` | 100/100 en la muestra |
| **precio** | `<span class="price">7.500,00 $</span>` | verificado 3 fuentes |
| **stock exacto** | `data-stock="12"` | número real, no booleano |
| **nombre** | `h2.product-title > a` | — |
| **link** | el `href` del `<article>` | — |
| **productId** | `data-id-product` | — |
| **en oferta** | flag `on-sale` / `¡En oferta!` | ver §5 |

**Esto es lo que hace rápido al scraper**: no hay que pedir la ficha de cada producto.
La ficha solo hace falta para la verificación por muestreo.

---

## 3. Precio: tres fuentes que coinciden

| Fuente | Ejemplo |
|---|---|
| Listado | `848,00 $` |
| JSON-LD de la ficha (`offers.price`) | `848` |
| Bloque `current-price-display` de la ficha | `848,00 $` |

**Medido: 10/10 coinciden en las tres.**

### Trampa encontrada: la ficha tiene VARIOS precios
Un producto de `$1.990` muestra además `12.347` y `600` — son módulos de
**cuotas / "precio restante"**, no el precio del producto.

- ❌ **NO** usar "el primer `<span class="price">` de la ficha": da `12.347`.
- ✅ Usar `offers.price` del JSON-LD, o `current-price-display` dentro de `.product-prices`.

Este es el error más fácil de cometer y el que más caro sale: inflaría precios hasta 6x.

### Parseo del formato argentino
`precio_ar("1.234.567,89 $") -> 1234567.89`. Probado 8/8:

```
si hay coma  -> la coma es decimal, los puntos son miles
si no hay coma -> los puntos son miles
```

---

## 4. Stock: el problema REAL (el mismo de Carrefour)

**Átomo lista productos AGOTADOS con precio y hasta con botón de compra.**

En `ofertas`, de 100 productos: **4 fuera de stock y los 4 tienen precio visible**.

Cómo se detecta:

| Señal | Valor |
|---|---|
| `data-stock="0"` o ausente + texto | `Fuera de stock` |
| JSON-LD `availability` | `http://schema.org/OutOfStock` |
| `data-allow-oosp` | `0` = no se puede comprar sin stock |

**Verificado en la ficha del EAN `7791337010260`: las tres señales dicen lo mismo.**

### Por qué esto es crítico (ya nos pasó)
Es **exactamente el bug de Carrefour** que dejó 18.406 filas con precio muerto:
1. Inflan el conteo de "comparables".
2. Ensucian el historial con precios que no existen.
3. Si el producto vuelve, el cartel de oferta viejo sigue pegado.

**Regla**: `available=0` ⇒ `price = NULL`. Ya está en `load.py`, pero solo corre
para los supers que respondieron (`carrefour_ok`, etc.). Hay que agregar Átomo a esas tuplas.

---

## 5. Descuentos: NO hay descuento calculable

Los 100 productos de la categoría "Ofertas" tienen la flag `on-sale`, pero:

- ❌ **ninguno** tiene `regular-price` (precio tachado)
- ❌ **ninguno** tiene `listPrice` en el JSON-LD
- ❌ **ninguno** tiene `discount-percentage`

**Conclusión**: Átomo marca "en oferta" sin mostrar contra qué precio.
Igual que las promos condicionales de Carrefour.

**Decisión**: `discount = NULL`. **No se inventa un porcentaje.** Poner `"En oferta"`
en la columna de descuento rompería el formato `X%Dto` de la página y no informa nada.

---

## 6. Regionalización: NO aplica (a diferencia de Carrefour)

- Átomo **es de Mendoza** por definición (17 menciones, mapa centrado en Mendoza).
- Las ciudades (`idxrcarriercities`) solo cambian **el costo de envío**, no el precio.
- No hay `regionId` que inyectar, ni cookie de sucursal.

**Por lo tanto el precio es el mismo para toda la base.** Es una ventaja: no hay
riesgo de guardar precios de Buenos Aires como pasó con Carrefour.

---

## 7. El límite que condiciona todo: el sitio NO aguanta concurrencia

| Hilos | Velocidad | Resultado |
|---|---|---|
| **1** | 0.38 pag/s | 16/16 ok |
| **4** | **0.92 pag/s** ← óptimo | 16/16 ok |
| **6** | — | se colgó |
| **8** | 0.14 pag/s | **solo 8/16** |

### Y se bloquea la IP
Con 8 hilos el sitio **cortó el puerto 443 para mi IP**:

| Prueba | Resultado |
|---|---|
| `TCP 143.198.180.33:443` | **timeout, el socket ni abre** |
| `TCP :80` | responde 301 en 326ms |
| `www.coto.com.ar` | 200 en **141ms** (mi red anda) |
| Duración | **19 minutos** de bloqueo |

Es un firewall por IP a nivel de puerto. **No es Cloudflare**, no hay challenge que resolver.

### Reglas que salen de esto
1. **4 hilos como máximo**, nunca 6 u 8.
2. **Pausa entre pedidos** por hilo (~300ms).
3. **Backoff largo** ante timeout (30s, no 3s): reintentar rápido alarga el bloqueo.
4. Si se corta 3 veces seguidas ⇒ **abortar con checkpoint**, no insistir.

---

## 8. Tamaño del catálogo

13 categorías raíz. Suma **4.463** con solapamiento; el catálogo real ronda **3.700**.

| Categoría | Productos | Páginas (100/pág) |
|---|---|---|
| almacen | 1.534 | 16 |
| ofertas | 772 | 8 (duplica otras) |
| perfumeria | 602 | 7 |
| bebidas | 387 | 4 |
| limpieza | 295 | 3 |
| modanino-y-libreria | 260 | 3 |
| sin-tacc | 221 | 3 |
| lacteos-fiambres | 132 | 2 |
| hogar-bazar | 101 | 2 |
| mundo-bebe | 47 | 1 |
| mascotas | 43 | 1 |
| suplementos-y-dietetica | 42 | 1 |
| carnes-y-congelados | 27 | 1 |

**Paginación**: `?page=N`, **100 productos por página**, funciona (verificado página 2 ≠ página 1).

`?p=N` NO funciona (es ignorado y devuelve la página 1). Usar `?page=`.

**Tiempo estimado**: ~40 páginas × 16 categorías → ~45 páginas en total.
A 0.92 pag/s ⇒ **~50 segundos**. Muy por debajo de los 4 minutos de la cadena.

---

## 9. Plan de acción

### Fase 0 — Sondas (hecho, todo medido)
`tests/atomo/` con las sondas numeradas. Todo lo que afirma este documento tiene su sonda.

### Fase 1 — Scraper (`ATOMO/Atomo.py`)
Reutiliza **`utils/http_rapido.py`** tal cual (es agnóstico del sitio) pero con
`hilos=4`, `timeout=45` y esperas largas.

1. Leer la home ⇒ extraer las 13 categorías raíz con `data-depth="0"`.
2. Para cada categoría: leer la página 1, sacar el total de `Mostrando 1-100 de N`,
   calcular las páginas y pedir el resto.
3. Parsear cada `<article>`: EAN (URL), precio, stock, nombre, link.
4. **Deduplicar por EAN** (un producto vive en varias categorías).
5. Saltar `ofertas` al recorrer si ya se cubrió el resto (opcional, pero ahorra 8 páginas).
6. Escribir JSONL con **los mismos campos que los otros supers**:

```json
{"ean":"7798430090038","name":"ACETO BALSAMICO...","brand":null,
 "price":7500.0,"list_price":null,"discount":null,
 "available":true,"stock":12,"link":"https://...",
 "unit_multiplier":1,"cats":["ACETO"],"product_id":"88016",
 "fuente":"atomo","scraped_at":"..."}
```

**`unit_multiplier: 1` siempre.** Átomo vende por unidad; no hay precio por kg
como el `unitMultiplier=0.5` de Carrefour (ese fue un bug que nos costó tiempo).

### Fase 2 — Verificación (4 capas)
1. **Conteo**: los productos traídos ≥ el total declarado por el sitio por categoría.
2. **Muestra contra la ficha** (1 de cada 20 pedidos): precio del listado == `offers.price`
   del JSON-LD. Si falla más del 1%, abortar.
3. **Guardia de precios**: comparar contra el JSONL anterior; si >2% cambia **más de 5x**,
   abortar (error de unidades o de parseo).
4. **EAN cruzado**: `gtin13` de la ficha == EAN de la URL (ya verificado 6/6).

### Fase 3 — Integración
1. `db/load.py`: agregar `ATOMO_FILE`, `MIN_LINES_ATOMO=500`, el campo al tuple
   (26 → 31), y Átomo a `all_eans`, a `SUPERS_ACTIVOS`, a las tuplas de limpieza
   y al conteo de cuarentena.
2. `db/migrar_multi_super.py`: `activo = 1` para `atomo`.
3. `utils/cadena.py`: etapa nueva `atomo` entre `carrefour` y `carga`.
4. Página: ya es dinámica (`SELECT ... FROM stores WHERE activo = 1`), **no hay que tocar nada**.
   Solo definir el color de Átomo.

### Fase 4 — `actualizar.bat`
La etapa entra sola por `cadena.py`. El `[1/3]` pasa a `[1/4]` si se cuenta.

---

## 10. Problemas del pasado que se repiten acá

| Problema ya sufrido | Dónde aparecería en Átomo | Cómo se evita |
|---|---|---|
| Precio muerto con stock 0 (Carrefour, 18.406 filas) | §4: agotados con precio | `available=0 ⇒ price=NULL` |
| Productos solo de un super congelados (Jumbo, 6.877) | fruta sin nodo web | `all_eans` incluye Átomo |
| Comparables inflados (18.011 → 10.288) | precios sin stock | la limpieza va **después** del INSERT |
| Columna corrida en el tuple | 26 → 31 campos | desempaquetar **entero**, con `*_` al final |
| Valor en unidades equivocadas | ninguno (siempre por unidad) | guardia de 5x |
| Fuente caída borra datos | bloqueo de IP (§7) | fuente ausente ≠ fuente vacía |
| Formato de descuento inconsistente | §5: no hay descuento | `NULL`, nunca inventar |

---

## 11. Lo que NO se hace (y por qué)

- **No se piden las 3.700 fichas**: el listado ya es exacto (10/10) y las fichas
  son la parte que más cuesta. Solo 1 de cada 20 para verificar.
- **No se usan más de 4 hilos**: medido, 8 hilos bloquea la IP 19 minutos.
- **No se inventan descuentos**: Átomo no publica el precio anterior.
- **No se recorre el árbol completo de 355 categorías**: las 13 raíces ya incluyen
  a sus hijas (verificado: `almacen` = 1.534 incluye sus subcategorías).
