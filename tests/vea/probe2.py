import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
IS = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

def get_total(url, from_header=True):
    try:
        with urlopen(Request(url, headers=H), timeout=15) as r:
            if from_header:
                res = r.headers.get("resources")
                return res.split("/")[-1] if res else "?"
            d = json.loads(r.read())
            return d.get("recordsFiltered", "?")
    except Exception as e:
        return f"ERR {type(e).__name__}: {e}"

print("== catalog_system (header resources) ==", flush=True)
print(f"sin fq: {get_total(f'{CS}?_from=0&_to=0')}", flush=True)
print(f"fq=C:/9999/: {get_total(f'{CS}?fq=C:/9999/&_from=0&_to=0')}", flush=True)
print(f"sc=1 sin fq: {get_total(f'{CS}?_from=0&_to=0&sc=1')}", flush=True)

print("\n== ISearch (recordsFiltered) ==", flush=True)
def is_uf(**p):
    return get_total(f"{IS}?{urlencode(p)}", from_header=False)

print(f"query='': {is_uf(query='', count=1, page=1)}", flush=True)
print(f"selectedFacets cat-1=9999: {is_uf(query='', count=1, page=1, selectedFacets=json.dumps([{'key':'category-1','value':'9999'}]))}", flush=True)
print(f"selectedFacets cat-1=271: {is_uf(query='', count=1, page=1, selectedFacets=json.dumps([{'key':'category-1','value':'271'}]))}", flush=True)
print(f"fq=C:/9999/: {is_uf(query='', count=1, page=1, fq='C:/9999/')}", flush=True)
print(f"hideUnavailableItems=true: {is_uf(query='', count=1, page=1, hideUnavailableItems='true')}", flush=True)
print(f"hideUnavailableItems=false: {is_uf(query='', count=1, page=1, hideUnavailableItems='false')}", flush=True)