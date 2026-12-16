## 21. Grupos familiares

**Para qué:** los súpers y precios cargados a mano son de la **casa**, no de la
persona. Si la carnicería la carga uno, la tiene que ver el otro.

**Lo que NO cambia:** la campanita de alertas y los favoritos siguen siendo
**por usuario**. Cada uno monitorea lo que le interesa — y eso también define
a quién le llega el mensaje de Telegram cuando exista (Nivel 3): al que tiene la
campanita puesta, no a todos.

### Tablas

| Tabla | Qué guarda |
|---|---|
| `grupos` | `id`, `nombre`, `creado_en` |
| `grupo_invitaciones` | `codigo_hash` (sha256, **nunca el código en claro**), `grupo_id`, `creado_por`, `expires_at`, `usado_por`, `usado_en` |
| `users.grupo_id` | Columna nueva. `NULL` = sin grupo |

`grupo_id` **no se guarda en la sesión**: `grupoDe(req)` lo busca en cada
request. Un usuario que cambia de grupo cambia al instante y no hay dato
duplicado que se desincronice.

### Endpoints

| Ruta | Qué hace |
|---|---|
| `POST /api/grupo` | Crea grupo con `{nombre}`. 409 si ya estás en uno |
| `GET /api/grupo` | Grupo, miembros e invitaciones (sin el código en claro) |
| `POST /api/grupo/invitar` | Genera un código de 9 bytes en base64url, vence en 7 días. **Se muestra una sola vez** |
| `POST /api/grupo/unirse` | `{codigo}` — entra al grupo del que invitó |
| `POST /api/grupo/salir` | Te saca del grupo |

### Reglas

- El código se guarda **hasheado** (`sha256`), igual que el acceso por código.
  Si se pierde, se genera otro: no se puede recuperar.
- Un código sirve **una sola vez**.
- "No existe", "vencido" y "ya usado" devuelven **el mismo mensaje**: no se
  filtra cuál de los tres fue.
- Al unirse, si el usuario ya estaba en otro grupo, **los dos grupos se
  fusionan** y el viejo se borra. No se cubican grupos.
- Salir no borra nada más.

### Grupo de la casa ya creado

`utils\crear_grupo_casa.py` deja a todos los usuarios existentes en un grupo.
Sin `--aplicar` solo muestra qué haría.

```
python utils\crear_grupo_casa.py --nombre "Casa" --aplicar
```

Estado actual: grupo **1 "Casa"** con `raderlycampos` (3) y `juanserra` (9).
Es idempotente y **se corta** si encuentra varios grupos ya asignados: no
adivina a cuál pertenece nadie.

### Verificado (`tests\revision\probar_grupos.py`)

7 escenarios, **todos OK**:

```
1. Ana crea el grupo .......................... OK
   código generado: 55Vbtzqs2eo- .............. OK
2. Beto se une ................................ OK
   los dos se ven como miembros ............... OK
3. reutilizar el código da 401 ................ OK
   un código inventado da 401 ................. OK
4. Dani entra al grupo de Carla ............... OK
   los 4 terminan en el MISMO grupo ........... OK
   el grupo viejo se borró .................... OK
5. Ana tiene el producto en la campanita ...... OK
   Beto (mismo grupo) NO lo tiene ............. OK
6. Dani sale, quedan 3 ........................ OK
7. sin token, GET y POST dan 401 .............. OK
RESULTADO: TODO OK
```

Al final la base quedó limpia: 2 usuarios reales, 1 grupo, 0 invitaciones,
13 favoritos intactos.

**Trampa de la prueba:** el límite de `/api/register` es **5 por hora por IP** y
vive en memoria. Si la prueba se corta a mitad de camino, hay que **reiniciar
el server** para poder volver a correrla. `utils\limpiar_usuarios_prueba.py`
borra los usuarios que hayan quedado (solo nombres con prefijo de prueba).

### Pendiente de este nivel

Los precios manuales **todavía no cuelgan del grupo**, porque el módulo de
precios manuales no existe todavía. Cuando se construya (Nivel 4), el
`store_id` manual tiene que ser `manual_<id_del_grupo>`, no `manual_<id_usuario>`.
Ese es el motivo de haber creado los grupos primero.

---
