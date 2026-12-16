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
