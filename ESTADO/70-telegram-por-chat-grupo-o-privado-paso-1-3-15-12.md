## 70. Telegram por chat (grupo o privado) — paso 1-3 (15/12)

**Qué se hizo** (de los 4 puntos acordados; el 4 queda para después):

1. **Tabla `telegram_chats`** (`chat_id` PK, `user_id` NULL = chat general,
   `tipo` group/supergroup/private, `titulo`, `creado_en`). Está en
   `app/server.js` y en `db/esquema.py` (Actions crea las tablas con ese).
2. **`utils/bot_chat_id.py`**: lista los chats numerados y
   `--asignar <n> <usuario>` guarda la relación usuario↔chat en la base **y en
   `telegram_chats.json`** (para que sobreviva en Actions, donde la base se
   arma de cero). `--asignar <n> general` = chat de todos. `--guardar` sigue
   igual (chat general en config.txt).
3. **`utils/enviar_telegram.py`**: si hay chats, manda **un mensaje por chat**:
   el chat de un usuario recibe SOLO sus avisos; el general recibe todos. Si no
   hay chats registrados, sigue como siempre (un chat de config.txt).
   `chats_registrados()` lee la tabla y, si está vacía (Actions), el JSON.

**Verificado**: `probar_envio_por_chat.py` (reparto de avisos por usuario y
`chats_registrados`); JSON de chats → lista; `enviar_telegram.py --simular` sin
chats sigue dando "Nada nuevo hoy". Syntax server/Python OK.

**Hallazgo importante para el paso 4**: en **GitHub Actions la base nace de
cero** y nadie crea `users` ni `notificaciones`. O sea que hoy la corrida diaria
NO conoce las campanitas de nadie: el "avisar por Telegram" de Actions solo
puede mandar el "Nada nuevo hoy" (con `cantidad_en_campanita() = 0`). Falta
llevar al repo (o a la base de Actions) los usuarios y sus alertas. Es el
puente paquete→GitHub que sigue pendiente:
- el paquete exporta `marketmax-alertas-*.json` (ya existe);
- hace falta un servidor 24/7 (gratis) que lo reciba y lo deje en el repo/DB,
  y `avisos_diarios.py` debe leer las alertas de ahí.

**Bot**: `getUpdates` hoy viene vacío (no es error: los updates se consumen en
cada consulta y/o nadie ha escrito desde la última). Para que aparezca un chat:
agregar el bot al grupo / escribirle en privado y correr `bot_chat_id.py`.

---
