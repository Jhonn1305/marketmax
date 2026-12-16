## 73. Datos frescos automáticos y "Probar Telegram" por el Worker (16/12)

### a) Los datos del paquete se actualizan solos

**El problema**: el `.exe` solo bajaba el paquete si NO había `MarketMax.html`
(sección 53); si ya había, abría la foto vieja para siempre (el 16/12 la PC
tenía datos del 14). Y re-armar a mano en la PC salía con la base local, que
también podía estar días atrás.

**Cómo quedó** (dos piezas):
1. **`cliente/marketmax.py`** (`actualizar_si_hay_nueva`): al abrir, el `.exe`
   mira el último Release. Si el tag `datos-YYYY-MM-DD` es más nuevo que la
   `fecha_datos` de su `version.json`, baja el zip y rearma el `.html`. Sin
   internet, sin Release o si falla, **abre el que ya tiene** (no rompe).
2. **`armar_paquete.py`** (`datos_del_release`): si el Release es más nuevo que
   la base local, el HTML se arma con `datos.json` del Release y conserva
   `accesos` / `alertas_worker_url` / `telegram_ping_url` del HTML anterior
   (el Release no los trae). Así re-armar en la PC también da datos frescos.

**Bug de en el medio**: el `.exe` al rearmar perdía `accesos` y la URL del
Worker (el `datos.json` del Release sale con `accesos: {}` y
`alertas_worker_url: null`, porque Actions no tiene `acceso.txt` ni
`worker_url.txt`). **Arreglado en las dos**: el `.exe` copia esos tres campos
del HTML que había (`bajar_y_armar`) y `armar_paquete` idem.

**Para que el Release también los traiga** (así cualquier PC que baja el
paquete los tiene): en Actions ahora **`ACCESOS_JSON`** (secreto, líneas
`usuario-código`) y **`WORKER_URL`** (variable) y `utils/preparar_entorno.py`
escribe `acceso.txt` / `worker_url.txt` en el runner. Falta cargarlos en
GitHub (Settings → Secrets and variables → Actions).

### b) "Probar Telegram" ahora lo manda el Worker (no el túnel de la PC)

Antes el botón del paquete le pedía el pong al servidor de Juan por la URL del
túnel (`telegram_ping_url`): con la PC apagada decía "no llegó" siempre.

**Ahora**: `modo-local.js` llama a `POST /probar` del Worker con el código del
perfil. El Worker (`worker/alertas/worker.js`, `probarTelegram`) valida el
código, busca el chat del usuario en `telegram_chats.json` y manda el mensaje
al chat privado por Telegram. Devuelve `{ok:true,pong:true,chat}`.
**Requiere `TELEGRAM_TOKEN` como secreto del Worker**. Si falta → 500 "Falta
configurar TELEGRAM_TOKEN en el Worker". Si el usuario no tiene chat → 404
"Todavía no tiene chat asignado…".

El texto del botón y del resultado cambiaron ("Manda un mensaje a tu chat
privado…").

**Verificado**:
- `tests/probar_worker.mjs` (Node, falsifica GitHub y Telegram): `/probar`
  manda al chat del usuario, 500 sin TELEGRAM_TOKEN, 401 con código malo,
  404 sin chat asignado.
- `tests/probar_actualizar_exe.py`: Release más nuevo baja, misma fecha no,
  sin Release abre el actual, si bajar falla abre el actual.
- `tests/probar_ping_worker_73.py` (Playwright): el ping del paquete va al
  Worker `/probar` con el código del perfil, no al túnel.
- **`.exe` recompilado** y probado de verdad (`--no-abrir`): detectó el
  Release del 16/12, bajó, rearmó el HTML (48.7 MB) y **conservó** accesos y
  URL del Worker.
- Paquete final re-armado **con datos del 16/12** (51.947 productos), accesos
  de los dos y URL del Worker.

**Pendiente (vos, 2 minutos)**:
1. En Cloudflare: re-pegar `worker/alertas/worker.js` y agregar el secreto
   **`TELEGRAM_TOKEN`** (el mismo del bot). Deploy.
2. En GitHub: Settings → Secrets and variables → Actions:
   - Secreto **`ACCESOS_JSON`** con el contenido de `acceso.txt` (2 líneas:
     `raderlycampos-…` y `juanserra-…`).
   - Variable **`WORKER_URL`** = `https://marketmax-alertas.juanserracam1305.workers.dev`.

---
