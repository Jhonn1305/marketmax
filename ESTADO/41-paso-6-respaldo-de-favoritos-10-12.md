## 41. Paso 6: respaldo de favoritos (10/12)

### El problema

Los favoritos viven en **dos lugares distintos** según cómo se abra MarketMax:

| Modo | Dónde guarda | Se pierde si… |
|---|---|---|
| Con servidor | base `watchlist`, atado a la cuenta | se borra la cuenta o la base |
| Modo local (PC de mama) | `localStorage` del navegador | se limpia el navegador, cambia de PC |

En los dos casos, **un clic en "limpiar datos de navegación" borra meses de
listas** y no había forma de recuperarlas.

### Lo que se construyó

Dos botones en la cabecera de la pestaña Inventario:

- **💾 Respaldo** → baja `marketmax-respaldo-YYYY-MM-DD.json`
- **📥 Restaurar** → lee ese archivo y vuelve a cargar las listas

El archivo guarda las listas, las alertas **y el nombre de cada producto**. El
nombre no se usa al restaurar (se usa el EAN), pero hace que el archivo se pueda
leer a ojo o abrir en Excel para ver qué había.

La restauración **no borra nada**: agrega. Si un favorito ya está, no se
duplica (la clave es `(usuario, lista, ean)`).

### Lo que lo hace simple: los dos modos usan la misma ruta

`modo-local.js` intercepta `fetch` y sirve `/api/watchlist` y `/api/alertas`
desde `localStorage`. Así que el respaldo **no necesita saber en qué modo está**:
pide las mismas rutas y funcionan las dos. La única diferencia es el header de
autenticación, y para eso está `esModoLocal()`.

Dos trampas que costaron tiempo:

- La marca del modo es **`window.MM_MODO === 'local'`**. `MM_LOCAL` no existe.
- Las alertas vienen con **forma distinta** en cada modo: el servidor devuelve
  `alertas`, `modo-local.js` devuelve `filas`. `filasDeAlertas()` acepta las dos.

### Recordatorio cada 30 días

Si pasaron 30 días sin respaldo, aparece una barra azul arriba del Inventario
con un botón "Guardar ahora". Espera **3 días** entre avisos: si molesta, no se
ignora, se silencia.

### Cómo se probó

```
tests\probar_respaldo.py           ->  14 OK, 0 fallas   (con servidor)
tests\probar_respaldo_rechazos.py  ->   4 OK, 0 fallas   (archivos invalidos)
tests\probar_respaldo_local.py     ->  11 OK, 0 fallas   (paquete, modo local)
```

Los cuatro rechazos, con el mensaje que ve la persona:

```
no es JSON          -> "no se pudo leer"
sin campo formato   -> "no es un respaldo de MarketMax"
formato ajeno       -> "no es un respaldo de MarketMax"
lista vacia         -> "El respaldo no tiene favoritos"
```

### Trampa al probar esto

La prueba con el navegador falló tres veces por el **arnés**, no por el código:

1. Los EAN inventados no existen en la base → el nombre salía `null`.
2. `#register` limita a **5 por hora por IP y vive en memoria** → reiniciar el
   server para volver a probar.
3. La restauración hace **un POST por favorito, en serie**: con `sleep(3)` la
   prueba miraba cuando todavía iba por el primero.

Y una de verdad: **un usuario de prueba quedó en la base** cuando la primera
prueba se cortó, y salió en el paquete de la PC de mama. `limpiar_usuarios_prueba.py`
lo borró.

---
