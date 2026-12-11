import os
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(r"D:\Escritorio\MARKETMAX")
sys.path.insert(0, str(BASE / "utils"))
import enviar_telegram as T


def leer_config():
    c = {}
    for linea in (BASE / "config.txt").read_text(encoding="utf-8").splitlines():
        if "=" in linea and not linea.startswith("#"):
            k, v = linea.split("=", 1)
            c[k.strip()] = v.strip()
    return c


cfg = leer_config()
TOKEN = cfg["TELEGRAM_TOKEN"]
CHAT = cfg["TELEGRAM_CHAT_ID"]

# 1. getMe: el bot responde?
import json
import urllib.request

req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/getMe")
try:
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    print("getMe:", d.get("ok"), "->", d.get("result", {}).get("username"))
except Exception as e:
    print("getMe FALLO:", T.ocultar(e, TOKEN))

req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/getChat?chat_id={CHAT}")
try:
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    res = d.get("result", {})
    print("getChat:", d.get("ok"), "->", res.get("title") or res.get("username"),
          "| tipo:", res.get("type"))
except Exception as e:
    print("getChat FALLO:", T.ocultar(e, TOKEN))
