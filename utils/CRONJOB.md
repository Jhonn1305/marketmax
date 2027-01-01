# Configurar cron-job.org — disparador de la actualización diaria

**Por qué existe este archivo.** El `schedule` de GitHub Actions **no dispara**
en este repo. Medido el 10/12/2026: 8 horas con un cron cada hora (Átomo) y otro
cada 10 minutos (de prueba) → **0 corridas**. Las 3 corridas que hubo fueron
todas a mano. No es la expresión del cron ni la ramificación ni el 2FA: es del
lado de GitHub (problema conocido, ver las discusiones de la comunidad).

Así que el disparador pasa a ser **cron-job.org**, un servicio gratuito que hace
la llamada HTTP a la hora exacta.

---

## Los datos que hay que pegar

```
TÍTULO:    MarketMax actualizacion diaria

URL:       https://api.github.com/repos/Jhonn1305/marketmax/actions/workflows/469126491/dispatches

MÉTODO:    POST

HORARIO:   11:17 UTC  →  cada día
           (11:17 UTC = 08:17 de Mendoza)
```

### Encabezados (Headers)

| Nombre | Valor |
|---|---|
| `Accept` | `application/vnd.github+json` |
| `Authorization` | `Bearer <TOKEN>` |
| `Content-Type` | `application/json` |
| `X-GitHub-Api-Version` | `2022-11-28` |

### Cuerpo de la petición

```json
{"ref":"master"}
```

---

## El TOKEN

Es el mismo que usa `git push` en esta PC. Se puede volver a leer con:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tests\ver_credencial.ps1
```

O desde GitHub: **Settings → Developer settings → Personal access tokens**. El
token que hay guardado empieza con `gho_` y tiene 40 caracteres.

**Qué permisos tiene que tener:** `workflow` (Actions: write) sobre este repo.
Si el token actual no alcanza, cron-job.org va a devolver **403** y hay que crear
uno nuevo con ese permiso.

⚠️ **El token es una contraseña.** No va al repo (que es público), ni a un
mensaje, ni a una captura. Se pega directamente en cron-job.org.

---

## Paso a paso en cron-job.org

1. Crear la cuenta en https://console.cron-job.org/signup y confirmar el mail.
2. **Cronjobs → Create cronjob**.
3. **Title**: `MarketMax actualizacion diaria`
4. **URL**: la de arriba.
5. **Schedule**: *Every day at* → `11:17`. Zona horaria: **UTC**
   (si la ponés en Buenos Aires, tienen que ser las **08:17**, no las 11:17).
6. Pestaña **Advanced**:
   - **Request method**: `POST`
   - **Headers**: los 4 de la tabla de arriba.
   - **Request body**: `{"ref":"master"}`
   - Activar **"Treat redirects as success"** (no debería haber, pero por las dudas).
7. **Test run** antes de guardar. Tiene que dar **HTTP 204**.
8. **Create**.

---

## Cómo saber que funciona (las primeras 2 semanas)

| Cuándo | Qué mirar |
|---|---|
| Después del test | Que la corrida aparezca en https://github.com/Jhonn1305/marketmax/actions |
| Todos los días | Que haya una corrida nueva con evento `workflow_dispatch` |
| Si un día falta | Revisar el **historial** del job en cron-job.org: dice el código HTTP de cada intento |

En cron-job.org queda el log de cada ejecución con el código de respuesta. Si
ves `204` pero no hay corrida en GitHub, el problema es el token (le falta el
permiso `workflow`).

---

## Mientras tanto: la PC sigue siendo el respaldo

**NO apaguemos la tarea de la PC todavía.** Durante 2 semanas conviven
las dos:

| | PC | cron-job.org → Actions |
|---|---|---|
| Cuándo | 06:54 (tarea programada) | 08:17 |
| Qué hace | scraping + carga + paquete | lo mismo |

Las dos escriben en la misma base local y commitean al mismo repo. **Está bien:**
no se pisan, porque la de la PC corre antes y la de Actions después. Si una
falla, la otra deja los datos del día.

### Cómo apagar la PC cuando haya 2 semanas limpias

1. Abrir **Programador de tareas** de Windows.
2. Buscar la tarea de `actualizar.bat` (la que hoy corre a las 6:54).
3. **Deshabilitar** (no borrar: dejarla ahí por si hay que volver atrás).
4. Esperar 3 días y confirmar que la corrida de las 08:17 sigue bajando datos.

### Cómo volver atrás (rollback)

- Si Actions falla: **habilitar** de nuevo la tarea de la PC. Listo.
- Si cron-job.org no dispara: la PC sigue haciendo todo igual que hoy.

**El rollback es solo volver a prender la tarea.** Por eso no se borra.

---

## 17/12: el job de cron-job.org se habia perdido -> RECREADO

El job original ("MarketMax actualizacion diaria") **desaparecio de la cuenta**
(API: `GET https://api.cron-job.org/jobs` devolvia `{"jobs":[]}`). Se volvio a
crear por la API de cron-job.org (la key esta en `cron_job_token.txt`, local y
gitignored. Ojo: es la API key de cron-job.org, NO un token de GitHub).

**Job creado: id 9098274** (guardado en `cron_job_id.txt`).

| Campo | Valor |
|---|---|
| URL | `https://api.github.com/repos/Jhonn1305/marketmax/actions/workflows/469126491/dispatches` |
| Metodo | POST |
| Horario | **11:17 UTC** todos los dias (= 08:17 Mendoza) |
| Headers | Accept, Authorization (Bearer <token de git>), Content-Type, X-GitHub-Api-Version |
| Body | `{"ref":"master"}` |

La API de cron-job.org **crea con `PUT /jobs`** (no POST; POST da 404). El
siguiente disparo previsto: 17/12 11:17 UTC. Si hay que recrearlo:

```
GET  https://api.cron-job.org/jobs            (Authorization: Bearer <cron_job_token>)
PUT  https://api.cron-job.org/jobs            body {"job": {...}}
```

## 30/12/2026: redirigido a la matriz

El job `9098274` seguía apuntando al workflow viejo `actualizar.yml`
(`447551753`). Ese workflow usa `cadena.py`; ahora que Fravega está publicada,
`cadena.py` también la incluye y en Ubuntu da **HTTP 403**. El fallo diario de
Telegram (`fravega: HTTP Error 403`) venía de ahí.

Se actualizó solo la URL del job a `actualizar_matriz.yml` (`469126491`):

- mismo horario: 11:17 UTC;
- mismo método/headers/body: `POST` con `{"ref":"master"}`;
- jobId `9098274`; URL verificada por `GET /jobs/9098274`.

El workflow viejo `actualizar.yml` queda solo como dispatch manual y no debe
usarse para la actualización diaria; la matriz incluye el job local de Fravega.

## 1/1/2027: un solo mensaje matinal

El `schedule` de GitHub de `actualizar_matriz.yml` se eliminó: disparaba otra
corrida a la tarde y duplicaba mensajes. Ahora la matriz se dispara solo por
cron-job.org (11:17 UTC) o a mano.

`enviar_telegram.py` y `avisar_roturas.py` comparten
`logs/telegram_envio_diario.json` (por chat y fecha). El primer envío exitoso
del día marca el chat; los siguientes se saltean. `avisar_roturas.py` además
solo lee diagnósticos de HOY. Ver nota 67.
