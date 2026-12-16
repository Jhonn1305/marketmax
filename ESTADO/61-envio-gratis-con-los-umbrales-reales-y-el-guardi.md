## 61. Envío gratis con los umbrales reales, y el guardián apagado (14/12)

### Los umbrales de envío ahora son los de Juan

Lo que había puesto antes (de la web) estaba mal: mezclaba **mínimo de compra**
con **costo de envío**. Los reales, cargados a mano:

| súper | a domicilio | retiro en tienda |
| --- | --- | --- |
| Átomo | **gratis desde $79.000** | — |
| Jumbo | $20.000 | $10.000 |
| VEA | $20.000 | $10.000 |
| COTO | $30.000 | — |
| Carrefour | $20.000 | — |

El panel muestra el costo de envío **y el total con envío**, que es el número
que importa: "VEA $116.037 +$20.000 → total $136.037". Átomo dice "envío
gratis" si la compra pasa de $79.000 y "gratis desde $79.000" si no.

Se pueden corregir sin tocar código: `localStorage` → `mm_envio`.

### El guardián también está apagado

Las **tres** tareas programadas quedaron deshabilitadas:

| tarea | estado |
| --- | --- |
| MarketMax - Actualizar | deshabilitada (ya lo estaba) |
| MarketMax - Guardian | **deshabilitada** (14/12) |
| MarketMax - Ventana Atomo | deshabilitada (14/12) |

El proceso `encender.py` que escuchaba en el 8765 se mató; el puerto ya no
responde. `MiMama.bat` (el que le pegaba) no existe más: quedó en la limpieza.

**Lo que SÍ sigue corriendo y hace falta:** `utils\proxy_atomo.py` (puerto 8099)
y el túnel de cloudflared. Son los que hacen que Actions llegue a Átomo. Si se
apagan, Átomo vuelve a fallar desde el runner.

### Lo que rompí y arreglé en el mismo turno

Al reemplazar el bloque de envío quedó el **cuerpo viejo duplicado** después del
nuevo: `Unexpected token '}'` en el navegador y `renderCarrito is not defined`.
La página quedaba a medias. La prueba del panel lo cazó al instante; se quitó el
bloque de 616 bytes.

---
