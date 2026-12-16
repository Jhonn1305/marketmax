# Worker de alertas (Cloudflare) — cómo se crea, una vez

No hace falta instalar nada: se puede hacer todo desde la web de Cloudflare.

## 1. Crear la cuenta y el Worker
1. Entrar a https://dash.cloudflare.com con una cuenta gratis (no pide tarjeta).
2. **Workers & Pages → Create → Create Worker**.
3. Nombre: `marketmax-alertas` (o el que quieras). Deploy.
4. Editar el código: **Edit code**, borrar lo que venga y pegar TODO
   `worker/alertas/worker.js`. Deploy.

## 2. Secretos y variables (Settings → Variables and Secrets)
- `GITHUB_TOKEN` — **secreto**. Hay que crearlo en GitHub:
  Settings del repo → Developer settings → Fine-grained tokens →
  **Contents: Read and write** SOLO para `Jhonn1305/marketmax`.
  (Si se usa un token clásico, permiso `repo`.)
- `REPO` — variable de texto: `Jhonn1305/marketmax` (si falta, ese es el
  default).
- `ARCHIVO` — variable de texto: `alertas_usuarios.json` (default).
- `TELEGRAM_TOKEN` — **secreto**, el mismo token del bot `@Marketmax2_bot`.
  Lo usa el botón **"Probar Telegram"** del paquete para mandar el mensaje al
  chat privado del usuario (endpoint `/probar`). Si falta, el botón dice
  "Falta configurar TELEGRAM_TOKEN en el Worker".

## 2-bis. Frenar los clics (KV opcional, recomendado)
El botón del paquete ya tiene un **cooldown de 60 s** en la página (la ruedita
que se vacía). Para que nadie llame `/probar` en loop por fuera del paquete:
1. Cloudflare → **Storage & Databases → KV → Create a namespace** (nombre
   `marketmax-tasa`).
2. En el Worker → **Settings → Bindings → Add binding → KV namespace**:
   nombre de variable **`TASA`** → el namespace creado. Deploy.
3. Si `TASA` no está, el Worker **no frena** (no rompe nada). Con `TASA`,
   `/probar` devuelve **429** "Esperá N s" si el mismo usuario repite en menos
   de 60 s.

## 3. URL
La URL queda como `https://marketmax-alertas.<tu-subdominio>.workers.dev`.
Se prueba abriendo `.../salud` → `{"ok":true,...}`.

Pegar en `worker_url.txt` (raíz del proyecto) solo la base:
```
https://marketmax-alertas.<tu-subdominio>.workers.dev
```
(`build_paquete.py` le agrega `/alertas`.)

## 4. Antes del primer uso
- En la PC: `python db\\generar_acceso.py <usuario>` si esa persona no tiene
  código, y `python utils\\exportar_usuarios_alertas.py --escribir` para
  actualizar `usuarios_alertas.json`. **Commitear** los dos JSON.
- Re-armar el paquete para que traiga la URL y el código del perfil.

## Probarlo a mano
```
curl -X POST https://...workers.dev/alertas ^
  -H "Content-Type: application/json" ^
  -d "{\"codigo\":\"<usuario>-<secreto>\",\"alertas\":[\"7790001\"]}"
```
Debe responder `{"ok":true,"usuario":"...","alertas":1}` y aparecer un commit
```
curl -X POST https://...workers.dev/probar ^
  -H "Content-Type: application/json" ^
  -d "{\"codigo\":\"<usuario>-<secreto>\"}"
```
Debe responder `{"ok":true,"pong":true,"chat":"..."}` y llegar el mensaje al
chat privado de ese usuario (necesita su chat asignado en
`telegram_chats.json` y `TELEGRAM_TOKEN`).
en el repo tocando `alertas_usuarios.json`.

## Límites del plan gratis (docs de Cloudflare, 15/12/2026)
100.000 peticiones/día · 10 ms de CPU por petición · 50 subrequests por
petición · 64 MiB de código · cuerpo de pedido hasta 100 MB · sin tarjeta.
Alcanza de sobra: son unas pocas peticiones por día.
