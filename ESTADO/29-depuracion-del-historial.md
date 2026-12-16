## 29. Depuración del historial

`utils\depurar_historial.py`, dos fases **siempre en este orden**:

### 1. `--exportar` (el respaldo permanente)

Guarda **cada día completo** en `db\historial-exportado\<fecha>.jsonl.gz`.
Esto va a Drive. Es el histórico completo, fuera del sistema.

Medido: **609.135 filas → 4,5 MB** en 17 archivos (comprimido 130:1).

### 2. `--depurar` (la retención)

| Antigüedad | Qué se guarda |
|---|---|
| últimos 90 días | **todos los días** |
| 90 días → 3 años | 1 de cada 7 (los lunes) |
| más de 3 años | 1 por mes (el día 1) |

De ~13 M filas/año a **~2 M en 3 años**.

**Simulación al día de hoy:**

```
dias en la base: 17
  se conservan: 609,135 filas
  se borrarian: 0 filas (0 dias)
```

Correcto: todos los días son de los últimos 90. **La regla empieza a borrar
recién a los 3 meses.** Se probó el mecanismo, no el borrado (no hay nada viejo
todavía).

---
