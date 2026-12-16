## 60. Veredictos de EAN y revisión única (14/12)

### "Son el mismo producto": el veredicto queda para siempre

Los 129 que salían en el visor como "los nombres no coinciden entre súpers"
eran la misma duda repetida cada día: `load.py` no tiene con qué decidir si dos
cadenas que nombran distinto al mismo código son el mismo producto o un EAN
cruzado.

Ahora hay botón **"Es el mismo"** en ese grupo. Y una tabla nueva,
`ean_revisados`:

| veredicto | qué hace `load.py` |
| --- | --- |
| `igual` | **no** lo vuelve a marcar (es el mismo producto) |
| `distinto` | lo marca como "EAN cruzado (confirmado a mano)" |

El visor exporta un CSV y `utils/importar_ean_revisados.py` lo carga. El par
específico no vuelve a preguntarse nunca.

### Un escondido revisado no vuelve a salir hasta que cambie de precio

Lo que pidió Juan: los productos que no llegan a la página (cuarentena) se
revisan una vez y no se vuelven a mostrar hasta que cambie algo.

`revisado_precio` guarda con qué precio se revisó cada uno. `generar_invalidos`
saltea los que tienen **el mismo precio** de cuando se miraron; si el precio
cambia, vuelven a salir. Probado: revisado con $100 → no sale; precio $150 →
sale; revisado con $150 → no sale.

De los 42.076 en cuarentena sólo **251 tienen precio**; el resto (41.820) es
"sin stock en ningún súper", que no tiene precio con qué comparar.

### Los 129 son el 0,3% de los productos; los 41.820 son la señal débil

Ojo con esto: el grupo "sin stock" es la señal más floja — es un producto que
no hay hoy, no un error. Revisar 41.820 a mano no tiene sentido: lo que sí
tiene sentido es revisar los de arriba (129 + 88 + 39 = 256) y dejar los otros
para cuando aparezcan con precio.

### Envío a domicilio

Debajo del "¿dónde compro?" del carrito se muestra el **envío**: cuánto falta
para el mínimo y cuándo es gratis. Los umbrales **no** vienen de la API (VTEX
devuelve `shippingData: null` hasta que hay dirección) ni del catálogo: son de
los términos de cada sitio, al 14/12/2026, y se muestran con esa salvedad:

| súper | mínimo de compra | envío gratis |
| --- | --- | --- |
| VEA | $3.500 | — |
| COTO | $10.000 (otra página dice $30.000) | — |
| Jumbo | — | $60.000 con Jumbo Prime |
| Átomo | $500 | — |
| Carrefour | sin dato publicado | — |

Se pueden corregir en `localStorage` (`mm_envio`), así que si cambian la página
no hay que tocar el código.

### El acceso "MarketMax" roto

**Qué era:** un `.lnk` que apuntaba a `MARKETMAX\MarketMax.exe`, un `.exe` de
11 KB del 1/12. Su fuente (`exe\MarketMax.cs`) dice qué hacía: abrir
`http://<IP-de-esta-PC>:3000/api/stats` — el `server.js` de **esta** PC. En la
de Juan no hay servidor corriendo; en la de mamá esa IP no existe. Era de cuando
el `.exe` hablaba con el servidor por red local. Fósil.

**Arreglado:** el acceso ahora abre `dist\paquete\MarketMax.html` (el de siempre).

### La ventana de Átomo: OBSOLETA

Deshabilitada la tarea `MarketMax - Ventana Atomo` y el `.bat` ahora sale a la
primera línea (con un aviso de que no sirve). Existía para levantar el túnel y
mantener la PC despierta hasta que la corrida terminara; con Átomo bajando por
el túnel en 2 minutos, no hay corrida que esperar.

**Y había un bug que ya no importa pero explica el log que vio Juan:** el
`[AVISO] el tunel no se pudo levantar` salía porque `subir_a_github` fallaba
con `getaddrinfo failed` (DNS), no porque el túnel estuviera mal. El túnel sí
estaba.

### Verificado

`probar_ean_revisados.py`, `probar_revisado_una_vez.py`,
`probar_panel_envio.py` (nuevas) + la batería de siempre: verde.

---
