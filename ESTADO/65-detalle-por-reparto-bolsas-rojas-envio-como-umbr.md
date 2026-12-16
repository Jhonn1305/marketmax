## 65. Detalle por reparto, bolsas rojas, envío como umbral, cinta y listas (14/12)

### Detalle
- Primero **SI REPARTÍS LA COMPRA**, después la tabla **SÚPER / PRODUCTO/S /
  TE SALDRÍA**. Se sacaron la columna TIENE y el aviso de "ningún súper tiene la
  lista completa": lo que interesa es cómo distribuir la lista actual.
- Cada fila de la tabla lista los productos que le tocan a ese súper.

### Bolsas
- Al arrastrar un producto sobre una bolsa cuyo súper NO tiene ese producto, el
  resaltado queda **rojo** (`.arrastrando-malo`), y soltar avisa.
- **COTO** (y Jumbo) tienen letras blancas sobre blanco: en la cabecera de la
  bolsa ahora llevan el delineado rojo/verde de la marca (no se veían).

### Envío
- Los montos ($20.000, $30.000, $10.000, $79.000) son el **mínimo para que hagan
  envío/retiro**, no lo que se cobra. Ahora se muestran como **umbral con barra
  de progreso** ("envío a domicilio disponible" / "retiro en local disponible")
  y NO se suma ningún monto al total. Lo que se cobra por el envío no está
  cargado (no se inventa).

### Bandeja
- Ya NO pregunta "¿en qué supermercado lo compraste?" ni tiene "Lista
  (opcional)" (sirve para nada: el súper ya viene de la bolsa del carrito; se
  guarda `bandeja[i].super`). Se muestra el súper con su color, la cantidad y
  el precio, y un botón de favorito.

### Inventario
- Cada item lleva la **paleta del súper** (se generalizaron las clases
  `.fila-<sid>` para divs), botón **⭐ favorito**, campanita y un **selector de
  super**: por defecto el precio es del **mejor** súper; si se cambia, se guarda
  en `mm_inv_super` (localStorage).
- **Favoritos siempre amarillo** (aunque no esté seleccionado) y orden:
  **Favoritos, Bandeja**, después las demás.
- Al arrastrar un producto (o los seleccionados) sobre otra lista se **mueve**;
  con **Ctrl** se **clona**. También hay botones **➜ Mover a lista** y
  **⧉ Clonar a lista** en la barra de selección.
- Bug corregido: `modo-local.js` borraba el producto de TODAS las listas al
  hacer DELETE, ignorando `list_name` (mover a otra lista lo hacía desaparecer).
  Ahora respeta `list_name`, igual que el servidor.
- El inventario sirve como **herramienta de planeación** (listas futuras).

### Cinta de arriba y pestañas
- La **cinta de semáforos** (Estado) ahora tiene a la derecha **📍 Región**
  (localidad) y **👤 usuario · Salir**; los semáforos van en un contenedor
  (`#health-semaforos`) para que los nuevos no queden detrás de los botones.
- **Favoritos** y **Alertas** pasaron a la barra de arriba de la tabla (a la
  izquierda de promo/sin promo/off), así la barra de búsqueda queda más ancha.
- Se borró "El ! marca precios que no coinciden con Precios Claros".
- **Historial** es ahora una **pestaña principal** al lado de Inventario
  (dejó de ser ventana).

### Verificado
`probar_local_65.py` (nuevo): pestañas, cinta, Detalle (reparto primero, tabla
por producto, sin TIENE), umbral de envío, bolsa roja, bandeja con el súper,
item con paleta/favorito/selector, orden de listas, historial como pestaña,
mover entre listas. `probar_local_63.py`, `probar_local_64.py`: verde.

---
