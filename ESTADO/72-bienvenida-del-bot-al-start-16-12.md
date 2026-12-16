## 72. Bienvenida del bot al /start (16/12)

**Pedido**: alguien que recién le da `/start` al bot recibe un mensaje de
bienvenida con **los 5 productos de mayor diferencia** (diferencia de mayor a
menor, igual que la pestaña "Diferencias").

**Cómo está hecho** — `utils/bot_bienvenida.py`:
1. Lee los mensajes pendientes con `getUpdates` (el bot NO tiene webhook).
2. Si el texto empieza con `/start`, responde con el texto de bienvenida +
   top 5 diferencias (regla del servidor: `quarantine=0`, `name != 'Sin
   nombre'`, 2+ supers con stock, orden `1 - barato/caro` DESC).
3. Anota el chat en `telegram_chats.json` (sin dueño) para asignarlo después
   con `bot_chat_id.py --asignar`.
4. Avanza el `offset` (`ultimo_update_id + 1`) y lo guarda en
   `logs/bot_ultimo_update.json` (gitignored). **Sin offset, `getUpdates`
   devuelve siempre los mismos mensajes y la bienvenida se repetiría en cada
   corrida.**

**En el workflow**: paso `5.5. Bienvenida del bot` antes del 6 (así el chat
nuevo ya queda en `telegram_chats.json` y recibe el aviso de hoy). Corre una
vez por día; para responder a mano: `python utils\bot_bienvenida.py`.

**Efecto colateral arreglado**: al consumir los updates con offset,
`bot_chat_id.py` ya no los veía (`getUpdates` vacío) y decía "no hay ninguna
conversación". Ahora suma los chats ya registrados desde
`telegram_chats.json` y la tabla `telegram_chats`.

**Verificado**:
- `tests/probar_bienvenida.py`: ordena por diferencia, saca cuarentena, solo
  2+ supers, texto con nombre y %, offset se guarda y se lee.
- Enviado de verdad: bienvenida a Juan (`1448333475`) y a mamá
  (`1552824062`, "Sunev69"). Segunda corrida: "sin mensajes nuevos" (no
  duplicó).
- **Chat de mamá asignado a `raderlycampos`** (`bot_chat_id.py --asignar 2
  raderlycampos`), `telegram_chats.json` actualizado.

**Corrida del 16/12 20:17**: `Actualizar precios` **SUCCESS** (head `3b6e7fb`).
El arreglo del esquema (sección 71-bis) funcionó.

---
