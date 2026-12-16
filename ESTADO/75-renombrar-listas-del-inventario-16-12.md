## 75. Renombrar listas del inventario (16/12)

**Pedido**: poder cambiarle el nombre a las listas del inventario.

**Que se hizo**:
- **`app/server.js`**: endpoint `POST /api/watchlist/renombrar` {viejo, nuevo}.
  Mueve todas las filas de `watchlist` de esa lista al nombre nuevo; si el
  nombre ya existe MERGEA (el EAN repetido queda una vez) y borra la vieja.
  `Favoritos` no se renombra (400). Muestra `movidos`. En una transaccion.
- **`app/public/modo-local.js`**: el mismo endpoint en modo local:
  reasigna `mm_local_favoritos` (`{ean: list_name}`) y tambien el nombre de las
  listas vacias en `marketmax_listas_vacias` (localStorage).
- **`app/public/index.html`**: cada lista (menos Favoritos) tiene un boton
  **✎** al costado (aparece al pasar el mouse; en tactil siempre tenue) y
  **doble clic** en el boton de la lista tambien renombra. `renombrarLista()`
  pide el nombre nuevo con `prompt`; si el nombre ya existe, pregunta si
  mueve los productos (confirm). Actualiza `listaActual` si se renombro la
  que se estaba viendo.

**Verificado**: `tests/probar_renombrar_lista.py` (Playwright, `file://`):
la lista aparece; al renombrar, los productos quedan en la nueva, el nombre
viejo desaparece de la barra, Favoritos no se renombra, sin errores de JS.
Sintaxis server/modo-local/inline OK.

**Tambien en este turno**: se cargo **`TELEGRAM_TOKEN` en el Worker** por la
API de Cloudflare (token en `cloudflare_token.txt`, gitignored). `/probar`
ahora da `200 {"ok":true,"pong":true,"chat":"1448333475"}` para Juan y
`chat":"1552824062"` para mama (mensajes reales mandados).


---
