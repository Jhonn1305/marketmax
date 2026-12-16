## 78. Átomo en Actions: el bug de la cola y el túnel; lista renombrar/eliminar (16/12)

### a) Átomo en Actions: cuál es el estado real y por qué falla
Se revisó lo que pasa de verdad (logs de las corridas por la API):

- **El reintento horario (`atomo_cola.yml`) corría SIN el túnel**: el workflow
  NO pasaba `ATOMO_PROXY_URL` / `ATOMO_PROXY_TOKEN` (están sólo en el `env`
  de `actualizar.yml`). El log de la corrida de las 21:35 lo dice:
  `[>] intento directo` → Atomo se bloquea por IP y falla.
- `utils/cola_atomo.py` **también descartaba el proxy en Actions**: su regla
  6/7 usaba `pc_encendida()` (que es False en Actions porque CI está seteado)
  y decía "en Actions no hay proxy". Eso asumía que el túnel no se podía usar
  desde Actions, y es falso: `Atomo.py` lee las variables y usa
  `SesionTunel` si están.
- **El túnel de casa estaba caído** (PC apagada) y la tarea
  `MarketMax - Guardian` (que lo levanta al iniciar sesión) estaba
  **Deshabilitada**. Sin túnel, el secreto apuntaba a una URL muerta.

**Arreglado**:
1. `atomo_cola.yml`: `env` a nivel workflow con `ATOMO_PROXY_URL` /
   `ATOMO_PROXY_TOKEN` (los secretos, como en actualizar.yml).
2. `cola_atomo.py` `decidir`: si `ATOMO_PROXY_URL` está en el entorno (en
   Actions o en la PC), el intento va `PROXY: se usa el tunel de casa`; ya no
   depende de `pc_encendida()`.
3. Tarea `MarketMax - Guardian` **rehabilitada** y arrancada; el túnel quedó
   arriba con URL nueva (`...trycloudflare.com`) y `tunel_atomo.py
   --sincronizar` actualizó los secretos `ATOMO_PROXY_URL`/`TOKEN`.
   Verificado: proxy 8099 responde 200 con token y vía túnel
   `/atomo-ecommerce/833-ofertas` da 200 (755 KB).

**Restricciones que siguen vigentes**:
- El sitio bloquea IPs de datacenter: **sin túnel, Atomo NO anda desde
  Actions**. No es un bug, es cómo responde atomoconviene.com.
- El túnel rápido (`trycloudflare.com`) sólo existe **mientras la PC está
  prendida** y con el Guardian/`tunel_atomo.py` corriendo. Si la PC se
  apaga, el secreto queda apuntando a una URL muerta y Atomo vuelve al
  bloqueo.
- El remedio real para "Atomo fuera de la PC" sería un proxy fuera de casa
  (pendiente de decisión). Hoy: PC prendida → túnel → Atomo OK.
- El bug viejo del `env` en el paso (corrida #6) fue el mismo tipo de error:
  la variable estaba en un paso y Atomo corre en otro. Está documentado en la
  sección 44.

### b) Botones de la lista en la cabecera del inventario
- Se sacó el ✎ por lista y el doble clic para renombrar
  (`pintarBotonesListas` volvió a botones simples).
- En la cabecera, junto a **💾 Respaldo / 📥 Restaurar**, ahora están:
  **✎ Renombrar** y **🗑 Eliminar lista** (actúan sobre la lista que se está
  viendo, `listaActual`).
- **Renombrar**: mismo endpoint `POST /api/watchlist/renombrar`.
- **Eliminar**: `POST /api/watchlist/eliminar` (server + modo-local): borra
  las filas de esa lista; Favoritos no se elimina (400). Abre una **ventana
  `<dialog>`** (`confirmar-eliminar-lista-modal`) con el nombre y cuántos
  productos se borran; Cancelar/Eliminar. La lista vacía también se saca de
  `marketmax_listas_vacias`.
- Verificado: `tests/probar_eliminar_lista.py` (Playwright, `file://`):
  botones en la cabecera, sin icono por lista, renombrar, la ventana se abre
  y muestra el nombre, cancelar no borra, confirmar borra y vuelve a
  Favoritos, Favoritos no abre la ventana, sin errores. `probar_renombrar_lista`
  sigue verde. Paquete re-armado.

### Verificacion en vivo (16/12 22:27 UTC)
Se disparo a mano `atomo_cola.yml` con el tunel arriba: el log dice
`[>] PROXY: se usa el tunel de casa (ATOMO_PROXY_URL)`, las 13 categorias
recorridas, **3460 productos** en 120 s, sin bloqueo, y commiteo
`456d523 Atomo: catalogo 2026-12-16`. O sea: **Atomo en Actions anda con la
PC prendida**. Con la PC apagada el tunel no existe y sigue fallando
(restriccion del sitio, no bug).


---
