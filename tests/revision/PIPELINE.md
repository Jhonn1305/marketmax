# Pipeline de verificación — labels, cajas y elementos por supermercado

Fecha: 2/12/2026. Estado actual y plan. **Paso a paso**: cada etapa se cierra
antes de empezar la siguiente.

---

## 0. Punto de partida: lo que ya se detectó

### ✅ Resuelto: muestra manual
`tests/revision/generar_muestras.py` escribe
`D:\Escritorio\Revisar productos MarketMax.html`: 10 productos al azar por
supermercado, con el nombre listo para copiar y pegar en el buscador.

### 🚨 Encontrado: los precios de Carrefour se van de sincronía
El caso reportado (Nestlé chocolate con maní 90g):

| Fuente | Precio | Descuento |
|---|---|---|
| Web (lo que ve el cliente) | `$ 3.465,00` | `55% Off` |
| API de hoy | `3465` | `ListPrice 7700` → `-55%` |
| **Nuestra base** | **`$1.887,3`** | **`-75%`** |

**Auditoría de 120 productos al azar contra la API en vivo:**
- **45,8% no coincide** (55 de 120)
- Descuentos: 29 bien, 3 mal (los descuentos en sí están bien calculados)
- El problema **no es la región**: el precio es idéntico con y sin `regionId`,
  y con cada una de las 9 sucursales de Mendoza.
- **No es un bug de código**: re-ejecutando `slim()` del scraper real sobre la
  API de ahora, ese producto da `3465 / -55%`, o sea lo correcto.

**Causa**: Carrefour **rota las promos durante el día**. Medido en el historial:
**18,2% de los precios cambia de un día para el otro**. El JSONL se hizo a las
13:59 y a las 15:30 ya había cambiado una parte.

**Consecuencia práctica**: cualquier precio que mostremos de Carrefour tiene
poca vida. No es que "no se tomó el descuento": es que el dato ya venció.

### Lo que hay que decidir antes de tocar código
1. **¿Cuánto tiempo de vida aceptable?** A 18% de rotación diaria, un scrape a las
   08:00 está vencido a la tarde. Opciones:
   - (a) aceptarlo: el precio es "el de las 08:00", y la página lo dice.
   - (b) scrapear 2 veces al día (duplica el riesgo de bloqueo en Átomo).
   - (c) no mostrar precio de Carrefour cuando el descuento cambió mucho.
2. **¿Qué significa "correcto"?** ¿El precio de la web pública, o el de la API
   con la sesión/región de Mendoza? Hoy coinciden, pero hay que fijarlo.

---

## 1. Qué se quiere verificar (por super)

Para cada supermercado, tres cosas que hoy se toman y **nunca se confirmaron
contra lo que ve el cliente**:

| # | Qué | Cómo se ve mal |
|---|---|---|
| A | **Stock / disponibilidad** | Se muestra disponible algo agotado (o al revés) |
| B | **Precio exacto** | El número guardado no es el de la web |
| C | **Descuento** | El % no corresponde a ese producto |

Para cada uno hace falta saber **dónde está el dato en el sitio de cada super**,
porque los cinco publican distinto.

---

## 2. Elementos por supermercado (a confirmar uno por uno)

Esta tabla es el núcleo del pipeline. **Cada celda hay que verificarla contra el
HTML real**, no suponerla.

| Super | Label de stock | Label de precio | Label de descuento | Estado |
|---|---|---|---|---|
| **VEA** | `IsAvailable` + `AvailableQuantity` (VTEX) | `commertialOffer.Price` | `ListPrice > Price`; promos en `_v/search-promotions` | ⬜ revisar |
| **COTO** | a definir en el HTML | a definir | a definir | ⬜ revisar |
| **Jumbo** | `IsAvailable` + cookie de sesión ⚠️ | `commertialOffer.Price` | `ListPrice`; promos en API | ⬜ revisar |
| **Carrefour** | `IsAvailable` (requiere `regionId`) | `Price` ✅ coincide con la web | `ListPrice > Price` ✅ | ✅ API / ⚠️ rotación |
| **Átomo** | `data-stock="N"` + texto `Fuera de stock` ✅ | `<span class="price">` ✅ 3 fuentes coinciden | **no publica** (marca `on-sale` sin precio anterior) ✅ | ✅ verificado |

### Aviso sobre Jumbo (problema conocido y sin resolver)
Si la cookie `jumbo_session.json` vence, Jumbo **devuelve stock falso**
(`IsAvailable=True`, `AvailableQuantity=100`) y **precios de otro super**.
Detección: Aceite Cocinero aparece como `available = 1`.
**El pipeline tiene que detectar esto**, no solo comparar números.

---

## 3. Cómo debe funcionar el pipeline

### Etapa 1 — Verificación por muestreo (barata, corre siempre)
Para cada super, tomar N productos al azar **de los que tienen stock y precio**,
ir a la página real del producto y leer el precio/stock/descuento **del HTML que
ve el cliente**. Comparar con la base.

- Costo: N pedidos por super. Con N=50 son 250 pedidos.
- Falla si: >1% de los precios no coinciden.
- **No reemplaza** al scraper: lo audita.

### Etapa 2 — Verificación por etiquetas específicas (la que pediste)
En vez de comparar números pelados, buscar **el elemento concreto** que cada
super usa para indicar estado:

```
stock:      ¿qué dice el HTML cuando NO hay stock?  (texto, clase, atributo)
precio:     ¿qué elemento tiene el número que paga el cliente?
descuento:  ¿qué elemento muestra el % y contra qué precio?
```

Se documenta cada uno en una tabla y se usa como **selector de verificación**.
Cuando un super cambia el diseño, el selector deja de encontrarse y **el
pipeline avisa** en vez de devolver un número viejo en silencio.

### Etapa 3 — Guardia de rotación (para Carrefour)
Con 18% de cambio diario, un `>5x` no alcanza. Agregar:
- registrar **cuándo** se scrapeó cada precio (hoy el JSONL no tiene `scraped_at`
  en Carrefour: VEA/COTO/Jumbo tampoco).
- mostrar en la página la **hora del dato** por super.
- opcional: marcar el precio de Carrefour como "puede haber cambiado" si el
  scrape tiene más de N horas.

---

## 4. Orden de trabajo (paso a paso)

1. **Cerrar la paleta de Átomo** ✅ (hecho: rojo `#c8102e` + letras blancas +
   detalles amarillos `#ffd200`).
2. **Revisión manual con el archivo del Escritorio.** Anotar qué productos fallan.
3. **Confirmar los selectores de cada super** (sección 2), uno por uno, con la
   ficha real de un producto de cada uno.
4. **Escribir el verificador por muestreo** (etapa 1) y correrlo en los 5 supers.
5. **Decidir qué hacer con Carrefour** (sección 0, opciones a/b/c).
6. **Agregar `scraped_at`** a los 5 JSONL y mostrarlo en la página.
7. Recién ahí: automatizar dentro de `cadena.py`.

---

## 5. Lo que NO se hace todavía

- **No se toca el scraper de Carrefour** hasta decidir la opción (a/b/c) de la
  sección 0. El código está bien; el problema es la frecuencia.
- **No se inventan selectores**: cada uno se saca del HTML real.
- **No se corre el verificador en todos los productos** (serían 58.000 pedidos):
  primero por muestreo, y solo se amplía si la muestra falla.
