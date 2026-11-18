import json
import base64
import urllib.parse
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
CFG_FILE = BASE_DIR / "config.json"

def b64(s):
    s = urllib.parse.unquote(s)
    return base64.b64decode(s + "=" * (-len(s) % 4)).decode("utf-8", "replace")

state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))

# --- Diagnostico 1: cookies ---
print("=== COOKIES (nombre) ===")
for c in state.get("cookies", []):
    print(f"  {c['name']}")

# --- Diagnostico 2: localStorage (acá suele vivir el login) ---
print("\n=== LOCALSTORAGE ===")
for o in state.get("origins", []):
    for item in o.get("localStorage", []):
        v = item.get("value", "")
        print(f"  {item['name']} = {v[:60]}{'...' if len(v) > 60 else ''}")

# --- Extraer vtex_segment fresco ---
segment = next((c["value"] for c in state.get("cookies", []) if c["name"] == "vtex_segment"), None)
region_id = None
if segment:
    try:
        seg_json = json.loads(b64(segment))
        region_id = seg_json.get("regionId")
        print("\n=== vtex_segment decodificado ===")
        print(f"  campaigns = {seg_json.get('campaigns')}")
        print(f"  channel   = {seg_json.get('channel')}")
        print(f"  regionId  = {region_id}")
    except Exception as e:
        print(f"\n(no pude decodificar vtex_segment: {e})")

# --- Actualizar config.json ---
cfg = json.loads(CFG_FILE.read_text(encoding="utf-8"))
cambios = []
if segment and cfg.get("vea_segment_cookie") != segment:
    cfg["vea_segment_cookie"] = segment
    cambios.append("vea_segment_cookie")
if region_id and cfg.get("vea_regionId") != region_id:
    cfg["vea_regionId"] = region_id
    cambios.append("vea_regionId")
if cambios:
    CFG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nOK: config.json actualizado ({', '.join(cambios)})")
else:
    print("\nAVISO: config.json no cambio (valores iguales o no encontrados)")
