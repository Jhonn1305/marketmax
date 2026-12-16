## 54. La lista sin diferencias, los gráficos en blanco y la fecha que no cerraba (13/12)

Los tres síntomas venían del MISMO archivo, `app/public/modo-local.js`: el
adaptador que hace que el `.html` conteste la API sin servidor. El semáforo
funcionaba (eso lo arregló la sección 52), y por eso "parecía" que estaba todo
activo.

### 1. La lista arrancaba con los productos que tienen IGUAL precio

El adaptador ordenaba la vista de diferencias **al revés** que el servidor:

| | servidor | adaptador `.html` |
| --- | --- | --- |
| orden | diferencia DESC | diferencia **ASC** |
| `dif` en la fila | sí | **no existía** |

Con orden ascendente, la lista abría con los 572 productos donde los súpers
tienen exactamente el mismo precio: diferencia 0, con las 5 columnas pintadas
del mismo color. **Se veía como "no hay ninguna diferencia"** aunque hubiera
9.903 con precio distinto. Y como la fila no traía `dif`, la columna
DIFERENCIA quedaba vacía.

Medido antes del arreglo: la vista devolvía `total=10475` y la primera fila
`vea=coto=jumbo=$1.399.999`.

### 2. Los gráficos: `currentHistoryData is not iterable`

La página pide `/api/history/<ean>` y hace `[...currentHistoryData]`: espera una
**lista** `[{date, prices:{...}}]`. El adaptador devolvía el objeto
`{fecha: {super: precio}}` tal cual viene en `datos.json`. La ruta contestaba
200, el `fetch` andaba, y el gráfico igual quedaba en blanco con una excepción
en consola. Se agregó `historialDe()`, que convierte a la forma del servidor.

**Por qué no lo agarraron las pruebas:** `probar_html_sin_puerto.py` chequeaba
`isinstance(hist, dict)`, o sea la forma equivocada. La prueba estaba de acuerdo
con el bug. Ahora chequea la lista, y además que cada fila traiga `date` y
`prices`.

### 3. "Actualizado: 2026-12-13" con los chips diciendo "3 d"

Dos fechas distintas en la misma pantalla. `fecha_datos` salía de
`MAX(date) FROM price_history` **sin filtrar**, así que la corría cualquier fila
suelta. Medido: la única fila del 11/12 era un precio centinela de VEA
(`999999`) y todo el resto era del 10.

Además había **dos locales de prueba** (`loc_110_…`, `loc_111_…`) que quedaron
de mis pruebas, con un precio cargado HOY. `supers` los filtraba, pero
`actualizacion` no: `[('loc_110…', {'fecha': '2026-12-13', 'puntos': 1,
'al_dia': True})]`. O sea, el paquete llevaba la fecha de un local de prueba.

Corregido en dos lugares:
- `build_paquete.py`: `fecha_datos` y `actualizacion` solo se calculan sobre
  los 5 documentos.
- El adaptador calcula la fecha del encabezado como la **más reciente de los
  cinco** súpers.

Ahora: encabezado `2026-12-11`, VEA `2 d`, el resto `3 d`. Coherente.

**Y esos dos locales no se podían limpiar**: `limpiar_pruebas.py` cortaba con
"nada que borrar" si no había usuarios de prueba, antes de mirar los locales
huérfanos. Arreglado y corridos: 2 locales borrados, las 2 cuentas reales
(`raderlycampos`, `juanserra`) intactas.

### Lo que se midió después

| | antes | después |
| --- | --- | --- |
| `/api/products?vista=diff` | 10.475 filas, diferencia 0 arriba | **9.903**, diferencia **-76%** arriba |
| columna DIFERENCIA | vacía | -76% / -74% / -70% |
| gráfico | 0 píxeles, excepción | **24.543 píxeles**, 3 líneas, varianza real |
| encabezado | 2026-12-13 (contra chips "3 d") | 2026-12-11 = último dato real |

Pruebas: `probar_html_sin_puerto.py` **verde en Chromium y Firefox** (con el
chequeo del historial corregido y uno nuevo para la forma de la lista),
`probar_rutas_modo_local.py`, `probar_exe_abre_html.py`, `probar_gestionar.py`
y `armar_paquete.py --verificar` 19/19.

### Lo que sigue siendo cierto (no es un bug)

Los cinco súpers traen datos del **10/12** y VEA del **11/12**. Los chips dicen
"3 d" porque **es así**: la última corrida completa fue la #14 del 13/12 a las
02:56, y el scraping de esa corrida trajo datos de esos días. Se arregla solo
con la corrida del **lunes 14 a las 08:17**, que ya lleva el seed de `esquema.py`
(sección 53) y va a dejar el paquete con los 5 súpers.

### Pendientes de esta sección

- **Sigue haciendo falta una corrida nueva** para que los precios sean del 14.
  No se puede forzar desde acá sin el token de GitHub (ver sección 53).
- La fila centinela `999999` de VEA sigue en la base: no afecta la fecha ya,
  pero es un precio falso que puede aparecer en una comparación.
- Reiniciar la PC para borrar la carpeta vieja bloqueada (sección 53).

---
