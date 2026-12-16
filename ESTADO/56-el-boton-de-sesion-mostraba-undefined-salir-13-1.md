## 56. El botón de sesión mostraba "undefined · Salir" (13/12)

### Qué pasaba

Al entrar con usuario y clave en el `.html`, el botón quedaba en
**`👤 undefined · Salir`**.

La causa estaba en el adaptador, que contestaba el login así:

```js
return json({ error: 'En esta PC no hace falta ingresar: tu perfil ya está cargado.',
              local: true }, 200);        // <- 200, o sea "salió bien"
```

Y `submitAuth()` en `index.html` hace:

```js
const data = await res.json();
if (!res.ok) { ...; return; }              // 200 -> no corta
guardarSesion(TOKEN_KEY, data.token);      // undefined
guardarSesion(USER_KEY,  data.username);   // undefined
```

`localStorage.setItem(k, undefined)` guarda el **string** `"undefined"`, que es
*truthy*. A partir de ahí `currentUser()` devolvía `"undefined"` y el botón lo
pintaba tal cual.

**Medido:** `status 200`, respuesta sin `token` ni `username`, y
`localStorage.marketmax_user === 'undefined'`.

O sea: **un "no hace falta entrar" viajaba como si fuera un login exitoso.** Dos
errores, uno de cada lado: el adaptador usaba 200 para algo que no fue un
login, y la página no comprobaba que la respuesta trajera la sesión.

### El arreglo

**Adaptador** (`modo-local.js`):
- `/api/login` y `/api/acceso`: si hay un perfil, devuelven `{token:'local',
  username: PERFIL, local:true, mensaje}` con 200 → el botón muestra el nombre
  real del perfil que viene en el paquete.
- Si no hay perfil: **409** con el motivo. Se muestra el error, no se guarda
  nada.
- `/api/register`: **409** con "en esta PC no se pueden crear cuentas". Crear
  una cuenta necesita un servidor donde guardarla; antes también devolvía 200.
- `/api/logout`: 200 vacío, para que salir no rompa.

**Página** (`index.html`):
- `submitAuth()` ahora exige `data.token` **y** `data.username` aunque el status
  sea 200. Si falta alguno, es error.
- `renderAuth()` limpia de `localStorage`/`sessionStorage` cualquier valor
  guardado como el **texto** `"undefined"` o `"null"`. Es la red para quien ya
  lo tenga guardado: se arregla al recargar, sin borrar nada a mano.

### Verificado

| | antes | después |
| --- | --- | --- |
| `/api/login` en el paquete | 200 sin token ni username | 200 con `token:'local'` y `username` |
| `marketmax_user` guardado | `"undefined"` | `raderlycampos` |
| botón | `👤 undefined · Salir` | `👤 raderlycampos · Salir` |
| con `"undefined"` ya guardado | se quedaba pegado | se limpia solo al cargar |
| servidor real (`server.js`) | 200 con token+username | igual, sin tocar |

`probar_login_local.py` y `probar_login_undefined_viejo.py` (nuevos) prueban el
login **por la interfaz**, no la función aislada. `probar_login_servidor.py`
comprueba que el login real sigue andando y que la clave mala sigue dando 401.

**Trampa de la prueba:** "recordar" viene DESMARCADO por defecto, así que la
sesión va a `sessionStorage` y no a `localStorage`. La primera versión de la
prueba miraba solo `localStorage`, daba `null` y parecía un bug donde no lo
había.

### Pendientes que deja esta sección

- Sigue haciendo falta la corrida del lunes para tener precios al día
  (secciones 53–55).

---
