## 23. Pestaña Inventario (listas, favoritos y avisos)

Dos pestañas arriba de todo: **🛒 Comparar** (la tabla de siempre) y
**📋 Inventario**. La de inventario **tapa** la tabla, no la borra: filtros,
búsqueda y página quedan como estaban.

### Lo que es y lo que no es

**Es** la gestión de **listas nombradas** y de la **campanita**. **No** lleva
cantidades ni consumo: sin un registro diario manual el número queda viejo y
miente, que es lo que ya se había descartado.

**Las listas son la `watchlist` de siempre** (`watchlist.list_name`). No hay
tabla nueva. Consecuencia importante: lo que se agrega en Inventario aparece
también con la ☆ en Comparar — **es la misma lista, no una copia**.

### La lista se llama "Favoritos", no "General"

El código llamaba `'General'` a la lista por defecto y la UI decía "⭐
Favoritos": la pestaña mostraba una lista vacía con los favoritos existiendo.
`utils\renombrar_lista_favoritos.py` renombra `General` → `Favoritos`
(simula sin `--aplicar`). Corridas las 13 filas de `raderlycampos`.

### Qué se puede hacer

| Acción | Cómo |
|---|---|
| Crear lista | `+ Nueva`. La lista vacía vive en `localStorage` (`marketmax_listas_vacias`), porque la watchlist es por producto |
| Añadir | `+ Añadir producto` → busca con el mismo motor de la app → Enter muestra 8 resultados → click agrega |
| Sacar uno | ✕ en la fila |
| Sacar varios | Tildar → `Quitar de la lista` |
| Avisar / no avisar varios | Tildar → `🔔 Avisar` / `🔕 No avisar` |
| Copiar la lista | `📋 Copiar` → texto plano al portapapeles, para WhatsApp |
| Ver precio | Mejor precio con stock y en qué súper. Si no hay, `—` |

### Bugs encontrados y corregidos en el camino

1. **`nombreSuper(undefined)` explotaba** con `Cannot read properties of
   undefined (reading 'toUpperCase')`. `mejorPrecioDe` recorría
   `Object.values(prices)` y el súper se leía de `p.store_id` (que no existe).
   Corregido con `Object.entries` y `nombreSuper` tolerante a `null`.
2. **El desplegable de sugerencias tapaba las pestañas.** Ningún click cierra
   el foco del buscador, así que quedaba abierto sobre 🛒/📋. Además, la
   respuesta que ya estaba en vuelo al apretar Enter **volvía a abrir** la caja
   después de cerrarla. Tres arreglos: `cerrarPorAccion()` (cierra + suelta el
   foco + `sugCancelar`), `pedirSugerencias` no pinta si `pestanaActual !==
   'comparar'`, y el bloqueo de respuesta tardía.
3. **Crear una lista no hacía nada.** `dibujarInventario` vuelve a pedir la
   watchlist y, como la lista nueva no tiene productos, se la descartaba en el
   mismo repintado. Ahora `crearLista` la agrega a memoria **antes** de dibujar.
4. **La lista desaparecía al quitarle el último producto** y el panel saltaba a
   Favoritos. `cargarListas` sacaba de `listasCreadasSesion` las listas que ya
   tenían productos, y eso incluía la que se estaba vaciando. Ahora las listas
   creadas **nunca** se sacan solas: solo se van si el usuario las borra.
5. **Buscar por EAN no encontraba nada.** El EAN no estaba en el índice: `q=
   7795323775348` devolvía 0. Ahora el EAN entra como token exigible y suma
   `+5000` si coincide exacto, así pegar un código de barras deja ese producto
   primero.

### Verificado

`tests\revision\probar_inventario_completo.py`, con el usuario real:

```
lista creada: Prueba | listas: [⭐ Favoritos 13, 📋 Prueba 0] ...... OK
resultados de búsqueda: 8 ......................................... OK
items en la lista Prueba -> 1 ..................................... OK
con campanita: 1 .................................................. OK
en Comparar, la estrella de 7795323775348 esta: True .............. OK
items despues de quitar: 0 ........................................ OK
RESULTADO: TODO OK
```

Búsqueda después del cambio del EAN (no se rompió nada):

```
leche                    539 resultados  312 ms
queso crema              114 resultados  202 ms
Vaso T/l Valencia 395 Ml   1 resultado   119 ms
7795323775348              1 resultado   127 ms   <- antes: 0
```

Regresión: alertas Nivel 1 (`OK - coinciden`) y grupos (`TODO OK`) siguen
verdes. La base queda con los 13 favoritos y la lista `Prueba` borrada.

**Respaldos:** `db\marketmax.antes-inventario.db` (antes del renombre de la
lista).

---
