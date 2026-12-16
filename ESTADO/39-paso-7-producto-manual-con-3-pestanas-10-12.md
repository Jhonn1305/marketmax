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
