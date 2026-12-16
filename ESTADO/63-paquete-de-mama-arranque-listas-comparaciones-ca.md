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
