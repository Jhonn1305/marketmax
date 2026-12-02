"""Sonda JUMBO: frontera exacta del tope de _from (entre 2039 y 2990)."""
import base64
import json
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
S = "https://www.jumbo.com.ar/api/catalog_system/pub/products/search"
ses = json.loads((BASE / "JUMBO" / "jumbo_session.json").read_text(encoding="utf-8"))
vtex = next(c["value"] for c in ses["cookies"] if c["name"] == "vtex_session")
seg = base64.b64encode(json.dumps({
    "channel": "32", "regionId": "U1cjanVtYm9hcmdlbnRpbmFqNTIyMm1lbmRvemE=",
    "currencyCode": "ARS", "countryCode": "ARG"}).encode()).decode()
H = {"User-Agent": "Mozilla/5.0", "Cookie": f"vtex_session={vtex}; vtex_segment={seg}"}


def pedir(desde):
    qs = "&".join("fq=" + urllib.parse.quote(f, safe=":[]") for f in ["P:[1 TO 99999999]", "C:1"])
    url = f"{S}?{qs}&sc=32&_from={desde}&_to={desde + 49}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=60) as r:
            r.read()
            return r.status
    except Exception as e:
        return getattr(e, "code", type(e).__name__)


if __name__ == "__main__":
    lo, hi = 2040, 2990
    # primero confirmar los extremos
    print(f"  _from={lo} -> {pedir(lo)}")
    print(f"  _from={hi} -> {pedir(hi)}")
    while hi - lo > 50:
        mid = lo + (hi - lo) // 2
        mid -= mid % 50
        st = pedir(mid)
        print(f"  _from={mid:<5} -> {st}")
        if st == 200:
            lo = mid
        else:
            hi = mid
    print(f"\nTOPE: ultimo _from que responde = {lo}; primero que falla = {hi}")
    print(f"Verificacion: _from={lo} -> {pedir(lo)}, _from={hi} -> {pedir(hi)}")
