"""Encryption at rest for exfil files.

Files land on disk under ``EXFIL_DIR`` (often a mounted drive). A stolen disk or
a shared host must not give up the loot, so each file is written as
``magic || nonce || AES-GCM ciphertext``. Readers go through this module, which
decrypts when the magic is present and returns the bytes unchanged otherwise —
existing plaintext files keep working.

Key: 32 random bytes at ``data/exfil.key`` (mode 0600), made on first use, or
the value of ``GREVIKT_EXFIL_KEY`` (64 hex characters) when it is set.

Turn it off with ``GREVIKT_EXFIL_ENC=off``. Files written while it is off stay
readable, because the magic check comes first.
"""

from __future__ import annotations

import os
import secrets
from pathlib import Path

MAGIC = b"GRVKENC1"
_NONCE = 12
_KEY_CACHE: bytes | None = None


def _root() -> Path:
    return Path(__file__).resolve().parent.parent


def key_path() -> Path:
    return _root() / "data" / "exfil.key"


def enabled() -> bool:
    return os.environ.get("GREVIKT_EXFIL_ENC", "on").strip().lower() not in ("off", "0", "false", "no")


def _load_key() -> bytes:
    global _KEY_CACHE
    if _KEY_CACHE:
        return _KEY_CACHE
    env = os.environ.get("GREVIKT_EXFIL_KEY", "").strip()
    if env:
        raw = bytes.fromhex(env) if len(env) == 64 else None
        if raw is None:
            raise RuntimeError("GREVIKT_EXFIL_KEY must be 64 hex characters")
        _KEY_CACHE = raw
        return raw
    kp = key_path()
    if kp.exists():
        raw = kp.read_bytes()
        if len(raw) != 32:
            raise RuntimeError(f"{kp} is not a 32-byte key")
        _KEY_CACHE = raw
        return raw
    kp.parent.mkdir(parents=True, exist_ok=True)
    raw = secrets.token_bytes(32)
    fd = os.open(kp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(raw)
    _KEY_CACHE = raw
    return raw


def reset_key_cache() -> None:
    """For tests: forget the cached key."""
    global _KEY_CACHE
    _KEY_CACHE = None


def encrypt_bytes(data: bytes) -> bytes:
    if not enabled() or data.startswith(MAGIC):
        return data
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    nonce = secrets.token_bytes(_NONCE)
    ct = AESGCM(_load_key()).encrypt(nonce, data, MAGIC)
    return MAGIC + nonce + ct


def decrypt_bytes(blob: bytes) -> bytes:
    if not blob.startswith(MAGIC):
        return blob
    body = blob[len(MAGIC):]
    if len(body) <= _NONCE:
        raise ValueError("exfil blob is truncated")
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    return AESGCM(_load_key()).decrypt(body[:_NONCE], body[_NONCE:], MAGIC)


def is_encrypted(path: Path) -> bool:
    try:
        with open(path, "rb") as fh:
            return fh.read(len(MAGIC)) == MAGIC
    except OSError:
        return False


def read_exfil_bytes(path: Path) -> bytes:
    """Bytes of an exfil file, decrypted when it was written encrypted."""
    blob = Path(path).read_bytes()
    return decrypt_bytes(blob)


def write_exfil_bytes(path: Path, data: bytes) -> Path:
    """Write an exfil file, encrypted unless encryption is off."""
    Path(path).write_bytes(encrypt_bytes(data))
    return Path(path)


def encrypt_in_place(path: Path) -> Path:
    """Encrypt a file that is still plaintext on disk (after compression)."""
    p = Path(path)
    if not enabled() or is_encrypted(p):
        return p
    write_exfil_bytes(p, p.read_bytes())
    return p
