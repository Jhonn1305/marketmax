## 62. Entrar como juanserra mostraba raderlycampos (14/12)

### Qué pasaba

Al iniciar sesión como **juanserra**, el botón decía
`👤 raderlycampos · Salir`.

**Causa:** en el paquete (`modo-local.js`), `/api/login` devolvía siempre
`PERFIL`, que se elige por **"el perfil con más listas"**. En los datos:

| perfil | listas |
| --- | --- |
| raderlycampos | **13** |
| juanserra | **0** |

Así que la regla elegía siempre `raderlycampos`, y el login ignoraba el usuario
que habías escrito.

### El arreglo

El usuario **escrito** manda:

- si está en los perfiles del paquete, entra como ese (y se guarda en
  `mm_local_perfil`, así la próxima vez abre con el suyo);
- si no está, **409** con "El usuario 'x' no viene en este paquete. Los que
  están: juanserra, raderlycampos." — antes se entraba como otro sin avisar;
- vacío (sin escribir nada): se usa el perfil por defecto, como antes.

### Lo que NO se puede hacer en modo local

No hay contraseña que verificar: el paquete no trae hashes. Cualquiera puede
entrar como cualquiera de los dos perfiles que trae. Es el costo de no tener
servidor; en la PC de mamá no importa, pero no es una autenticación real.

### Verificado

`probar_login_usuario_correcto.py` (nuevo): juanserra → "juanserra", raderly →
"raderlycampos", usuario inexistente → aviso y no entra. Más
`probar_login_local.py`, `probar_login_undefined_viejo.py`,
`probar_html_sin_puerto.py` y `probar_carrito_local.py`: verde.

---
