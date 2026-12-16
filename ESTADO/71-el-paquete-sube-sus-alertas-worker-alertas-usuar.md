## 71. El paquete sube sus alertas: Worker + alertas_usuarios.json (15/12)

**DECISIÓN DE DISEÑO (cerrada el 15/12)**: **solo chats privados, sin grupo**.
Un grupo de Telegram es UN chat: no se puede separar "lo de mama" de "lo de
Juan" dentro del mismo. La única forma de que cada uno reciba solo lo suyo es
un privado por persona (el mismo `telegram_chats` de la sección 70: un
`chat_id` por usuario). Cada persona le escribe `/start` al bot una vez y se le
asigna su usuario con `bot_chat_id.py --asignar`.

**EL CIRCUITO QUE FALTABA** (paquete → GitHub → Telegram):

    paquete (Mis alertas → "Subir mis alertas")
      → Worker de Cloudflare  POST /alertas  {codigo, alertas[]}
      → valida sha256 contra usuarios_alertas.json
      → commitea alertas_usuarios.json en el repo
      → Actions (base de cero): load.py → importar_alertas → users + notificaciones
      → avisos_diarios.py (registra) → enviar_telegram.py → privado de cada uno

**Qué se hizo**:

1. **`worker/alertas/worker.js`** (Cloudflare Worker, plan gratis). Recibe
   `POST /alertas` con `{codigo, alertas[]}`, valida `sha256(secreto)` contra
   el hash del usuario leído del repo, y reemplaza SOLO las alertas de ese
   usuario en `alertas_usuarios.json` (commit por la API de GitHub). El token
   de GitHub va como **secreto del Worker** (no en el código). CORS `*` para
   que funcione desde `file://` (el paquete). `GET /salud`, `GET /alertas`.
   No tiene base de datos: su "base" es el archivo del repo.
   Límites gratis verificados en los docs de Cloudflare (15/12): 100.000
   peticiones/día, 10 ms CPU, 50 subrequests, 64 MiB de código, body hasta
   100 MB.
2. **`utils/exportar_usuarios_alertas.py`**: arma `usuarios_alertas.json`
   (solo hashes sha256, sin los códigos) desde `users.access_hash`. Se corre
   cuando cambia un código; **se commitea** para que el Worker lo lea.
3. **`db/generar_acceso.py`**: ahora además anota el código en claro en
   `acceso.txt` (gitignoreado, `usuario-secreto` pelado), porque de la base
   solo se puede sacar el hash y `build_paquete.py` necesita el código para
   el Worker. `build_paquete.py` lo mete en `datos.json` → `accesos` por
   perfil (y `alertas_worker_url` desde `worker_url.txt`, si existe).
4. **`app/public/modo-local.js`**: nueva ruta local `POST
   /api/alertas/publicar` → manda `{codigo, alertas}` al Worker con
   `fetchOriginal`. **`index.html`**: en "Mis alertas" del paquete, botón
   **"⬆️ Subir mis alertas"** y su resultado (además del exportar que ya
   existía).
5. **`utils/importar_alertas.py`**: `alertas_usuarios.json` → crea el usuario
   si no existe (con hash aleatorio inutilizable: no sirve para entrar a la
   web) y **reemplaza** sus `notificaciones`. No toca la clave de un usuario
   que ya existe. Lo llama `db/load.py` al final de la carga (Actions) y
   `utils/preparar_entorno.py` si ya hay `users`.
6. **`utils/preparar_entorno.py`**: además ahora carga `telegram_chats.json`
   → tabla `telegram_chats` en Actions (antes quedaba vacía y `enviar_telegram`
   caía al chat único de `config.txt`). El `user_id` del JSON es el de la base
   de la PC y en el runner los ids son otros: se resuelve por `usuario`
   (nombre). Si el usuario no existe en la base, el chat queda general (NULL).
7. **`utils/avisos_diarios.py`**: al registrar cada aviso también llena
   `alertas_pendientes` (motivo, %, precio anterior, etiqueta). En la PC la
   llenaba el servidor al consultar `/api/alertas/pendientes`; en Actions ese
   servidor no existe y la tabla quedaba vacía: el mensaje salía sin nombre ni
   motivo (solo el EAN y el precio). **Otro agujero del mismo tipo que el de
   la sección 70.**
8. **`utils/enviar_telegram.py`**: `DB` ahora respeta `MARKETMAX_DB` (como
   `avisos_diarios.py`); antes leía siempre la base real aunque la prueba
   apuntara a otra.

**Estado local al 15/12**:
- `raderlycampos` tiene código de acceso (`acceso.txt` + `access_hash`),
  verificado que el código del paquete coincide con el hash de la base.
- `juanserra` **no** tiene código (puede usar la web con clave; para subir
  alertas hace falta `db/generar_acceso.py juanserra`).
- `usuarios_alertas.json` tiene solo `raderlycampos`.
- `worker_url.txt` **todavía no existe**: falta crear el Worker y pegar su
  URL. Sin eso el botón dice "no trae la URL" y no rompe nada.

**Verificado** (todo en verde):
- `tests/probar_worker.mjs` (Node, API de GitHub falsa): valida código, 401
  con código malo, reemplaza la lista, CORS, `/salud`.
- `tests/probar_importar_alertas.py`: crea usuario, importa y reemplaza,
  no pisa la clave de uno existente, `--ver` no escribe.
- `tests/probar_preparar_entorno_chats.py`: `telegram_chats.json` se carga
  resolviendo el id por NOMBRE (en Actions los ids son otros).
- `tests/probar_circuito_alertas.py`: **base limpia como en Actions**: importa
  → `avisos_diarios` registra → `enviar_telegram` arma el mensaje; el chat de
  mama lleva SOLO lo suyo y el general lleva todos.
- `tests/probar_local_71.py` (Playwright, `file://`): el paquete trae el
  acceso, sin URL avisa, con URL manda el código del perfil y las 2 alertas.
- Regresiones: `probar_local_63/64/65/68`, `probar_envio_por_chat`,
  `probar_telegram_actions`, `probar_avisos` → TODO BIEN.

**PENDIENTE para que ande de punta a punta**:
1. Crear el Worker en Cloudflare (dash o `wrangler deploy`), cargar el
   secreto `GITHUB_TOKEN` (fine-grained, Contents read/write del repo) y
   pegar la URL en `worker_url.txt` (`https://<nombre>.workers.dev`).
2. Que mama le escriba `/start` al bot en **privado**; correr
   `bot_chat_id.py`, `--asignar <n> raderlycampos`; commiteat
   `telegram_chats.json`.
3. Re-armar el paquete (ya rehecho hoy: `dist/Carpeta-MarketMax-2026-12-15.zip`)
   y pasarle el nuevo a mama.
4. Probar una vuelta completa con el Worker real.

---

## 71-bis. 16/12: por qué la corrida diaria salía en ROJO (y 3 bugs más)

### El "Resumen final" en rojo (15 y 16/12)

La anotación del job lo dijo textual: **`falta paquete de datos`**
(`::error::` de `utils/resumen_final.py`). El paquete no se había creado.
La cadena de causas:

1. `build_paquete.py` hace `SELECT id, username, access_hash FROM users`.
2. En **Actions la base la crea `db/esquema.py`**, y ese esquema **no tenía
   `access_hash`** (la crea `app/server.js` en la PC). Tampoco `grupo_id`.
3. El paso 4 moría con `no such column: access_hash`. Como lleva
   `continue-on-error: true`, el paso quedaba **VERDE igual**.
4. No se escribía el zip ni la marca → `resumen_final.py` decía
   `falta paquete de datos` y la corrida salía ROJA.

**Arreglado**: `COLUMNAS_NUEVAS` de `db/esquema.py` agrega `access_hash` y
`grupo_id` a `users` (con `ALTER TABLE` si la tabla ya existe; en la PC no
toca nada). Prueba nueva: `tests/probar_esquema_actions.py`.

> Mismo patrón que la sección 70: **"verde con 0 filas"**. Un paso con
> `continue-on-error` que muere temprano se ve verde; lo que lo delató fue el
> resumen final.

### El path inválido en el repo (visor en Actions)

`utils/generar_invalidos.py` tenía `SALIDA = Path(r"D:\Escritorio\Herramientas
Marketmax") / "Revisar productos invalidos MarketMax.html"`. En Windows es un
path absoluto; en **Linux ese string es un NOMBRE RELATIVO válido** (con `\` y
`:` adentro). El visor lo creaba en la raíz del repo, `git add -A` lo
commiteaba, y en Windows ningún git podía escribir ese archivo → el `git pull`
de la PC se caía (`invalid path`). Pasó el 15 y el 16/12 y se limpió a mano
(commit `5e47741`).

**Arreglado**: en Linux (Actions) escribe en `dist/revisar/` (gitignored); en
Windows sigue en la misma carpeta de siempre.

### El código de acceso partido mal (bug de verdad, 16/12)

El código es `<usuario>-<secreto>` y el secreto es `secrets.token_urlsafe(24)`,
que **puede tener `-`**. El código de `raderlycampos` lo tiene
(`MWgV1iI5P5-p5l...`). `codigoValido` (server.js) y `partirCodigo` (worker.js)
partían por el **último** `-` → usuario `"raderlycampos-MWgV1iI5P5"` → no
existía → **"Usuario desconocido"** en el Worker y auto-login roto.

**Arreglado**: partir por el **primer** `-` en los dos (server.js:516,
worker.js:100). Prueba en `probar_worker.mjs` ("secreto con guion").
**Hay que re-pegar `worker.js` en Cloudflare y Deploy** (el desplegado tiene
el bug).

### Átomo: ¿por qué falla si está el túnel?

El túnel de casa (`trycloudflare.com`) lo levanta `tunel_atomo.py` **cuando la
PC se prende** y sube la URL nueva a los secretos. Si la PC está **apagada**,
el secreto apunta a una URL muerta, `SesionTunel` intenta igual y Átomo ve
bloqueo → falla. Medido el 16/12: la URL del secreto
(`electro-evident-uni-teaching...`) **no resuelve** y no hay `python` ni
`cloudflared` corriendo. El 15/12 03:22 y el 16/12 00:07 anduvieron los
reintentos (la PC estaba prendida); el de las 12:09 falló.
**No es un bug: es "la PC apagada".** Con la PC prendida el reintento horario
usa el proxy y trae a Átomo.

### Paquete rehecho (16/12)

`dist/Carpeta-MarketMax-2026-12-16.zip` — ahora con `alertas_worker_url`
(`https://marketmax-alertas.juanserracam1305.workers.dev/alertas`) y los
códigos de los dos (`juanserra` y `raderlycampos`).

### Otras cosas ya verificadas el 16/12

- Chat privado de `juanserra` (`1448333475`, "J") asignado y commiteado
  (`telegram_chats.json`, commit `123acc1`).
- Envío real de prueba al privado: anduvo (`enviar_telegram.py`).
- Worker real: `POST /alertas` con el código de `juanserra` →
  `{"ok":true,"usuario":"juanserra","alertas":1}` (commits en el repo).
- El repo quedó sano (path inválido fuera, `5e47741`).
- El servidor y el túnel de la PC no se usan para nada de esto (árbitro: son
  del paquete/Probar Telegram, que llama al servidor). Apagados está bien.

---
