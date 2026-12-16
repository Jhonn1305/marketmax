## 30. Lo que falta para migrar a Actions

| # | Paso | Estado |
|---|---|---|
| 0 | Arreglar VEA | ✅ Hecho (23.060 productos) |
| 0b | "0 filas = error" | ✅ Hecho, verificado en producción |
| 1 | Freno de suspensión | ⏭️ **Descartado**: con Actions la PC no se necesita |
| 2 | Auditar logs | ✅ Hecho (1 fuga tapada) |
| 3 | Depurar historial | ✅ Herramienta lista y probada |
| 4 | `workflow_dispatch` de prueba | ⬜ **Falta** |
| 5 | Migrar el cron | ⬜ Después del 4 |

### Preocupación nueva: el horario de los cambios

El monitor tiene **89 cambios en 4 días**:

| Súper | Cambios | Hora pico |
|---|---|---|
| Jumbo | 32 | **21:00** (30 de 32) |
| Carrefour | 23 | **21:00** (21 de 23) |
| VEA | 17 | **21:00** (todos) |
| COTO | 8 | 12:00 |
| Átomo | 9 | 01:00 |

**Los tres grandes cambian a las 21:00.** Scrapeando a las 6:30 se capturan
precios de 9,5 horas antes del cambio.

**Pero 89 muestras no alcanzan para decidir**: el monitor detecta cada ~1 h, así
que "21:00" es la hora en que **lo vimos**, no en que cambió. Hay que dejarlo
correr más antes de mover el horario.

---
