## 64. Panel del carrito rediseñado, bolsas, bandeja en inventario, Telegram (14/12)

### Bug arreglado
Al abrir el carrito se mostraba la **bandeja** aunque el botón dijera Carrito:
`cartTab` quedaba en 'bandeja' tras "Guardar compra". Ahora `abrirCarrito()`
vuelve siempre a **Carrito** (`setCartTab('carrito')`). Además la bandeja y el
historial **ya no están** en el panel del carrito.

### Renombres y reubicación
- La pestaña principal **"Comparar" → "Comparador"**.
- **Bandeja** = una lista más del **Inventario** (`__bandeja__`, con su botón
  "📥 Bandeja"). Se asigna súper y lista por producto.
- **Historial** = ventana (`#historial-modal`) accesible desde Inventario
  (botón 🧾 Historial) y desde la barra del Comparador (botón 🧾 Historial).

### Panel del carrito
- **Pestañas verticales** a la izquierda: **Carrito** y **Detalle**.
- **Carrito**: los productos, total del carrito, AHORRÁS, EQUIVALE A y Guardar
  compra (lo justo).
- **Detalle**: tabla PRODUCTO / LO PAGÁS / MÁS CARO / AHORRO, "¿En qué súper me
  conviene comprar?" (SIN filas de supers que no convienen: solo los del
  reparto) y la sección **ENVÍO** con **barra de progreso** hasta el umbral
  (Átomo: gratis desde $79.000) y el costo de retiro al lado.

### Bolsas (bags)
Los productos del carrito se agrupan por **bolsa = super**, con su color. El
producto se compra en el super de la bolsa: se guarda `carrito[i].super` y
`precios` (precio por super), y `calcularAhorro` manda `super` por item. El
servidor (`detalleProducto`/`calcularAhorro`) y `modo-local.js`
(`calcularCarrito`) usan ESE super como "LO PAGÁS" (si lo tiene), y si hay otro
más barato se avisa: **"mejor en X: $Y"**. Se puede **arrastrar** un producto a
otra bolsa o usar el selector **"Transferir a…"** (cada producto mostraba los
supers donde tiene precio). Si la bolsa destino no existía, se crea sola al
mover el primer producto.

### Alerta → Telegram (ver qué mandó mamá)
En el paquete las alertas viven en localStorage (`mm_local_alertas`) y no
llegaban a la base, así que la corrida diaria (`avisos_diarios.py` →
`enviar_telegram.py`) no las veía. Se agregó en 🔔 Alertas el aviso con el
botón **"📤 Exportar alertas para Telegram"** (baja `marketmax-alertas-*.json`)
y `utils/importar_alertas_pc.py` que las carga en `notificaciones` para el
usuario del archivo (`--reemplazar` deja exactamente las del archivo,
`--simular` no escribe).

### Verificado
`probar_local_64.py` (nuevo): pestaña Carrito al abrir, bolsas, transferir
toma el precio de la otra bolsa, Detalle con tabla y "mejor en X", bandeja en
inventario, historial en ventana, exportar alertas. `probar_local_63.py`,
`probar_carrito_local.py`, `probar_html_sin_puerto.py`: verde.

### Pendiente
- "Agregar varios en serie" en Gestionar (conceptual).
- Verificar en la PC de mamá que "telegram" reciba lo importado con el script.

---
