"""Parser del slug de Atomo: saca SKU y EAN, arma el nombre con marca."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")


def nombre_desde_link_atomo(link):
    """De 'https://.../61316-bronceador-vn-crema-sapolan-200-ml---7793008018124.html'
    saca ('Bronceador Vn Crema Sapolan 200 Ml', '61316', '7793008018124')."""
    if not link:
        return None
    cola = link.rsplit("/", 1)[-1]
    cola = re.sub(r"\.html?$", "", cola, flags=re.I)
    # El prefijo es el SKU: digitos seguidos de un guion.
    m = re.match(r"^(\d+)-(.+)$", cola)
    sku = None
    resto = cola
    if m:
        sku, resto = m.group(1), m.group(2)
    # El EAN va al final. Segun la categoria viene separado por `---` o por un
    # solo `-`: `...---7793008018124.html` y `...-7798181510113.html`.
    # Se exige que sean 12-14 digitos pegados al final, si no cualquier numero
    # del medio (un peso, un tamano) se toma como EAN.
    ean_cola = None
    m2 = re.search(r"[-]+(\d{12,14})$", resto)
    if m2:
        ean_cola, resto = m2.group(1), resto[:m2.start()]
    # Sin el EAN, los guiones simples son espacios.
    nombre = re.sub(r"-+", " ", resto).strip()
    nombre = re.sub(r"\s+", " ", nombre)
    return nombre, sku, ean_cola


CASOS = [
    ("https://atomoconviene.com/atomo-ecommerce/afeitadoras/5789-maquina-afeitar-venus-intima-esp-area-1-unid-7500435204026.html",
     "5789", "7500435204026"),
    ("https://atomoconviene.com/atomo-ecommerce/budines/15973-budin-celiac-smams-marmolado-250-grs-7798181510113.html",
     "15973", "7798181510113"),
    ("https://atomoconviene.com/atomo-ecommerce/pan-dulce/85388-pan-dulce-don-satur-con-frutas-400-grs-7795735601013.html",
     "85388", "7795735601013"),
    ("https://atomoconviene.com/atomo-ecommerce/pan-dulce/85413-pan-dulce-don-satur-c-chips-choc-400-grs-7795735601006.html",
     "85413", "7795735601006"),
    # Los que hay de verdad en la base
    ("https://atomoconviene.com/atomo-ecommerce/solares-y-post-solares/61316-bronceador-vn-crema-sapolan-200-ml---7793008018124.html",
     "61316", "7793008018124"),
    ("https://atomoconviene.com/atomo-ecommerce/espumantes/12864-vino-espum--san-telmo-extra-dulce-750-cc---7791250003301.html",
     "12864", "7791250003301"),
]

print(f"{'nombre':<44} {'sku':>7} {'ean del link':>15}  ok")
print("-" * 82)
for link, sku_esp, ean_esp in CASOS:
    nombre, sku, ean = nombre_desde_link_atomo(link)
    ok = "OK" if (sku == sku_esp and ean == ean_esp) else "MAL"
    print(f"{nombre[:44]:<44} {sku or '-':>7} {ean or '-':>15}  {ok}")
