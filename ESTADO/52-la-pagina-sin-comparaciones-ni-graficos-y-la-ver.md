## 52. La página sin comparaciones ni gráficos, y la versión sin puerto (13/12)

### Lo que se veía

> Sigo teniendo este problema al ejecutar el .exe en la pc de mi mamá. La
> página aparece con productos, pero no hay ningún cálculo de diferencias ni
> nada como eso, y los gráficos tampoco funcionan.

**No era el puerto.** En su PC el `.exe` es el único MarketMax que corre. Se
midió ruta por ruta contra el `.exe` real y aparecieron **dos** causas, las dos
en el paquete que baja de GitHub:

```
/api/stores                 -> 200  []      <- VACÍO
/api/health                 -> 200  {}      <- VACÍO
/api/history/<ean>          -> 404
/api/product_links/<ean>    -> 404
```

### Causa 1: el paquete de Actions salía sin supermercados

`db/esquema.py` crea la tabla `stores` **vacía**. En la PC tiene los 5 porque se
cargaron a mano alguna vez; en un runner la base se crea de cero en cada corrida
(`db/marketmax.db` está en `.gitignore`), así que la tabla quedaba vacía y
`build_paquete.py` escribía `"supers": []`.

Y `SUPERS_ACTIVOS` en `db/load.py` decía `("vea", "coto")`, **no se usaba en
ningún lado**, y encima tenía 2 de los 5. Nadie activaba nada.

Sin esa lista se apaga todo lo que depende de ella: el semáforo, las columnas
de la comparación y los gráficos. Los **productos** sí se veían porque los
precios de los 5 vienen igual en el paquete (51.949 productos, 11.366 con
diferencias). Eso hacía que pareciera "la base rota".

**Arreglo:** los 5 se siembran en `esquema.py` con `INSERT OR IGNORE`, que es
lo que corre en cada arranque. La PC no se toca (verificado: 5 filas antes y
después, 103.485 productos intactos).

### Causa 2: dos rutas con barra que el adaptador no manejaba

`modo-local.js` manejaba `/api/history?ean=...`, pero la página pide
**`/api/history/<ean>`**. Lo mismo con `/api/product_links/<ean>` y
`/api/manual_product/precios/<ean>`. Daban 404 y la página los lee como `[]`.

Un desencadenante de una línea, pero dejaba los gráficos **siempre** vacíos en la
PC de mamá.

### Verificación, ruta por ruta

| | Antes | Ahora |
|---|---|---|
| `/api/stores` | `[]` | 5 supers |
| `/api/health` | `{}` | `vea: ok, 6656` |
| `/api/history/<ean>` | 404 | 200, 1042 bytes |
| `/api/product_links/<ean>` | 404 | 200, 319 bytes |

El armador ahora **falla** si el paquete sale sin supers o sin esas rutas, así
no vuelve a pasar callado.

### La versión SIN PUERTO: `MarketMax.html`

Pedido del usuario:

> Quiero que sea independiente de un puerto, que funcione para cualquier PC.
> Tampoco quiero seguir usando puertos a menos que sea estrictamente necesario.

**La restricción:** un HTML abierto como archivo (`file://`) **no puede leer un
JSON** con `fetch` — el navegador lo bloquea. Por eso existía el servidor.

**La salida:** embeber los datos en el propio HTML, dentro de
`<script type="application/json" id="mm-datos">`. Un `<script>` embebido sí se
ejecuta. Resultado: **42,5 MB**, doble clic y abre. Sin servidor, sin puerto,
sin instalar nada.

Detalles que hubo que resolver:

- **`</script>` dentro de los datos**: si un nombre de producto lo trajera,
  cortaría el script. Se escapa `<` como `\u003c` (JSON válido, mismo
  significado).
- **`localStorage` en `file://`**: se probó en **Chromium y Firefox** y
  funciona en los dos, incluso después de recargar. Los favoritos se conservan.
- **`location.origin` es la cadena `"null"` en `file://`**, y
  `new URL('/api/x', 'null')` explota. **Chrome lo perdona, Firefox NO**: el
  `.html` abría en blanco en Firefox. Se usa una base fija cuando no hay
  `http(s)`.

### Pruebas

| Archivo | Qué cubre |
|---|---|
| `tests\probar_localstorage_file.py` | Que `localStorage` funcione en `file://` en Chromium y Firefox. **10 OK.** |
| `tests\probar_html_sin_puerto.py` | El `.html` abierto como archivo: productos, 5 supers, semáforo, diferencias, gráficos, links, Gestionar y **que un favorito sobreviva a recargar**. **28 OK (14 por navegador).** |
| `tests\probar_supers_actions.py` | Base nueva → 5 supers; correr el esquema dos veces no duplica. |
| `tests\diag_rutas_exe.py` | Ruta por ruta contra el `.exe` real. |

**El `.exe` sigue andando:** 20/20 en la verificación del armador.

### Para qué sirve cada archivo ahora

```
MarketMax.html   42,5 MB   RECOMENDADO. Sin puerto, sin servidor.
MarketMax.exe     8,3 MB   Sólo si el .html no abre.
marketmax-paquete.zip      por si hay que instalarlo a mano.
```

### Lo que se pierde con el `.html`

**No se actualiza solo.** El `.exe` baja el paquete del día cada vez que se
abre; el `.html` es una foto. Para actualizarlo hay que mandarle el archivo
nuevo. Es el precio de no tener servidor.

También: si se mueve el `.html` a otra carpeta, el navegador lo trata como otro
sitio y **parece** que se perdieron los favoritos. Está escrito en el `LEEME`.

---
