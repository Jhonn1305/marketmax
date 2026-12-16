## 26. Bot de Telegram (Nivel 3)

### El bot

Los nombres de usuario de Telegram solo aceptan `a-z`, `0-9` y `_`: **sin
mayúsculas ni tildes**, y es único en el mundo. `marketmax_bot` ya estaba
tomado. Se creó:

| | |
|---|---|
| Nombre visible | `Marketmax` |
| Usuario | **@Marketmax2_bot** |
| Grupo | **Marketmax Flia Serra** (`chat_id = -5371488422`) |

El nombre **visible** sí acepta mayúsculas y tildes; solo el usuario no.
Un bot por familia es posible (`<apellido>_marketmax_bot`), pero cada uno hay
que agregarlo a su grupo y mandarle `/start` una vez: no es automático.

### Configuración (una sola vez)

`config.txt` (en `.gitignore`, **nunca al repo**):

```
TELEGRAM_TOKEN=...        token de @BotFather
TELEGRAM_BOT=@Marketmax2_bot
TELEGRAM_CHAT_ID=-5371488422
```

**Un bot no puede iniciar el chat.** Alguien del grupo tiene que agregarlo y
escribir algo una vez. Sin eso, Telegram responde 403.

`utils\bot_chat_id.py` descubre el `chat_id` y lo guarda:

```
python utils\bot_chat_id.py            (muestra los chats)
python utils\bot_chat_id.py --guardar  (escribe el del grupo en config.txt)
```

Si no hay conversaciones todavía, el script **explica qué hacer** paso a paso
en vez de fallar con un error opaco.

### El envío

`utils\enviar_telegram.py`, enganchado como paso **[5b]** de `actualizar.bat`,
después de `avisos_diarios.py` (usa lo que ese deja en `alertas_enviadas`).

| Flag | Qué hace |
|---|---|
| (sin flags) | Manda lo registrado del día |
| `--probar` | Mensaje de conexión de prueba |
| `--simular` | Muestra el texto, no manda |
| `--fecha AAAA-MM-DD` | Fecha de los datos (por defecto hoy UTC) |

**Un mensaje por chat, no uno por producto.** Agrupa en *"Bajaron de precio"*
y *"Con oferta"*, con hasta 15 líneas por sección.

**Si no hay nada, no manda nada.** Un mensaje vacío todos los días hace que el
grupo silencie el bot en una semana.

Ejemplo real armado con la base (3 productos que bajaron 35% en Jumbo):

```
🔔 MarketMax · datos del 2026-12-07

Bajaron de precio (3)
• Pelota De Basket N7  ~~$26.999~~ $17.549 −35% · Jumbo
• Masa Cloud Play Doh  ~~$15.849~~ $10.302 −35% · Jumbo
• Masa Butter Play Doh Verde  ~~$14.699~~ $9.554 −35% · Jumbo
```

Se mandó al grupo real y llegó. Después se borraron esos datos de prueba: la
campanita, `alertas_pendientes` y `alertas_enviadas` quedaron en 0.

### Verificado

| Prueba | Resultado |
|---|---|
| Token (`getMe`) | `@Marketmax2_bot` |
| Descubrir el grupo | `-5371488422`, "Marketmax Flia Serra" |
| Mensaje de prueba al grupo | `enviado` |
| Armado del mensaje (simular) | 333 caracteres (límite 4096) |
| Escapado HTML (`&`, `<`, `>`) | correcto |
| Formato de plata | `$1.760`, `$2.650`, `-`, `$152.999` |
| Caso vacío | devuelve `''`, no manda |
| Regresión Nivel 1 y Nivel 2 | `OK - coinciden` / `TODO OK` |

### Riesgos

- **El token es una credencial.** Si se filtra, cualquiera manda mensajes como
  el bot. Se revoca con @BotFather → `/revoke`.
- **El bot solo manda si la PC está prendida a las 8:00.** Si está apagada, ese
  día no hay mensaje. Mismo riesgo que el scraping.
- **El techo de 4096 caracteres.** Con muchos avisos se corta a 15 líneas por
  sección y se resume con "… y N más".

---
