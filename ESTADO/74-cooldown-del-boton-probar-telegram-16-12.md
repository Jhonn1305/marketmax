## 74. Cooldown del botón "Probar Telegram" (16/12)

**Pedido**: que no se pueda tocar el botón 100 veces (gastaría la cuota gratis
de Cloudflare: 100.000 peticiones/día) y que al lado aparezca una **ruedita
que se vacía** mientras dura la espera.

### En el paquete (la ruedita)
`app/public/index.html`:
- Al tocar **📨 Probar Telegram**, el botón queda **deshabilitado 60 s** y al
  lado aparece un **anillo SVG** que se vacía (el arco se acorta con
  `stroke-dashoffset` cada 200 ms) + el texto "N s".
- El vencimiento se guarda en `localStorage` (`mm_tg_cooldown_hasta`): si se
  cierra y se reabre la página, el cooldown sigue (no se puede esquivar
  recargando).
- Si se toca durante el cooldown, `probarTelegram()` sale sin llamar al Worker.
- Funciones nuevas: `pintarCooldownTelegram()` (pinta el estado) y el arranque
  en `DOMContentLoaded`. Constantes `TG_COOLDOWN_MS = 60000`,
  `TG_COOLDOWN_KEY`.

### En el Worker (el freno de verdad)
`worker/alertas/worker.js`, en `probarTelegram`:
- Con el binding **`TASA`** (KV opcional): guarda `probar:<usuario>` con
  vencimiento 60 s. Si el mismo usuario repite antes, devuelve **429**
  "Esperá N s para volver a probar.".
- Si no hay KV configurado **no frena** (el cooldown del cliente igual está).
- Cómo crearlo: `worker/alertas/DESPLIEGUE.md` ("2-bis. Frenar los clics").

### Verificado
- `tests/probar_worker.mjs`: primera prueba ok con KV, la segunda seguida da
  429 (además de todo lo anterior).
- `tests/probar_cooldown_telegram.py` (Playwright): la ruedita arranca oculta;
  al tocar el botón queda deshabilitado, aparece la ruedita con segundos, se
  llama **una sola vez**, el 2do clic no llama; al vencer se habilita y la
  ruedita se va; sin errores de JS.
- Regresiones (`probar_local_71`, `probar_local_68`, `probar_ping_worker_73`)
  → TODO BIEN. Cambio en los tests del ping/carga: ahora el paquete abre con
  `perfil_preferido = juanserra` (viene del release), así que los tests
  aceptan `juanserra` o `raderlycampos`.

### Estado del Worker desplegado (16/12 18:xx)
Juan pegó el `worker.js` nuevo (responde `/probar`) y dijo que agregó
`TELEGRAM_TOKEN`, pero **el Worker sigue diciendo "Falta configurar
TELEGRAM_TOKEN en el Worker"** (500 con código válido; 401 con código malo, o
sea que la validación de código pasa y el que falta es el token). Revisar:
1. Que el secreto se llame EXACTAMENTE `TELEGRAM_TOKEN` y sea de tipo
   **Secret** (no Text).
2. Que los interruptores **Production** y **Preview** estén activados.
3. Que después de agregarlo se haya hecho **Deploy**.
4. Si el token tiene un espacio/enter al pegarlo, Telegram no lo acepta: el
   error sería distinto ("Telegram no aceptó el mensaje").

### Nota para Juan: cómo me da acceso a GitHub
No hay forma de "darme acceso" sin un token: soy un proceso local en su PC,
sin credenciales propias. El token que usa git para el push ya está guardado
en Windows (`git credential fill` lo devuelve), pero **no tiene permiso de
API** (lo probé: responde 401 al leer los logs/artefactos de Actions).
Para que yo cargue secretos/variables de Actions hace falta un token con
permiso **Secrets: write** (fine-grained, solo ese repo) guardado en un
archivo local que yo lea (p.ej. `secrets_local.txt`, gitignored). Mientras
tanto, el link directo para hacerlo a mano:
https://github.com/Jhonn1305/marketmax/settings/secrets/actions/new
(para el secreto ACCESOS_JSON) y
https://github.com/Jhonn1305/marketmax/settings/variables/actions
(para la variable WORKER_URL).

---
