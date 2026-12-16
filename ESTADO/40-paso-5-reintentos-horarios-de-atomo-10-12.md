## 40. Paso 5: reintentos horarios de Átomo (10/12)

### El problema

Átomo es el único de los 5 que falla por algo que **no se arregla reintentando**:
el sitio **nos bloquea la IP** (corta el puerto 443 por 3 a 19 minutos). Medido
el 2/12: con 8 hilos el bloqueo duró 19 minutos; con 4 no pasó nunca.

Dentro de la cadena diaria no se puede insistir: la cadena ya terminó cuando
el bloqueo se suelta. Por eso Átomo se quedaba viejo — el historial tiene
`2026-12-07`, `2026-12-09`, y **falta el 8 entero**.

### Lo que se construyó

**`utils/cola_atomo.py`** — la cola. No es un cron ciego: antes de pedir nada
aplica **8 reglas de corte**.

| # | Regla | Qué hace |
|---|---|---|
| **1** | COMPLETO | Ya hay datos de hoy → no hace nada |
| **2** | 24 HORAS | El intento salió bien → se da por hecho |
| **3** | 12 INTENTOS | Se agotaron los 12 intentos del día |
| **4** | 3 BLOQUEOS | Tres bloqueos seguidos → **espera 3 horas**, no 1 |
| **5** | CONCURRENCIA | Ya hay un intento en curso → se descarta |
| **6** | PC ENCENDIDA | Si corre en la PC, primero se intenta el proxy |
| **7** | PROXY OK | Corrió por el proxy y trajo datos → se da por bueno |
| **8** | FECHA AJENA | Los datos **no** son de hoy → se descartan, no se cargan |

El estado vive en `logs/cola_atomo.json`: sin ese archivo "3 bloqueos
seguidos" y "12 intentos" no se podrían contar.

### Dos bugs encontrados construyéndola

**`os.kill(pid, 0)` mata el proceso en Windows.** Se usaba para saber si el
dueño de un lock seguía vivo — en Unix `señal 0` es solo una prueba, pero en
Windows `os.kill` llama a `TerminateProcess` con cualquier señal. La prueba se
mató a sí misma. Ahora usa `tasklist` en Windows y `os.kill` solo en Unix.

**El lock de concurrencia tiene que vencer.** Un lock con un PID que ya no
existe (la corrida anterior se cortó) dejaba la cola trabada para siempre. Ahora
se recicla si el proceso dueño no existe o si tiene más de 2 h.

### Dónde corre

| Lugar | Cómo | Cuándo |
|---|---|---|
| GitHub Actions | `.github/workflows/atomo_cola.yml` | cron `0 * * * *` |
| La PC | `cola_atomo.bat` | programar a mano |

En Actions el estado no sobrevive entre corridas (cada una arranca en una
máquina limpia), así que se guarda como **artefacto con nombre fijo** y se
recupera al principio.

**Va en su propio workflow y su propio `group` de concurrencia**: si Átomo falla
no puede frenar a los otros 4 súpers.

### La regla 8 y el commit

`utils/verificar_frescura.py` es el guardián del commit: el workflow **solo
commitea el JSONL si la fecha es de hoy**. Sin eso, un intento que trae datos
viejos pisaría el catálogo bueno.

### Cómo se probó

```
tests\probar_cola_atomo.py  ->  18 OK, 0 fallas
```

Cubre las 8 reglas con estado simulado, el lock (incluido el caso del PID
muerto) y el paso a fecha de Mendoza.

Un detalle que costó: `forzar=True` salteaba **todas** las esperas, así que la
regla 1 (COMPLETO) ganaba siempre y no se podían medir la 2, la 3 ni la 4. Se
separó en dos: `ignorar_frescura` saltea **sólo** la regla 1 (lo que usan las
pruebas) y `forzar` saltea todo (para correr a mano).

Corrida real, punta a punta:

```
[DATO] fecha anterior: 2026-12-09   (el 8 no existe)
$ python utils\cola_atomo.py --correr-ahora
    [*] barrido en 85.0s
    [*] productos: 3443 (con stock 3419, con precio 3419)
    [*] errores HTTP: 0
[COMPLETO] datos de hoy (2026-12-10), 3443 productos  (85s)

$ python utils\cola_atomo.py --correr-ahora
[CORTE] COMPLETO: los datos ya son de hoy (2026-12-10)
```

La segunda corrida **no pidió nada**: la regla 1 la cortó.

---
