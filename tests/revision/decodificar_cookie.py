import base64
import json

seg = ("eyJjYW1wYWlnbnMiOm51bGwsImNoYW5uZWwiOiIxIiwicHJpY2VUYWJsZXMiOm51bGwsInJlZ2lv"
       "bklkIjoiVTFjalkyRnljbVZtYjNWeVlYSXdNRFU1TzJOaGNuSmxabTkxY21GeU1EZzVPUT09IiwidXRt"
       "X2NhbXBhaWduIjpudWxsLCJ1dG1fc291cmNlIjpudWxsLCJ1dG1pX2NhbXBhaWduIjpudWxsLCJj"
       "dXJyZW5jeUNvZGUiOiJBUlMiLCJjdXJyZW5jeVN5bWJvbCI6IiQiLCJjb3VudHJ5Q29kZSI6IkFS"
       "RyIsImN1bHR1cmVJbmZvIjoiZXMtQVIiLCJhZG1pbl9jdWx0dXJlSW5mbyI6ImVzLUFSIiwiY2hh"
       "bm5lbFByaXZhY3kiOiJwdWJsaWMiLCJmYWNldHMiOiJkZWxpdmVyeVpvbmVzSGFzaD05NTBkMTA4"
       "NDk3MmM5NDMwMDE2ODc0MGQ4NjM1NDcwOTtwaWNrdXBQb2ludHNIYXNoPTMyOTljZTUzOWRhNzYx"
       "MWRmNTU5MDU1MDAzZWIyOGQ2O2NvdW50cnk9QVJHO2Nvb3JkaW5hdGVzPS02OC44NDc0NzcyLCAt"
       "MzIuOTIyNDcwNTsifQ")


def b64(s):
    return base64.b64decode(s + "=" * (-len(s) % 4))


d = json.loads(b64(seg))
print("channel  :", d.get("channel"))
print("facets   :", d.get("facets"))
rid = d.get("regionId")
print("regionId :", rid)
try:
    print("  decodificado:", b64(rid).decode())
except Exception as e:  # noqa: BLE001
    print("  no decodifica:", e)
