"""Stage download protocol ("GS2") used by the staged dropper.

One stage is served in two pieces:

* a 40-byte header, fetched with ``GET /st/<token>?h=1``
* the ChaCha20-Poly1305 ciphertext, fetched in chunks with
  ``GET /st/<token>?o=<offset>&l=<length>``

The header is::

    0..3    magic  b"GS2\\x00"
    4..7    total ciphertext length, big-endian u32
    8..11   chunk hint, big-endian u32
    12..23  nonce (12 bytes)
    24..39  Poly1305 tag (16 bytes)

The AEAD associated data is ``header[0:12]``. The tag therefore covers the
stage length and the chunk hint, so a server that changes either one makes
the dropper drop the stage instead of mapping a broken image.

The loader verifies the tag before it decrypts, and it never maps a stage
whose byte count differs from the authenticated length. A broken transfer is
resumed from the last good offset; if all endpoints fail, nothing runs.
"""

import struct

from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

MAGIC = b"GS2\x00"
HEADER_LEN = 40
AAD_LEN = 12
TAG_LEN = 16
DEFAULT_CHUNK = 16384
MAX_STAGE = 64 * 1024 * 1024


def seal(plaintext: bytes, key: bytes, nonce: bytes,
         chunk: int = DEFAULT_CHUNK) -> tuple[bytes, bytes]:
    """Return (header, ciphertext) for one stage."""
    if len(key) != 32:
        raise ValueError("key must be 32 bytes")
    if len(nonce) != 12:
        raise ValueError("nonce must be 12 bytes")
    if len(plaintext) > MAX_STAGE:
        raise ValueError("stage too large")
    head = MAGIC + struct.pack(">II", len(plaintext), int(chunk))
    blob = ChaCha20Poly1305(key).encrypt(nonce, plaintext, head)
    ct, tag = blob[:-TAG_LEN], blob[-TAG_LEN:]
    return head + nonce + tag, ct


def parse_header(header: bytes) -> dict | None:
    """Parse a 40-byte header. Returns None when it is not a GS2 header."""
    if len(header) != HEADER_LEN or header[:4] != MAGIC:
        return None
    total, chunk = struct.unpack(">II", header[4:12])
    return {
        "total": total,
        "chunk": chunk,
        "nonce": header[12:24],
        "tag": header[24:40],
    }


def open_sealed(header: bytes, key: bytes, ct: bytes) -> bytes | None:
    """Verify and decrypt a stage. Returns None on any mismatch."""
    meta = parse_header(header)
    if meta is None or len(ct) != meta["total"]:
        return None
    blob = ct + meta["tag"]
    try:
        return ChaCha20Poly1305(key).decrypt(meta["nonce"], blob, header[:AAD_LEN])
    except Exception:
        return None
