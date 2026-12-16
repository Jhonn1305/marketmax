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
