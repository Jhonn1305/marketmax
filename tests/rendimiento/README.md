# Rendimiento de los scrapers — mediciones

Todas las mediciones son del **1/12/2026**, desde la PC de casa (Mendoza), con
`utils/http_rapido.py`. Los scripts que las produjeron están en
`tests/rendimiento/`.

## Resumen

| Etapa | Antes | Ahora | Ganancia |
|---|---|---|---|
| VEA catálogo | 475 s | 62 s | **7.7x** |
| VEA promociones | 26 s | 17 s | 1.5x |
| COTO catálogo | 118 s | 99 s | 1.2x |
| Jumbo catálogo | 1269 s | 43 s | **30x** |
| Jumbo promociones | 52 s | 11 s | **4.7x** |
| Carga a la base | 19 s | 21 s | — |
| **Total** | **~1.960 s (33 min)** | **~253 s (4,2 min)** | **~7.7x** |

> **COTO es el que menos mejoró, y no es culpa del código.** A la mañana el
> mismo barrido de 60 páginas tardaba 8 s; a la tarde el servidor empezó a
> responder irregular (una misma página tarda 1 s o 45 s, al azar) y ningún
> número de hilos lo arregla. Si vuelve a andar rápido, conviene re-medir.

## Promociones: el resultado es idéntico

Antes de reemplazar `VEA_promotions.py` y `Jumbo_promotions.py` se comparó la
salida completa contra la de los originales: **0 diferencias** en 34.082 filas
(22.311 de VEA + 11.771 de Jumbo), campo por campo.

- Lote máximo: **2000 SKUs**. Con 5000 el endpoint responde 504.
- `curl_cffi` **no es obligatorio**: urllib devuelve el mismo JSON. Se mantuvo
  igual porque ya funciona.
- Reintentos: **el original descartaba lotes en silencio**. En una corrida real
  se perdieron 2 lotes (1133 promos) sin avisar. Ahora reintenta con espera
  creciente y, si igual falla, parte el lote al medio.

## Qué limitaba cada uno

### VEA — el problema era PREGUNTAR, no descargar
Para saber cuántos productos hay en un rango de precio, VEA pide **1 solo ítem**
y lee el header `resources`. El código hacía **220 de esas sondas en serie** con
`time.sleep(0.25)` entre pasos: **264 s de espera pura** sobre 475 s totales.
Descargar las 543 páginas reales, en cambio, costaba ~34 s.

La sonda tarda 0,17 s con la conexión reutilizada. Lo que dolía era la suma.

**Arreglo:** las sondas de un mismo nivel se piden todas juntas (32 en
paralelo), y las páginas de **todas** las hojas se bajan en una sola tanda. Antes
se hacía hoja por hoja: cada hoja pagaba su latencia de arranque antes de que
empezara la siguiente.

### COTO — pedía 10 veces menos por página
`Nrpp` acepta **1000** por página (el código usaba 100). Y desde 2000 devuelve
igual 1000, así que 1000 es el techo. El catálogo son **39 páginas**, no 387.

Además el host `www.cotodigital3.com.ar` responde **301**; el real es
`www.coto.com.ar`. Contra el viejo, cada pedido pagaba un redirect y un
handshake TLS nuevo.

COTO **no** soporta gzip (mandando `Accept-Encoding: gzip` devuelve sin
comprimir), así que no hay nada que ganar por ahí. Es el único con latencia
irregular: pedidos sueltos de 1,2 s, ráfagas de 8 que a veces tardan 30 s. Por
eso importa poco — son 39 pedidos en total.

### Jumbo — no tenía paralelismo real
`MAX_WORKERS = 6` existía pero **no se usaba**: `recorrer()` pedía página por
página y esperaba cada respuesta. Con 24 hilos y conexión reutilizada Jumbo
responde a **12 pág/s** contra 2,4 pág/s, sin un solo error.

## Límites reales de VTEX (corregidos)

Los comentarios del código tenían tres datos equivocados.

| Dato | Antes decía | Real |
|---|---|---|
| Jumbo: tope de `_from` | 5000 (y otro comentario, 1000) | **_from=2500** → 2550 productos |
| VEA: tope de página | 50 | 50 (correcto) |
| COTO: `Nrpp` | 100 | **1000** |

**El tope de Jumbo es fijo, no proporcional:** 2550 productos por consulta, en
Almacén (4751), Hogar y textil (4190) y Tiempo Libre (2157) por igual.

**Cuidado con el header `resources`:** sigue diciendo el total real (ej. 4751)
aunque el `_from` ya pasó el tope. **No sirve para decidir cuántas páginas
pedir.**

## Concurrencia medida (sin bloqueos)

| Super | 6 hilos | 8 hilos | 16 | 24 | 32 |
|---|---|---|---|---|---|
| Jumbo | 2,4 pág/s | 6,2 | 6,0 | **11,9** | 12,5 |
| VEA | — | 2,3 | 8,3 | 8,7 | **14,9** |
| COTO | 0,27 | 0,26 | 0,26 | — | — |

Ninguno devolvió un solo 429/503 con uso moderado. Jumbo se probó con 32 hilos
y 48 páginas: 48/48 OK. **La conclusión es que el servidor no bloquea; bloquearía
la PC por ancho de banda antes que ellos por rate limit.**

COTO es la excepción: su tasa no sube con más hilos (1,8 MB/s con 4, 8 o 16),
porque es el servidor el que frena. Igual da 18 MB/s efectivos con 8 hilos en
paralelo, y solo necesita 39 pedidos.

## Falso positivo que conviene recordar

El conteo "Comparables: 18.011" **estaba inflado**. Contaba productos con precio
no nulo en ≥2 supers, incluyendo filas **sin stock que conservaban el precio de
ayer**. Al limpiar el precio de las filas muertas bajó a **7.581**, que es el
número honesto: precio real y stock real en ≥2 supers.

La página nunca mostró esas filas (`server.js` exige `available = 1 AND price IS
NOT NULL` en todas las consultas), así que **no se perdió nada visible**: solo
dejó de mentir el log.

El bug de fondo: `load.py` marcaba `available = 0` pero **no borraba el precio**,
y además `all_eans` solo incluía VEA y COTO, así que los productos que existían
**solo en Jumbo** nunca se actualizaban.

## Cómo reproducir

```bat
D:\Python\python.exe -u utils\cadena.py
```

Corre las 6 etapas con reintentos y deja el diagnóstico en `logs\cadena_*.json`.
Para una sonda puntual, los scripts `probe_*.py` de esta carpeta miden un límite
a la vez.

## Qué pasa cuando algo falla

`utils\cadena.py` reemplazó a los 5 bloques sueltos de `actualizar.bat`.

**Antes:** si VEA fallaba, la cadena **moría** y no se actualizaba nada. Si una
fuente fallaba a la mitad, se guardaba medio catálogo y `load.py` marcaba miles
de productos como "sin stock" (datos falsos en la página).

**Ahora:**

1. Un fallo **no corta la cadena**: sigue con la etapa siguiente.
2. La etapa fallida se **reintenta al final de la fila** (2 intentos extra, con
   espera de 10 s y después 30 s).
3. Cada catálogo se escribe a un temporal y **solo se consolida si terminó
   bien**. Un catálogo a medias nunca reemplaza al bueno.
4. Si una etapa falla, sus **dependientes se saltean** (sin catálogo nuevo no
   tiene sentido pedir promociones).
5. **COTO reanuda**: la próxima corrida pide solo las páginas que faltaron
   (`utils\checkpoint.py`). Probado matando el proceso a la mitad: la segunda
   corrida pidió solo lo pendiente y terminó con los 38.753 productos intactos.
6. Todo queda en `logs\cadena_<fecha>.log` y `.json`.

**Para diagnosticar:**

```bat
D:\Python\python.exe -u utils\diagnostico.py
```

Explica en castellano qué etapa falló, cuántos intentos tuvo, el mensaje real y
qué significa.
