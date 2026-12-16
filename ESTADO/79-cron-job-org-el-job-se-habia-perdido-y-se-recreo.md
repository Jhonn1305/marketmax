## 79. cron-job.org: el job se habia perdido y se recreo (16/12)

**Sintoma**: Juan no encontraba el job en cron-job.org; y en GitHub no habia
ningun `workflow_dispatch` diario a las 11:17 UTC. Las corridas de
`actualizar.yml` rendian todas por **`schedule`** de GitHub (dispara, pero a
horas impredecibles: 02:29, 02:56, 04:12, 05:02, 08:40, 20:17 UTC).

**Verificado**:
- `cron_job_token.txt` es la **API key de cron-job.org** (no un token de
  GitHub): `GET https://api.cron-job.org/jobs` da 200.
- `{"jobs":[]}` -> la cuenta estaba **vacia**: el job desaparecio de verdad.
- `atomo_cola.yml` (horario `0 * * * *`): el cron de GitHub lo corre **1 a 3
  veces por dia** (no 24). Con el tunel arriba, el que corre trae datos
  (verificado: 22:27 UTC, 3460 productos).

**Recreado** por la API (crear es `PUT /jobs`, no POST: POST da 404):
- **jobId 9098274**, "MarketMax actualizacion diaria", 11:17 UTC diario,
  POST al dispatch de `actualizar.yml`, headers y body de `utils/CRONJOB.md`,
  Authorization = el token `gho_` de git (el mismo que disparo a mano, dio 204).
- `nextExecution`: **2026-12-17 11:17 UTC = 08:17 Mendoza**.
- `cron_job_id.txt` guarda el id; `cron_job_token.txt` agregado a `.gitignore`.

**Relevancia para Atomo**: el tunel de casa existe solo con la PC prendida.
El `schedule` de GitHub cae a cualquier hora; cron-job.org a las 11:17 UTC
(08:17 Mendoza) cae de dia, cuando la PC suele estar prendida -> mas chances
de que Atomo tenga el tunel. Las dos vias no se pisan (hay `concurrency`).

**PENDIENTE de Juan**: confirmar manana que a las 11:17 UTC aparezca la corrida
con evento `workflow_dispatch` (si no aparece: mirar el historial del job en
console.cron-job.org; 204 = el disparo llega, 401/403 = token).

**DECISION PENDIENTE: Atomo sin la PC.**
El cron-job.org NO resuelve que la PC no tenga que estar encendida: solo
fija la hora de la corrida (08:17). Atomo sigue necesitando el tunel de
casa mientras el sitio le bloquee la IP a GitHub Actions. Opciones para
"Atomo sin la PC" (a evaluar): proxy fuera de casa (VPS chica / free tier
de proxy), proxy publico (inseguro), o un runner propio en otra maquina.
Queda anotado; no se hizo nada tocando eso.


---
