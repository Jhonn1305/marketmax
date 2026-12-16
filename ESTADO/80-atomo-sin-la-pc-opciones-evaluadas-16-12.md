## 80. Átomo sin la PC: opciones evaluadas (16/12)

**Pregunta**: ¿el cron-job.org resuelve que la PC no tenga que estar encendida?
**No**. El cron solo fija la hora (08:17) de la corrida en Actions. Los 4
súpers + paquete + avisos NO necesitan la PC; **Átomo sí**, mientras el sitio
bloquee la IP de Actions, porque el único camino hoy es el túnel de casa.

**Pregunta**: ¿Actions lanza a hora impredecible?
**El `schedule` de GitHub, sí** (medido: 02:29, 02:56, 04:12, 05:02, 08:40,
20:17 UTC en vez de 11:17). Con cron-job.org (job 9098274, recreado en la
sección 79) hay un disparo fijo a las 11:17 UTC. El cron horario de Átomo
(`0 * * * *`) igual corre 1-3 veces/día, no 24.

### Opciones para "Átomo sin la PC" (medidas / pensadas)

| Opción | Costo | Necesita PC | Cómo pega | Riesgo |
|---|---|---|---|---|
| **A. Túnel de casa (actual)** | $0 | **Sí** | proxy en la PC + quick tunnel | PC apagada = falla |
| **B. Reintentar desde Actions** (IP intermitente) | $0 | No | directo | el bloqueo a veces pasa (corrida #4) y a veces no; 1-3 intentos/día |
| **C. Proxy por Cloudflare Worker** | $0 | **No** | el Worker hace el fetch a atomoconviene (IP de CF) | **medido: 4/4 OK**, 200, 754 KB |
| **D. VPS gratis con WARP** | $0 | No | VPS + WARP (egress de CF) | más infra; mismo resultado que C |
| **E. Proxy residencial pago** | $1-5/GB | No | IP de casa de terceros | pago, privacidad |
| **F. Proxy público gratis** | $0 | No | IP random | inseguro, no confiable |

**Medición nueva (16/12)**: desde el Worker `GET /diagnostico/atomo` (endpoint
nuevo, sólo devuelve `{status, bytes}`) → **4/4 `status:200`, ~754 KB**. O sea
**la salida de Cloudflare SI pasa el bloqueo de Átomo**. El túnel de casa
funciona porque la salida es la PC; un fetch del Worker saldría desde CF y
también pasa.

**Diseño de la opción C (si se quiere)**:
- Endpoint `POST /proxy/atomo` en el Worker con **token** (como el proxy de
  casa: `logs/proxy_atomo_token.txt`), sólo reenvía a `atomoconviene.com`.
- `utils/http_worker.py`: una `SesionWorker` igual a `SesionTunel` pero que
  pega al Worker. `Atomo.py` la elige si hay `ATOMO_WORKER_URL`/`_TOKEN`
  (o reusa `ATOMO_PROXY_*` apuntando al Worker).
- Costo: 100.000 peticiones/día gratis (Átomo hace ~45), CPU 10 ms no cuenta
  para I/O; cuerpo de respuesta sin límite práctico.
- Conclusion: **C es la opción que cumple "sin PC"**, gratis, medida hoy.
- Pendiente: implementarlo (es chico) o dejar el túnel.

**No recomendado**: F (proxy público). **Pago**: E si algún día C se bloquea.

### Estado de las opciones (para decidir)
- Hoy sigue **A** (túnel, Guardian habilitado).
- **C** está medida como viable; no implementada.


---
