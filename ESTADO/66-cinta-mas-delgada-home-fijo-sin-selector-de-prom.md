## 66. Cinta más delgada, Home fijo, sin selector de promos, historial editable (14/12)

- **Cinta de semáforos más delgada**: alto fijo 28px, padding 0 18px, fuentes
  11px, puntos 8px y los botones de la cinta (Región y sesión) con padding
  2px 8px. `body` padding-top 52px (antes 42): la distancia entre la cinta y el
  título MarketMax queda fija y un poco mayor.
- **Home siempre habilitado**: `actualizarBotonHome()` ya no apaga el botón
  (se quitó el `disabled` del HTML).
- **Selector promo/sin promo/off eliminado**: `modoPromos` queda siempre en
  `'off'` (comportamiento de siempre: precio con la promo aplicada).
  `setModoPromos()`/`pintarModoPromos()` quedaron como no-ops.
- **Historial editable**: botón **✏️ Editar** al lado de Borrar. Abre un
  formulario con fecha, súper y los productos (nombre, cantidad, precio). Al
  guardar manda `PUT /api/cart/:id`; en el servidor recalcula el total y en modo
  local `editarCompraLocal()` (localStorage). `PUT /api/cart/:id` es nuevo en
  `server.js`.

### Verificado
Prueba manual (cinta 28px, home habilitado, sin `.modo-promos`, editar fecha del
historial en modo local -> `2026-12-01`). Regresión `probar_local_63/64/65.py`:
verde.

---
