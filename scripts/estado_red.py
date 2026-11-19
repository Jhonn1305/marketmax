"""estado_red.py — imprime los datos de red que necesitan los scripts de encendido.

Salida en formato CLAVE=valor, para que los .bat la puedan leer con `for /f`.
"""
import socket
import subprocess
from pathlib import Path


def ip_local():
    """IP de esta PC en la red (la del adaptador que sale a internet)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.1.1", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def mac_ethernet():
    """MAC del adaptador Ethernet (el del cable; WoL casi nunca anda por Wi-Fi)."""
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-NetAdapter -Name Ethernet).MacAddress"],
            capture_output=True, text=True, timeout=15,
        ).stdout.strip()
        return out.replace("-", ":").lower()
    except Exception:
        return ""


def ip_publica():
    """IP publica del hogar. Puede cambiar si el ISP no es fija."""
    import urllib.request
    try:
        with urllib.request.urlopen("https://api.ipify.org", timeout=10) as r:
            return r.read().decode().strip()
    except Exception:
        return "desconocida"


if __name__ == "__main__":
    print(f"IP_LOCAL={ip_local()}")
    print(f"MAC={mac_ethernet()}")
    print(f"IP_PUBLICA={ip_publica()}")
    print(f"GATEWAY=192.168.1.1")
