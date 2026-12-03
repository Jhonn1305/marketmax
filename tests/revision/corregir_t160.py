# -*- coding: utf-8 -*-
"""Turno 160: cinta de Atomo a 2px + botones de fila con la paleta de Ver mas
+ la misma flechita en todos los botones de link."""
from pathlib import Path

P = Path(r"D:\Escritorio\MARKETMAX\app\public\index.html")
t = P.read_text(encoding="utf-8")


def rep(viejo, nuevo, etiqueta):
    global t
    assert viejo in t, f"NO ENCONTRADO: {etiqueta}"
    t = t.replace(viejo, nuevo, 1)
    print(f"  ok: {etiqueta}")


print("1) Cinta de Atomo de 3px a 2px")
rep("""    // Atomo: bloque rojo, letras blancas, cinta AMARILLA de 3px (el detalle de
    // la marca). Sin borde propio: la cinta hace de marco.
    atomo:     { fondo: '#c8102e', texto: '#ffffff', borde: '#ffd200',
                 cinta: '#ffd200', grosorCinta: '3px' },""",
    """    // Atomo: bloque rojo, letras blancas, cinta AMARILLA de 2px (el detalle de
    // la marca, mas fino que los otros tres por pedido del usuario). Sin borde
    // propio: la cinta hace de marco.
    atomo:     { fondo: '#c8102e', texto: '#ffffff', borde: '#ffd200',
                 cinta: '#ffd200', grosorCinta: '2px' },""",
    "grosorCinta atomo")

print("\n2) Botones de la tabla principal: misma paleta que los de 'Ver mas'")
# Los botones de fila (.super-link) pasan a llevar exactamente los mismos
# colores que .link-super.link-*, para que se vean igual en las dos pantallas.
viejo_vea = """  tr.fila-vea .super-link {
    background: #ffe066; color: #c01818; border-color: #e8c400;
  }
  tr.fila-vea .super-link:hover { background: #ffd633; color: #a01313; }"""
nuevo_vea = """  /* El boton de la fila lleva la MISMA paleta que el de "Ver mas"
     (.link-super.link-<super>): si se ven distintos, parece que son cosas
     distintas cuando los dos abren el mismo producto. */
  tr.fila-vea .super-link {
    background: #ffe680; color: #a51212; border-color: #3f9a48;
  }
  tr.fila-vea .super-link:hover { background: #ffd633; color: #a51212; }"""
rep(viejo_vea, nuevo_vea, "boton vea")

viejo_coto = """  tr.fila-coto .super-link {
    background: #fff5f5; color: #ffffff; border-color: #e02424;
    text-shadow:
      -1px -1px 0 var(--fila-realce), 1px -1px 0 var(--fila-realce),
      -1px  1px 0 var(--fila-realce), 1px  1px 0 var(--fila-realce);
  }
  tr.fila-coto .super-link:hover { background: #ffecec; color: #ffffff; }"""
nuevo_coto = """  tr.fila-coto .super-link {
    background: #ffffff; color: #ffffff; border-color: #e02424;
    text-shadow:
      -1px -1px 0 #e02424, 1px -1px 0 #e02424,
      -1px  1px 0 #e02424, 1px  1px 0 #e02424;
  }
  tr.fila-coto .super-link:hover { background: #fff0f0; color: #ffffff; }"""
rep(viejo_coto, nuevo_coto, "boton coto")

viejo_jumbo = """  tr.fila-jumbo .super-link {
    background: #f6faf7; color: #ffffff; border-color: #0d5c2b;
    text-shadow:
      -1px -1px 0 var(--fila-realce), 1px -1px 0 var(--fila-realce),
      -1px  1px 0 var(--fila-realce), 1px  1px 0 var(--fila-realce);
  }
  tr.fila-jumbo .super-link:hover { background: #e9f3ec; color: #ffffff; }"""
nuevo_jumbo = """  tr.fila-jumbo .super-link {
    background: #ffffff; color: #ffffff; border-color: #0d5c2b;
    text-shadow:
      -1px -1px 0 #0d5c2b, 1px -1px 0 #0d5c2b,
      -1px  1px 0 #0d5c2b, 1px  1px 0 #0d5c2b;
  }
  tr.fila-jumbo .super-link:hover { background: #eef7f1; color: #ffffff; }"""
rep(viejo_jumbo, nuevo_jumbo, "boton jumbo")

viejo_cf = """  tr.fila-carrefour .super-link {
    background: #e0001b; color: #ffffff; border-color: #ff5568;
    text-shadow:"""
nuevo_cf = """  tr.fila-carrefour .super-link {
    background: #08243f; color: #ffffff; border-color: #e0001b;
    text-shadow:"""
rep(viejo_cf, nuevo_cf, "boton carrefour (fondo navy + borde rojo)")

# hover de carrefour: que no quede sobre rojo
rep("  tr.fila-carrefour .super-link:hover { background: #ff1b34; color: #ffffff; }",
    "  tr.fila-carrefour .super-link:hover { background: #0e3360; color: #ffffff; }",
    "hover carrefour")

# Atomo: el boton de fila
viejo_atomo_anchor = "  /* El boton de empate es texto sobre gris: nunca lleva resaltado. */"
nuevo_atomo = """  /* Atomo: rojo con letras blancas y borde amarillo, igual que en "Ver mas". */
  tr.fila-atomo .super-link {
    background: #c8102e; color: #ffffff; border-color: #ffd200;
  }
  tr.fila-atomo .super-link:hover { background: #a80c26; color: #ffffff; }
  /* El boton de empate es texto sobre gris: nunca lleva resaltado. */"""
rep(viejo_atomo_anchor, nuevo_atomo, "boton atomo")

print("\n3) La misma flechita en TODOS los botones de link")
# En "Ver mas" el boton dice "Abrir ↗". En la tabla decia solo el nombre del
# super. Se agrega la flecha para que se lea igual.
rep("""      linkHtml = `<a href="${esc(opcionesLink[0].url)}" target="_blank" class="super-link">${esc(opcionesLink[0].nombre)}</a>`;""",
    """      linkHtml = `<a href="${esc(opcionesLink[0].url)}" target="_blank" class="super-link">${esc(opcionesLink[0].nombre)} ↗</a>`;""",
    "flecha en el boton de fila")

P.write_text(t, encoding="utf-8", newline="\n")
print("\nescrito")
