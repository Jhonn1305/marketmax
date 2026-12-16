## 69. Por qué falló "Probar Telegram" y cómo se arregló (15/12)

**Síntoma:** en la PC de mamá, "Probar Telegram" daba
`✘ No se pudo llegar al servidor: NetworkError when attempting to fetch resource.`

**Causas (dos, medidas):**
1. La URL del túnel embebida en el paquete
   (`consolidated-zen-wales-cocktail.trycloudflare.com`) ya no existía: `nslookup`
   daba `Non-existent domain`. Las URLs `trycloudflare` **cambian cada vez que se
   reinicia el túnel**; `logs/url_publica.txt` quedó viejo porque lo escribe
   `arrancar.bat` una sola vez. `build_paquete.py` lo leía tal cual.
2. El servidor Node estaba apagado (y quien lo arranca no le pasaba el token:
   `/api/telegram/ping` contestaba 503 `Faltan TELEGRAM_TOKEN...`), además el
   túnel del servidor no estaba corriendo.

**Arreglos:**
- `build_paquete.py` lee la **URL viva** del túnel desde `http://127.0.0.1:20241/metrics`
  (`userHostname=...`), igual que `tunel_atomo.py`; si no está, cae al archivo.
  Así el paquete lleva la URL correcta al armarlo.
- `server.js` lee `config.txt` (el de esta PC, que ya tiene TELEGRAM_TOKEN y
  TELEGRAM_CHAT_ID) si faltan las variables de entorno → el ping ya no contesta
  503 en esta PC.
- Para que el ping llegue desde su computadora, el **servidor (puerto 3000) y el
  túnel del servidor (`cloudflared tunnel --url http://127.0.0.1:3000 --metrics 127.0.0.1:20241`)
  tienen que estar arriba** cuando se arma el paquete y cuando ella prueba. Si
  el túnel cambia de URL, hay que rearmar el paquete (ahora se arma con la URL viva).

**Verificado:** `ping` local → `{"ok":true,"pong":true}`; por la URL pública
`https://determines-salmon-benjamin-citizens.trycloudflare.com/api/telegram/ping`
→ 200 `pong`; y en el paquete abierto en Playwright, el botón muestra
"✔ Llegó: mirá tu chat de Telegram (pong 🏓)". Regresión 63/64/65/68: verde.

**Pendiente:** el túnel del servidor y el servidor no se levantan solos si la PC
se reinicia; mientras eso siga así, "Probar Telegram" falla si no están arriba.

---
