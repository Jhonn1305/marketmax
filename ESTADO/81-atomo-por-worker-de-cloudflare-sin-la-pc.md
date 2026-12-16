## 81. Átomo sin la PC: proxy por Cloudflare Worker (16/12)

**Decisión**: ver 80. La salida de Cloudflare pasa el bloqueo de IP de
atomoconviene (medido 4/4), así que el Worker hace de proxy. **Átomo ya no
depende de la PC.**

### Lo que se hizo
1. **`worker/alertas/worker.js`** — endpoint proxy:
   `GET /proxy/{token}{ruta}`. El token va en la ruta (como el proxy de
   casa); solo reenvía a `https://atomoconviene.com` rutas que empiecen con
   `/atomo-ecommerce/`. Sin token válido → 403; sin token configurado → 404.
   Token = secreto del Worker `ATOMO_PROXY_TOKEN` (el mismo de
   `logs/proxy_atomo_token.txt`, 32 chars).
2. **`utils/http_worker.py`** — `SesionWorker`, igual a `SesionTunel` pero
   pega a `/proxy/{token}{ruta}` del Worker. Se activa con
   `ATOMO_WORKER_URL` + `ATOMO_WORKER_TOKEN` (también acepta
   `ATOMO_PROXY_URL`/`ATOMO_PROXY_TOKEN` si la URL contiene `workers.dev`).
3. **`ATOMO/Atomo.py`** — la sesión se elige así: **Worker → túnel de casa →
   directo**. En `verificar_muestra` igual.
4. **`utils/cola_atomo.py`** — `decidir` dice
   `PROXY: se usa el Worker de Cloudflare (ATOMO_WORKER_URL)` si están las
   variables; después el túnel; después directo.
5. **Workflows** — `actualizar.yml` y `atomo_cola.yml` pasan
   `ATOMO_WORKER_URL: ${{ vars.ATOMO_WORKER_URL }}` y
   `ATOMO_WORKER_TOKEN: ${{ secrets.ATOMO_WORKER_TOKEN }}`. Se sacaron
   `ATOMO_PROXY_URL`/`TOKEN` de los workflows (los secretos quedan en
   GitHub por si se vuelve atrás; ya no se usan).
6. **`atomo_cola.yml`** — input nuevo `forzar` (para probar a mano ignorando
   las reglas de espera).
7. **GitHub** — variable `ATOMO_WORKER_URL` = `https://marketmax-alertas.juanserracam1305.workers.dev`;
   secreto `ATOMO_WORKER_TOKEN` = el token del proxy (cargados por API).
8. **Cloudflare** — `ATOMO_PROXY_TOKEN` cargado como secreto del Worker; el
   Worker fue desplegado con el proxy (por API, formato ES module).

### Verificado (en vivo, 16/12 23:07 UTC)
- Disparé `atomo_cola.yml` con `forzar=true`: el log dice
  `[>] PROXY: se usa el Worker de Cloudflare (ATOMO_WORKER_URL)` y
  `[worker] usando el proxy de Cloudflare para Átomo`; **13/13 categorías,
  3460 productos, sin bloqueo**, commit `Atomo: catalogo 2026-12-16`.
- Local: `SesionWorker` trae 754 KB por página; `/proxy/<token>/...` 200;
  sin token 403; ruta mala 404.
- `SesionWorker` se elige antes que el túnel (`hay_worker()` true).

### La PC ya no hace falta para Átomo
- Tarea `MarketMax - Guardian` **deshabilitada** y detenida; `cloudflared` y
  `proxy_atomo.py` terminados a mano. El túnel de casa queda como **plan B**
  (código intacto: `utils/http_proxy_tunel.py`, `utils/tunel_atomo.py`,
  `scripts/encender.py`).
- Para volver atrás: cargar `ATOMO_PROXY_*` en los workflows y prender el
  Guardian (`Enable-ScheduledTask "MarketMax - Guardian"`).
- **Tareas que quedan**: `MarketMax - Sincronizar` (Ready, baja el Release a
  la base local al iniciar sesión). Las demás, deshabilitadas.

### Riesgos / a vigilar
- Si Cloudflare bloquea Átomo (hoy 4/4 anda), el Worker devolvería otro
  status y Átomo fallaría; plan B = túnel de casa.
- El Worker gratis: 100.000 peticiones/día (Átomo hace ~45), CPU 10 ms (el
  fetch no cuenta CPU).
- Los secretos `ATOMO_PROXY_URL`/`TOKEN` quedan en GitHub sin uso.
