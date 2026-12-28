"""Guardar/leer secretos locales con Windows Credential Manager.

El secreto queda cifrado por Windows y atado al usuario. No se imprime el valor.
CLI:
    python utils\\credential_store.py set upcitemdb
    python utils\\credential_store.py status upcitemdb
    python utils\\credential_store.py delete upcitemdb

Target: MarketMax:<servicio> (credencial generica, persistencia local).
En plataformas no Windows devuelve None / falla con mensaje claro.
"""
from __future__ import annotations

import argparse
import ctypes
import os
import sys
from ctypes import wintypes

PREFIX = "MarketMax:"
CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2


def target_for(servicio: str) -> str:
    return PREFIX + str(servicio or "").strip().lower()


if os.name == "nt":
    class _CREDENTIAL(ctypes.Structure):
        _fields_ = [
            ("Flags", wintypes.DWORD),
            ("Type", wintypes.DWORD),
            ("TargetName", wintypes.LPWSTR),
            ("Comment", wintypes.LPWSTR),
            ("LastWritten", wintypes.FILETIME),
            ("CredentialBlobSize", wintypes.DWORD),
            ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
            ("Persist", wintypes.DWORD),
            ("AttributeCount", wintypes.DWORD),
            ("Attributes", ctypes.c_void_p),
            ("TargetAlias", wintypes.LPWSTR),
            ("UserName", wintypes.LPWSTR),
        ]

    _adv = ctypes.WinDLL("advapi32", use_last_error=True)
    _adv.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                               ctypes.POINTER(ctypes.POINTER(_CREDENTIAL))]
    _adv.CredReadW.restype = wintypes.BOOL
    _adv.CredWriteW.argtypes = [ctypes.POINTER(_CREDENTIAL), wintypes.DWORD]
    _adv.CredWriteW.restype = wintypes.BOOL
    _adv.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    _adv.CredDeleteW.restype = wintypes.BOOL
    _adv.CredFree.argtypes = [ctypes.c_void_p]
    _adv.CredFree.restype = None
    ERROR_NOT_FOUND = 1168


def read_secret(servicio: str) -> str | None:
    if os.name != "nt":
        return None
    target = target_for(servicio)
    ptr = ctypes.POINTER(_CREDENTIAL)()
    if not _adv.CredReadW(target, CRED_TYPE_GENERIC, 0, ctypes.byref(ptr)):
        err = ctypes.get_last_error()
        if err == ERROR_NOT_FOUND:
            return None
        raise OSError(err, ctypes.FormatError(err))
    try:
        c = ptr.contents
        n = int(c.CredentialBlobSize)
        if n <= 0:
            return ""
        raw = ctypes.string_at(c.CredentialBlob, n)
        return raw.decode("utf-16-le", errors="replace")
    finally:
        _adv.CredFree(ptr)


def write_secret(servicio: str, secreto: str) -> None:
    if os.name != "nt":
        raise RuntimeError("Windows Credential Manager solo existe en Windows")
    target = target_for(servicio)
    blob = (secreto or "").encode("utf-16-le")
    buf = ctypes.create_string_buffer(blob, len(blob))
    cred = _CREDENTIAL()
    cred.Type = CRED_TYPE_GENERIC
    cred.TargetName = target
    cred.UserName = "MarketMax"
    cred.CredentialBlobSize = len(blob)
    cred.CredentialBlob = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte))
    cred.Persist = CRED_PERSIST_LOCAL_MACHINE
    if not _adv.CredWriteW(ctypes.byref(cred), 0):
        err = ctypes.get_last_error()
        raise OSError(err, ctypes.FormatError(err))


def delete_secret(servicio: str) -> bool:
    if os.name != "nt":
        return False
    if not _adv.CredDeleteW(target_for(servicio), CRED_TYPE_GENERIC, 0):
        err = ctypes.get_last_error()
        if err == ERROR_NOT_FOUND:
            return False
        raise OSError(err, ctypes.FormatError(err))
    return True


def main() -> int:
    import getpass
    ap = argparse.ArgumentParser()
    ap.add_argument("accion", choices=["set", "status", "delete"])
    ap.add_argument("servicio", nargs="?", default="upcitemdb")
    a = ap.parse_args()
    if a.accion == "set":
        if os.name != "nt":
            print("solo Windows", file=sys.stderr)
            return 2
        valor = getpass.getpass("Key (no se muestra): ").strip()
        if not valor:
            print("vacia: no se guarda", file=sys.stderr)
            return 2
        write_secret(a.servicio, valor)
        print(f"guardada en Windows Credential Manager: {target_for(a.servicio)}")
    elif a.accion == "status":
        try:
            v = read_secret(a.servicio)
            print(("no configurada" if not v else
                   f"configurada: {target_for(a.servicio)} ({len(v)} caracteres)"))
        except Exception as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
    else:
        try:
            ok = delete_secret(a.servicio)
            print("borrada" if ok else "no existia")
        except Exception as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
