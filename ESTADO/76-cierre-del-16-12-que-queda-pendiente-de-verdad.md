## 76. Cierre del 16/12: que queda pendiente de verdad

### Hecho y verificado en el turno
- **`TELEGRAM_TOKEN` en el Worker**: cargado por la API de Cloudflare (el
  Worker tenia GITHUB_TOKEN/REPO/ARCHIVO pero no el del bot; por eso /probar
  daba "Falta configurar TELEGRAM_TOKEN"). Probo /probar con los dos codigos:
  `{"ok":true,"pong":true,"chat":"1448333475"}` (juanserra) y
  `"chat":"1552824062"` (raderlycampos). Mensajes reales mandados.
- Corrida del 16/12 21:25 UTC **SUCCESS**; Release `datos-2026-12-16` con
  `accesos` + `alertas_worker_url` + 51.917 productos.
- Renombrar listas del inventario (seccion 75), commit `d348440`.
- Paquete: `dist/Carpeta-MarketMax-2026-12-16.zip` (datos 16/12, Worker,
  cooldown con ruedita, renombrar, `.exe` auto-actualizable).

### Pendientes reales (en orden de importancia)
1. **El paquete que se usa sigue saliendo de la base local sin refrescar.**
   La base local es del 14/12; el paquete FINAL se armo con datos del Release
   (16/12) porque `armar_paquete` ahora usa el Release si es mas nuevo. OJO:
   la base local NO se actualizo. Las corridas diarias de Actions actualizan
   la nube, no la base de la PC. Mientras la PC no corra `actualizar.bat`,
   el `accesos`/favoritos locales y las campanitas de la base local quedan
   atrasados (lo que viaja igual es el Release).
2. **KV `TASA` (opcional)**: el freno 429 del Worker solo frena si hay KV.
   Sin KV, el cooldown del cliente (60 s con ruedita) es el unico freno.
   Crear namespace en Cloudflare -> Storage & Databases -> KV -> crear
   `marketmax-tasa` -> Worker -> Settings -> Bindings -> KV -> `TASA`.
   NO rompe nada si falta. Probado en `tests/probar_worker.mjs`.
3. **Mama no tiene campanitas propias en la base local** (`notificaciones`
   vacia). Las suyas llegan por el Worker (alertas_usuarios.json -> Actions ->
   importar_alertas). En la PC de mama abre el paquete, marca la campanita, sube
   alertas. Para que eso viaje: la PC de mama debe tener el paquete nuevo (el
   de hoy) y su chat asignado (ya esta: 1552824062 -> raderlycampos).
4. **Las campanitas de `juanserra` y `raderlycampos` en el repo estan VACIAS**
   (se limpiaron los EAN de prueba 7790001). Hay que marcar campanitas reales
   desde el paquete para probar el aviso diario.
5. **Atomo**: el reintento horario falla mientras la PC este apagada (el
   tunel de casa no existe). No es bug; con la PC prendida anda.
6. **Chats**: el grupo no se usa (decision de diseno: privados). Si algun dia
   se quiere, `bot_chat_id.py --asignar`.
7. **Probar Telegram** depende de `TELEGRAM_TOKEN` en el Worker (ya cargado) y
   del chat asignado. Sin chat -> 404 "Todavía no tiene chat asignado".

### Lo que NO hace falta tocar
- `ACCESOS_JSON` y `WORKER_URL` en GitHub: ya cargados (21:23 y 21:29 UTC).
- `cloudflare_token.txt`: local, gitignored.
- `acceso.txt`: local, gitignored; el repo solo tiene los hashes.
- Servidor/tunel de la PC: apagados; no se usan para el circuito nuevo.


---
