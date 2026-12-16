## 51. Telegram: avisar "Nada nuevo hoy" (11/12)

### Lo que pidió el usuario

> ¿Puedes ejecutar manualmente el mensaje diario de telegram para asegurarnos
> que funcione automáticamente? En realidad me gustaría cambiarlo a que cuando
> no hubiera ningún cambio que diga algo como "Nada nuevo hoy!"

### El problema

`enviar_telegram.py` **no mandaba nada** si no había avisos:

```python
if not avisos:
    print(f"sin avisos registrados para {fecha}: no se manda nada.")
    return 0
```

Eso deja la duda de si el bot anda. Un día sin mensajes puede ser
**"no cambió nada"** o **"se rompió"** — y desde afuera se ven igual.

### Cómo quedó

| Situación | Qué manda |
|---|---|
| Hay bajas u ofertas | El detalle de siempre (no cambió). |
| No hay nada nuevo | Un mensaje corto con la fecha y los días seguidos sin cambios. |

```
😴 MarketMax · datos del 2026-12-11

Nada nuevo hoy
Ningún producto de tu campanita bajó de precio ni tiene oferta nueva.

(4 días seguidos sin cambios)
```

Si hay productos en la campanita, dice cuántos se revisaron:

> Se revisaron 12.345 productos de tu campanita y ninguno bajó de precio…

**Sin campanita no dice "revisé 0 productos"**: sería anunciar un trabajo que no
se hizo.

`--sin-novedades` vuelve al comportamiento viejo, por si un día molesta.

### La cuenta de días seguidos

Se guarda en `logs\telegram_sin_novedad.json` (**gitignored**: es estado de la
máquina, igual que la cola de Átomo). Si el archivo no existe o está roto, la
cuenta empieza de cero y **nunca rompe el envío**.

### Pruebas ejecutadas

**1. Envío real a Telegram.** No sirve de nada simular: se mandó de verdad al
grupo **"Marketmax Flia Serra"** por el bot `@Marketmax2_bot`:

```
✅ MarketMax — El bot quedó conectado...        (mensaje de prueba)
😴 MarketMax · datos del 2026-12-11 ...        (mensaje de nada nuevo)
```

**2. `tests\probar_telegram.py` — 22 verificaciones** del texto: el mensaje de
nada nuevo, el de novedades sin cambios, el escapado de HTML, la cuenta de
días seguidos (avanza y se resetea), la memoria rota y que **el token nunca
aparezca en un error**.

**3. `tests\probar_telegram_actions.py` — el runner simulado.** Esto era lo que
faltaba: en la PC anda porque hay `config.txt`, pero en Actions **ese archivo no
existe** (está en `.gitignore`) y lo tiene que escribir `preparar_entorno.py`
desde los secretos. Se montó un directorio temporal sin `config.txt` y se
comprobó:

```
[env] config.txt escrito
sin avisos ... se avisa igual (1 día sin cambios)
  OK  no dice SALTEADO
  OK  arma el mensaje de nada nuevo
  OK  sale con 0
  OK  sin credenciales: dice SALTEADO y sale con 0 (no pinta la corrida de rojo)
  OK  con avisos: muestra "Bajaron de precio" y no dice "nada nuevo"
```

### Bug encontrado probando

`dias_sin_novedad()` sumaba un día **cada vez que se lo llamaba el mismo día**:
después de registrar, volvía a decir 2 en vez de 1. Se arregló para que
preguntar dos veces el mismo día no cuente doble.

### Ojo con el túnel de Átomo

A las 05:50 la PC había dormido y **el túnel estaba caído**. Levantarlo dio
**429** de Cloudflare dos veces, pero al segundo intento el túnel **sí se
registró** (conexión establecida en `eze02`) y la URL nueva quedó publicada en
los secretos. El 429 es del pedido de la URL, no del túnel.

**Moraleja:** si la PC durmió, el túnel necesita levantarse antes de disparar la
corrida a mano; si no, Átomo falla por bloqueo de IP.

---
