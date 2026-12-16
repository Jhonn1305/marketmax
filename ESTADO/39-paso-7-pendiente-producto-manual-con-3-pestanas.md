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
