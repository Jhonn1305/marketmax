## 67. Bandeja = una lista más, drag handle ⠿, "+$X", hover legible y prueba de Telegram (14/12)

- **Bandeja como una lista más**: tiene la misma barra de selección (checkbox,
  Todos, Mover/Clonar a lista, Avisar, Quitar), y los items se pueden arrastrar
  a otra lista (se mueven) o arrastrar desde una lista a la bandeja (se pasan a
  la bandeja). Los items de la bandeja son de UNA línea (ya no hay salto) y
  tienen selector de súper.
- **Selector de súper en la bandeja**: las opciones muestran
  "SÚPER $precio (+$X)" si es más caro que el mejor. Al elegir otro súper el
  precio del item pasa a ser el de ese súper y aparece una etiqueta **+$X**
  (borde y letra del color del súper sobre blanco, para que contraste en todos
  los casos — Átomo amarillo con letras blancas no se leería).
- **Drag handle**: la cinta vertical del costado de cada item del inventario se
  reemplazó por **⠿** del color del súper (`.drag-handle`, color
  `--fila-barra`). `draggable` está en el item.
- **Hover legible**: `.inv-item:hover` ponía blanco (`#fafcff`) y sobre
  Carrefour/VEA/Átomo las letras blancas desaparecían. Ahora
  `.inv-item.inv-item-super:hover` atenúa solo un poco el color del súper
  (`color-mix` 82% fondo + gris) y las letras conservan su color/delineado.
- **Probar Telegram**: botón en 📋 Gestionar → ⚙️ Configuración. Llama a
  `POST/GET /api/telegram/ping`; el servidor manda "pong 🏓 (MarketMax)" al chat
  con `TELEGRAM_TOKEN`/`TELEGRAM_CHAT_ID` y contesta ok. En el paquete, el ping
  va por la URL pública del túnel (`datos.json → telegram_ping_url`, que se
  arma desde `logs/url_publica.txt`); si el túnel no está arriba, dice "No se
  pudo llegar al servidor". Bug encontrado: el ping dentro de `modo-local.js`
  llamaba a `fetch` (el parcheado) y entraba en recursión; ahora usa
  `fetchOriginal` y tiene timeout de 6 s.

### Verificado
`probar_local_68.py` (nuevo): handle, una línea, selector de súper con
opciones, barra de selección en bandeja, "+$" al cambiar a un súper más caro,
hover no blanco (medido: `rgb(255,230,128)` → atenuado), botón y ping.
Regresión `probar_local_63/64/65.py`: verde.

---
