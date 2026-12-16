## 22. Alertas — Nivel 2 (registro diario) y la UI

### 22.1. Bug de fecha encontrado antes de conectar el cron

`fechaFoto()` leía `MAX(updated_at)` de `store_prices`, que es **UTC con hora**
(`2026-12-07T22:40:20+00:00`). Pero `price_history` la escribe `load.py` con
`date('now')`, que es UTC **sin hora**. A las 00:40 del 8 en Mendoza, el
`updated_at` ya dice 8 y el historial todavía dice 7: el freno de alertas y la
comparación contra "la foto anterior" se corrían un día.

Corregido: `fechaFoto()` ahora pregunta a `price_history`, la misma tabla de la
que salen los precios históricos. Una sola fuente de verdad para las dos cosas.

### 22.2. Cron (`utils\avisos_diarios.py`)

Enganchado en `actualizar.bat` como **paso [4/4]**, después del historial y
**antes** del commit a git, para que lo registrado entre en el respaldo.

```
[3/4] Historial y respaldo...
[4/4] Avisos de la campanita...
```

Qué hace:

1. Lee la foto del día y la anterior. **Si no hay foto de hoy no registra nada.**
2. Para cada usuario con campanita pide `/api/alertas/pendientes` (la regla vive
   en el server, no se duplica en el script).
3. Aplica el freno de `dias_freno`, escribe en `alertas_enviadas` y mueve
   `notificaciones.ultimo_aviso`.
4. Avisa si el historial tiene días salteados (`dias_sin_foto`).

| Flag | Qué hace |
|---|---|
| `--simular` | Muestra lo que haría, no escribe |
| `--usuario <nombre>` | Solo ese usuario |

**El freno solo se mueve cuando la comparación fue limpia.** Si el producto
viene con `comparacion_vieja`, se registra pero **no** se toca `ultimo_aviso`:
con una foto rota, una semana de silencio sería un daño peor que un aviso de más.

El token del usuario sale del `ACCESO=` de `para_raderlycampos\config.txt`. Sin
código, ese usuario se saltea con un aviso: **no se le cambia la contraseña**
para que el script funcione.

### 22.3. UI

- **Campanita debajo de la estrella**, en la misma celda (`col-favorito`). Una
  columna nueva para dos iconos dejaba media tabla vacía. Apagada = 🔕 en gris
  al 35%, prendida = 🔔 a color.
- **Botón 🔔 Alertas** en la barra de filtros.
- **Panel `#alertas-modal`** con dos partes: *"Avisaría hoy (N)"* con el
  porcentaje, el precio antes → ahora y el súper; y *"Productos monitoreados"*
  con una ✕ para sacar.
- **🔔 Mis favoritos**: pone en la campaña todos los favoritos que falten, de a
  uno, sin recargar la página.

`/api/alertas` ahora devuelve también `name`, así el panel dice **"Máquina
Afeitar Mujer GILLETTE Venus Íntima 1 Ud"** y no el EAN pelado.

`loadProducts()` pide `watchlist` y `alertas` en **paralelo**
(`Promise.all`): si una llegaba tarde, la fila pintaba la estrella sin la
campanita.

### 22.4. Verificado

**Nivel 2** (`tests\revision\probar_nivel2.py`, con el usuario real):

```
1. primera corrida  → registró avisos .................... OK
2. segunda corrida el mismo día → 0 avisos (freno) ....... OK
3. --simular no escribió nada ............................ OK
```

**UI** (`tests\revision\probar_ui_alertas.py`):

```
50 filas, 50 campanitas, 0 encendidas al empezar
prender una campanita  → on=True, cache=True ............. OK
abrir panel            → abierto, lista correcta ......... OK
sacar desde el panel   → lista 0, tablas 0 ............... OK
errores de consola: ninguno
```

**Panel con datos reales** (`tests\revision\probar_ui_alertas_con_datos.py`),
8 productos que bajaron más del 20%:

```
Ojota Niño Surtido Talle 29-34 Urb     −78,6%  $13.999 → $2.990   VEA
Gancho Para Pelo Mariposa X3u Urb      −83,5%   $5.999 →   $990   Jumbo
Gorro de Beba con Pompon y Orejas      −75,1%  $11.990 → $2.990   VEA
```

Captura: `tests\revision\alertas_con_avisos.png`.

**Regresión:** `probar_grupos.py` (7 escenarios) y `probar_alertas_nivel1.py`
(400 productos, 0 diferencias) siguen en verde.

Ambas pruebas dejan la campanita **como estaba** (vacía) y borran sus filas de
`alertas_enviadas`.

### 22.5. Lo que sigue sin existir

Telegram (Nivel 3). Hoy lo que avisaría **se mira en el panel**: no sale ningún
mensaje.

---
