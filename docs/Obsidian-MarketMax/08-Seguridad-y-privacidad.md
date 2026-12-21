# 08 — Seguridad y privacidad

## Clave filtrada en Git

- En `tests/carrefour/interceptado.json` había una **Google Maps key pública de Carrefour** obtenida de una respuesta GraphQL de Carrefour; no era una credencial de MarketMax ni de COTO.
- Se reemplazó por `REDACTED_GOOGLE_API_KEY` y se reescribió el historial completo: **187 commits y 12 etiquetas**. `HEAD` local pasó de `3a9d239` a `1e6add0`.
- Se actualizaron los 4 clones locales conocidos (`MARKETMAX`, `marketmax-publicacion`, `marketmax-cuentas-prueba`, `marketmax-coto`), se expiraron reflogs y se ejecutó `git gc --prune=now`. Verificación: 0 coincidencias en historial alcanzable, 0 objetos sin referencia y 0 coincidencias en archivos de trabajo.
- Al reescribir se descartó de dos commits viejos una ruta inválida de Windows que bloqueaba el proceso (`D:\Escritorio\Herramientas Marketmax/...`).
- Había un stash del 16/12 con la historia vieja. Se guardó como `D:\Juan\ChatsDeepseek\MARKETMAX-stash-local-logs-2026-12-16.patch` y se quitó.

### Riesgo residual en GitHub

- La rama y las etiquetas remotas ya no contienen la clave.
- Al cierre, GitHub **todavía respondía por el commit viejo `3a9d239…`** si se pedía por SHA exacto y las **2 alertas** de secret scanning seguían abiertas.
- Para purgar la caché de commits sin referencia hay que pedir a soporte de GitHub que elimine las vistas viejas. Eso no se puede garantizar por API local. Clones o forks de terceros también pueden conservar la historia vieja.
- La clave era de Carrefour; no se puede rotar desde MarketMax. Quedó fuera de los refs activos.

## Auditoría de entorno (21/12)

- **Defender:** tiempo real activo; análisis rápido 01:59–02:03 sin detecciones nuevas. Detecciones viejas tratadas: `bore.exe` (10/12) y un APK (2024). No se pudieron leer exclusiones sin administrador.
- **Extensiones activas de Firefox:** Chrome Remote Desktop, ClearURLs, SaveAI, AdGuard, Bitwarden y HTML/CSS Extractor. Todas firmadas, origen AMO/GStatic. El usuario confirmó que instaló HTML/CSS Extractor. SaveAI y HTML/CSS Extractor tienen permisos amplios.
- **Accesos remotos:** Chrome Remote Desktop (`chromoting`) corriendo y automático con host registrado; extensión activa. Hamachi corriendo y en autoinicio. No había sesión remota tipo 10 activa al chequear. RDP/TermService, WinRM y SSH no estaban activos.
- **OmniRoute:** API `/api/health` pública, `/v1/models` pide autenticación (`401`). Quedó escuchando solo en `127.0.0.1`; la LAN ya no responde en 20128/20131/20132.
- **GitHub:** único colaborador `Jhonn1305`; sin webhooks ni deploy keys; secretos con nombres esperados; workflows normales; commits y corridas recientes de la cuenta/bot. `master` sin branch protection; Dependabot desactivado; secret scanning activo.
- **Túnel viejo:** sin procesos activos; la URL vieja de `trycloudflare.com` no resuelve.
- **Tareas:** `Mantenimiento Disco C` usa `iex irm` para EdgeRemover, pero Edge no está instalado y no se ejecutó en la última corrida (255). No se tocó.

## Reglas para seguir

- No commitear `acceso.txt`, `cuentas.json`, tokens, `.env` ni capturas con respuestas sensibles.
- No compartir el ZIP completo; usar solo el Release limpio o el ZIP de actualización sin cuentas.
- No volver a exponer OmniRoute en `0.0.0.0` sin firewall y autenticación.
- Revisar si Chrome Remote Desktop y Hamachi siguen siendo necesarios.
- Antes de publicar un cambio de historial, recordar pedir la purga a GitHub Support y rotar las credenciales afectadas.
