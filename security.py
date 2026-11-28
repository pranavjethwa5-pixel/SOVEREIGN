"""Local-only encrypted records. No network, no persistent service."""
import ctypes as c
from ctypes import wintypes as w
import json, os, tempfile
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes

MAGIC = b"PHMEDIA1"
class Blob(c.Structure):
    _fields_ = [("cbData", w.DWORD), ("pbData", c.POINTER(c.c_ubyte))]

def dpapi(data, protect):
    crypt = c.WinDLL("crypt32", use_last_error=True)
    kernel = c.WinDLL("kernel32", use_last_error=True)
    fn = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    fn.argtypes = [c.POINTER(Blob), w.LPCWSTR if protect else c.c_void_p, c.POINTER(Blob), c.c_void_p, c.c_void_p, w.DWORD, c.POINTER(Blob)]
    fn.restype = w.BOOL
    kernel.LocalFree.argtypes = [c.c_void_p]
    kernel.LocalFree.restype = c.c_void_p
    buffer = (c.c_ubyte * len(data)).from_buffer_copy(data)
    inp = Blob(len(data), buffer)
    out = Blob()
    if not fn(c.byref(inp), None, None, None, None, 1, c.byref(out)):
        raise c.WinError(c.get_last_error())
    try:
        return c.string_at(out.pbData, out.cbData)
    finally:
        kernel.LocalFree(c.cast(out.pbData, c.c_void_p))

def atomic_write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def self_test():
    a = AESGCM(bytes(32))
    if a.encrypt(bytes(12), b"", None).hex() != "530f8afbc74536b9a963b4f1c4cb738b":
        raise RuntimeError("AES-256-GCM known-answer failure")
    out = HKDF(algorithm=hashes.SHA256(), length=42,
        salt=bytes.fromhex("000102030405060708090a0b0c"),
        info=bytes.fromhex("f0f1f2f3f4f5f6f7f8f9")).derive(bytes.fromhex("0b"*22))
    if out.hex() != "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865":
        raise RuntimeError("HKDF RFC5869 known-answer failure")

class Vault:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.keyfile = self.root / "root.dpapi"
        self.path = self.root / "library.enc"
        if not self.keyfile.exists():
            if self.path.exists():
                raise RuntimeError("Encrypted library exists without key; refusing reset")
            atomic_write(self.keyfile, dpapi(os.urandom(32), True))
        root_key = dpapi(self.keyfile.read_bytes(), False)
        if len(root_key) != 32:
            raise ValueError("Invalid root key")
        self.cipher = AESGCM(HKDF(algorithm=hashes.SHA256(), length=32,
            salt=MAGIC, info=b"local-library-v1").derive(root_key))

    def load(self):
        if not self.path.exists():
            return {"version": 1, "items": [], "saved": []}
        raw = self.path.read_bytes()
        if len(raw) < 36 or not raw.startswith(MAGIC):
            raise ValueError("Invalid encrypted library")
        data = json.loads(self.cipher.decrypt(raw[8:20], raw[20:], MAGIC))
        if data.get("version") != 1 or not isinstance(data.get("items"), list) or not isinstance(data.get("saved"), list):
            raise ValueError("Invalid library schema")
        return data

    def save(self, data):
        nonce = os.urandom(12)
        plaintext = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        atomic_write(self.path, MAGIC + nonce + self.cipher.encrypt(nonce, plaintext, MAGIC))
