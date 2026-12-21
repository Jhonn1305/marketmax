# 06 — Telegram: bot de ida y vuelta

## ¿Se puede?

**Sí.** Ya existe un Worker en Cloudflare y el EXE sabe hablar con él. Falta agregar una vía de entrada y una forma de que la página abierta reciba los mensajes.

## Lo que hay hoy

- MarketMax → Telegram: publicación de alertas por cuenta (`<worker>/alertas`) y ping de prueba (`<worker>/probar`).
- El bot no recibe mensajes en la página ni existe asociación `chat_id → cuenta` para entrada.
- La página no puede recibir conexiones directas desde Telegram: corre en `127.0.0.1`, detrás de NAT.

## Arquitectura recomendada

1. **Entrada en el Worker:** agregar una ruta pública HTTPS, por ejemplo `/telegram/webhook`.
2. **Seguridad Telegram:** configurar `setWebhook` con `secret_token`; validar `X-Telegram-Bot-Api-Secret-Token`, cuerpo máximo, comandos permitidos y rate limit.
3. **Alternativa sin webhook:** el Worker consulta `getUpdates` con Cron; no necesita exponer una ruta de entrada, pero agrega latencia y complejidad de offsets. Para respuestas casi inmediatas conviene webhook.
4. **Vincular cuenta:** desde Configuración, el EXE genera un código de un solo uso y vence. En Telegram se envía `/vincular <codigo>`. El Worker guarda `chat_id ↔ usuario` en D1/KV. Solo ese chat puede recibir o enviar datos de esa cuenta.
5. **Cola:** el Worker guarda mensajes pendientes por cuenta con vencimiento. La página, a través del EXE autenticado, consulta `/api/local/telegram/mensajes` o recibe SSE/WebSocket. El EXE hace de puente; el Worker nunca habla directo con `127.0.0.1`.
6. **Pantalla:** marcar como leído, mostrar mensaje o ejecutar una acción permitida (por ejemplo, “agregar a favoritos” o “vincular alerta”). Las acciones peligrosas deben pedir confirmación en la página.
7. **Mini App opcional:** validar `initData` de Telegram con el bot token, o usar un login propio de MarketMax. No confiar en el `username` de Telegram como identidad.

## Reglas de seguridad

- El **bot token** y el **secret del webhook** se guardan como secretos del Worker; nunca en la página ni en Git.
- El `chat_id` solo se usa después de vincularlo a una cuenta con código de un solo uso.
- Validar todo mensaje entrante; no ejecutar texto libre como código ni incluir datos privados en respuestas a chats no vinculados.
- Mensajes con vencimiento y límites de tamaño; revocar la vinculación desde Configuración.
- La página no debe exponer el Worker sin autenticación ni abrir el puerto local a LAN.

## Alcance

No implementado al 21/12. Es un módulo agregable al Worker y al EXE sin cambiar el formato de las cuentas. Para “que el bot responda y la página lo muestre”, el camino más corto es webhook + cola en D1/KV + polling autenticado del EXE.
