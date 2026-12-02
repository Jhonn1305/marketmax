"""Carrefour, paso 19: repetir el GraphQL por fuera del navegador.

La captura dice:
  POST /_v/private/graphql/v1?workspace=master&maxAge=long&appsEtag=remove
       &domain=store&locale=es-AR&__bindingId=...
  operationName=getAllPromotionsAndTaxes
  extensions.persistedQuery.sha256Hash=8e7064c7...
  sender=valtech.carrefourar-product-highlights@0.x

Si se puede repetir con urllib + el segmento, se tienen las 2492 promos sin
navegador. Eso es lo que define el scraper de promociones.

Ademas se prueba si existe una query que devuelva las promos CON skus.
"""
import base64
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "utils"))
from http_rapido import Sesion  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
AQUI = Path(__file__).resolve().parent
SESION = AQUI / "carrefour_sesion.json"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")
BINDING = "ecd0c46c-3b2a-4fe1-aae0-6080b7240f9b"


def segmento(region_id):
    return base64.b64encode(json.dumps({
        "channel": "1", "regionId": region_id, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()


def main():
    cookies = {c["name"]: c["value"]
               for c in json.loads(SESION.read_text(encoding="utf-8"))["cookies"]}
    H = {"User-Agent": UA, "Accept": "application/json",
         "Content-Type": "application/json",
         "Cookie": f"vtex_session={cookies['vtex_session']}; "
                   f"vtex_segment={segmento(REGION_MZ)}"}

    qs = ("?workspace=master&maxAge=long&appsEtag=remove&domain=store"
          f"&locale=es-AR&__bindingId={BINDING}")
    ruta = f"/_v/private/graphql/v1{qs}"

    capturado = json.loads((AQUI / "promos_tax_completo.json").read_text(encoding="utf-8"))
    cuerpo_original = json.loads(capturado["post"])

    def post(cuerpo, etiqueta, headers=H):
        req = urllib.request.Request(
            f"https://{HOST}{ruta}", data=json.dumps(cuerpo).encode(),
            headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                txt = r.read().decode("utf-8", "replace")
                return r.status, txt
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")
        except Exception as e:
            return None, f"{type(e).__name__}: {e}"

    print("=== 1. repetir la query capturada con urllib ===")
    st, txt = post(cuerpo_original, "original")
    print(f"  HTTP {st} {len(txt)} chars")
    if st == 200:
        try:
            d = json.loads(txt)
            nodo = (d.get("data") or {}).get("getAllPromotionsAndTaxes") or {}
            data = nodo.get("data") or []
            print(f"  promociones: {len(data)}")
            if data:
                print(f"  ejemplo: {json.dumps(data[0], ensure_ascii=False)[:200]}")
            # Distribucion de los nombres
            import collections
            tipos = collections.Counter()
            for p in data:
                n = (p.get("name") or "").lower()
                for clave in ("mi crf", "dto", "2do", "3x2", "2x1", "doble precio",
                              "%off", "sgc", "descuento"):
                    if clave in n:
                        tipos[clave] += 1
                        break
                else:
                    tipos["otro"] += 1
            print(f"  tipos por nombre: {dict(tipos.most_common())}")
        except ValueError:
            print(f"  no es JSON: {txt[:200]}")

    print("\n=== 2. sin el header de binding hash (persistedQuery) ===")
    alterado = dict(cuerpo_original)
    alterado["extensions"] = {"persistedQuery": {
        "version": 1, "sha256Hash": cuerpo_original["extensions"]["persistedQuery"]["sha256Hash"]}}
    st2, txt2 = post(alterado, "sin sender")
    print(f"  HTTP {st2} {len(txt2)} chars  {txt2[:120] if st2 != 200 else 'ok'}")

    print("\n=== 3. hay una query que traiga las promos con SKUs? ===")
    print("  se prueba una query cruda pidiendo campos que VTEX suele exponer")
    query = """
    query promotions($page: Int) {
      getAllPromotionsAndTaxes {
        data { idCalculatorConfiguration name }
      }
    }
    """
    st3, txt3 = post({"query": query, "variables": {"page": 1}}, "cruda")
    print(f"  HTTP {st3} {len(txt3)} chars  {txt3[:300]}")


if __name__ == "__main__":
    main()
