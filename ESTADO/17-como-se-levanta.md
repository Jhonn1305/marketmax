## 17. Cómo se levanta

```powershell
D:\NodeJS\node.exe server.js          # desde app\, puerto 3000
cloudflared tunnel --url http://127.0.0.1:3000 --no-autoupdate
```

La URL pública queda en `logs\url_publica.txt` y se expone en `GET /api/ping`.

Base de datos: `db\marketmax.db`.

**Respaldos:**

| Archivo | Qué contiene |
|---|---|
| `db\marketmax.antes-carrito.db` | Base antes de pasar Carrefour al carrito |
| `JUMBO\jumbo_antes_promos_viejas.jsonl` | JSONL de Jumbo con los 4.664 descuentos viejos |
| `db\marketmax.antes-alertas.db` | Base antes de crear las tablas de alertas |
| `db\marketmax.antes-password.db` | Base antes de cambiar la clave de `juanserra` |

---
