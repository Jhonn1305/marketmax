## 15. Cosas medidas que no hay que volver a investigar

- **VEA y Jumbo `ListPrice`** = `price × 82,6446` (= 100/1,21). Es el mismo
  precio sin IVA × 100, no un "antes". Usarlo causó 60 cambios falsos.
- **COTO** guarda `price` con el descuento ya aplicado; el monitor tiene que
  leer `precioDescuento`, no `sku.activePrice`.
- **Jumbo necesita `sc=32`**, no `sc=1`.
- **Carrefour** pagina máximo 2.550 productos por consulta y 50 por página.
- **Átomo** bloquea la IP con más de 2 hilos; usa `PAUSA = 1.20`.
- **La simulación de carrito de Carrefour da precios mal** (4.194 en vez de
  3.465). Solo sirve el carrito real.

---
