"""decode_segment.py — extrae regionId y sellers de la cookie vtex_segment."""
import base64
import json
from urllib.parse import unquote

# PEGÁ ACÁ EL VALOR COMPLETO DE LA COOKIE (entre las comillas)
COOKIE = "eyJjYW1wYWlnbnMiOm51bGwsImNoYW5uZWwiOiIzNCIsInByaWNlVGFibGVzIjpudWxsLCJyZWdpb25JZCI6IlUxY2phblZ0WW05aGNtZGxiblJwYm1GMk1UY3hjMkZ5YldsbGJuUnZlV0ZzWlc0PSIsInV0bV9jYW1wYWlnbiI6bnVsbCwidXRtX3NvdXJjZSI6bnVsbCwidXRtaV9jYW1wYWlnbiI6bnVsbCwiY3VycmVuY3lDb2RlIjoiQVJTIiwiY3VycmVuY3lTeW1ib2wiOiIkIiwiY291bnRyeUNvZGUiOiJBUkciLCJjdWx0dXJlSW5mbyI6ImVzLUFSIiwiYWRtaW5fY3VsdHVyZUluZm8iOiJlcy1BUiIsImNoYW5uZWxQcml2YWN5IjoicHVibGljIn0"

def decode_segment(raw):
    # Las cookies de VTEX a veces vienen URL-encoded
    raw = unquote(raw)
    
    # Formato JWT (3 partes separadas por puntos)
    if raw.count(".") == 2:
        payload = raw.split(".")[1]
        # Completar padding de Base64
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload))
    
    # Formato JSON en Base64 directo
    raw += "=" * (-len(raw) % 4)
    return json.loads(base64.urlsafe_b64decode(raw))

try:
    data = decode_segment(COOKIE)
    print("=== Datos del Segmento ===")
    print(json.dumps(data, indent=2, ensure_ascii=False))
    
    region_id = data.get("regionId")
    channel = data.get("channel")
    sellers = data.get("sellers", [])
    
    print(f"\n✅ regionId:      {region_id}")
    print(f"✅ salesChannel:  {channel}")
    print(f"✅ sellers:       {[s.get('id') for s in sellers]}")
except Exception as e:
    print(f"❌ Error decodificando: {e}")
    print("Asegurate de haber copiado el valor completo sin cortar.")