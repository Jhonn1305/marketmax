## 59. Herramientas: visor que se regenera, caza de EAN cruzados y "¿dónde compro esta lista?" (14/12)

### 1. El visor de inválidos se regenera solo

Era una foto del 4/12, hecha por `150_tres_senales.py`, **un script que no está
en el repo**. Sin generador, la herramienta quedaba con datos viejos para
siempre.

`utils/generar_invalidos.py` la reconstruye con la base del momento. No inventa
señales: usa `products.quarantine_reason`, que es lo que ya calcula `load.py`
(si mañana aparece una señal nueva, sale sola). Agrupa por motivo, ordenado por
lo que más puede estar escondiendo un producto que **sí** se puede comprar:

| grupo | cuántos (14/12) |
| --- | --- |
| Los nombres no coinciden entre súpers | 129 |
| Ya no está en el súper | 88 |
| VEA lo marca sin stock pero tiene precio | 39 |
| Sin stock en ningún súper | 41.820 |

Se marca ✓/✗ por producto y queda en el navegador; "Generar reporte" baja un
CSV. Es una **etapa nueva de la cadena** (`visor`, después de `carga`): así se
rearma todos los días sin acordarse de nada. Si falla, no rompe la corrida —la
corrección de datos ya terminó—.

**Pendiente:** el otro visor de "Revisar productos" (la muestra para revisar a
mano, del 2/12) no se toca: no se encontró el script que lo armaba y no está
claro qué regla usaba para elegir la muestra.

### 2. Caza de EAN cruzados, dentro del monitor

Panel nuevo en `monitor.html`: productos donde el mismo código vale **3x o
más** en un súper que en otro. Sirve para encontrar dos cosas distintas —
EAN cruzado (dos productos con el mismo código) y error de unidad (uno lo vende
por kg y el otro por unidad)—.

Se revisa de a uno con ✓/✗, queda guardado en `localStorage` y sobrevive a
recargar. Hoy hay **28**.

La base también detecta esto a 6x (`load.py`, "Diferencia extrema") y los manda
a cuarentena; el panel mira desde 3x y sólo productos **fuera** de cuarentena,
que son los que sí llegan a la página.

### 3. "¿Dónde compro esta lista?", en el carrito

Debajo del ahorro del carrito aparece:

- **por súper**: cuántos productos de la lista tiene cada uno y cuánto saldría
  comprarlos todos ahí;
- **si un súper tiene la lista completa**, cuál es y el total en una parada;
- **el reparto**: cada producto donde está más barato, con cuántas paradas son
  y cuánto te ahorrás contra comprar todo en uno.

**El error que hubo que corregir:** la primera versión ordenaba por cobertura
pero comparaba el total del que **más cubre** (6 de 8 productos) contra el
reparto (8 de 8). Daba que hacer paradas salía **más caro**, porque comparaba
listas de distinto largo. Ahora el ahorro sólo se calcula si hay un súper que
cubre la lista entera; si no, viene `null` y la página no muestra el número.

Medido con 6 productos donde hay mucha diferencia:

```
jumbo      6/6  $185.252   <- uno solo
coto       4/6  $ 55.122
reparto: 2 paradas $117.011 -> ahorrás $68.241
```

**Y el carrito ahora anda en el `.html`.** Antes el adaptador contestaba
`503 "necesita el servidor"`, así que en la PC de mamá el carrito y este panel
no existían. `modo-local.js` calcula lo mismo con los precios del paquete,
con la misma forma de respuesta que `server.js` (los dos hay que tocarlos
juntos).

### Verificado

`probar_mejor_super.py`, `probar_panel_super.py`, `probar_visor_invalidos.py`,
`probar_monitor_cruzados.py`, `probar_carrito_local.py` (nuevas), más
`probar_html_sin_puerto.py`, `probar_categoria_filtro.py`,
`probar_login_local.py` y `probar_retomar_cadena.py`: **todo verde**.

### Pendientes de esta sección

- **El acceso "MarketMax" sigue roto** (apunta al launcher de red de 11 KB).
- El generador del visor "Revisar productos" no existe; esa foto sigue del 2/12.
- El token `gho_...` filtrado sigue sin revocar.

---
