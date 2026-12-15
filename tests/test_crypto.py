"""Unit tests for transport ciphers, compile-time string encryption, and licensing."""

import base64
import json
import os
import time
import uuid

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

os.environ.setdefault("DATABASE_PATH", f"/tmp/grevikt_crypto_init_{uuid.uuid4().hex}.db")

from backend import license as lic  # noqa: E402
from backend.codegen.str_crypt import _gs_block, make_str_crypt_context  # noqa: E402
from backend.transport import AesCtrStream, XorStream  # noqa: E402


def test_xor_stream_roundtrip():
    key = os.urandom(32)
    tx = XorStream(key)
    rx = XorStream(key)

    chunks = [b"HELLO", b" world!", b"\x00\xff" * 40, b"tail"]
    cipher = [tx.encrypt(c) for c in chunks]
    plain = [rx.decrypt(c) for c in cipher]
    assert plain == chunks


def test_aes_ctr_stream_roundtrip():
    key = os.urandom(32)
    n_c2s = os.urandom(16)
    n_s2c = os.urandom(16)

    client = AesCtrStream(key, n_s2c, n_c2s)
    server = AesCtrStream(key, n_c2s, n_s2c)

    msg = b"<<<IDENT:10>>>\nagent-007\n<<<END>>>\n"
    wire = client.encrypt(msg)
    assert wire != msg
    assert server.decrypt(wire) == msg

    reply = b"whoami\n"
    assert client.decrypt(server.encrypt(reply)) == reply


def test_str_crypt_context_roundtrip():
    strings = {
        "c2_host": "cdn.example.invalid",
        "ua": "Mozilla/5.0 (compatible)",
        "empty": "",
    }
    ctx = make_str_crypt_context(strings)
    full_key = ctx.key_a + ctx.key_b
    assert len(full_key) == 32

    for name, expected in strings.items():
        ct = ctx.enc[name]
        nonce = ctx.nonce[name]
        ks = _gs_block(full_key, 0, nonce)
        dec = bytes(a ^ b for a, b in zip(ct, ks))
        assert dec.endswith(b"\x00")
        assert dec[:-1].decode("utf-8") == expected


def test_ed25519_license_sign_verify_and_tamper(tmp_path, monkeypatch):
    priv = Ed25519PrivateKey.generate()
    pub_hex = priv.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    ).hex()
    priv_path = tmp_path / "ed25519_private.pem"
    priv_path.write_bytes(
        priv.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )

    monkeypatch.setattr(lic, "LICENSE_PUBKEY_HEX", pub_hex)
    monkeypatch.setattr(lic, "_PRIVATE_KEY_PATH", priv_path)

    key = lic.generate_license(org="acme", tier="elite", days=30, seats=3)
    assert key and key.startswith("GREVIKT-")
    payload = lic.verify_license(key)
    assert payload is not None
    assert payload["org"] == "acme"
    assert payload["tier"] == "elite"
    assert payload["seats"] == 3

    # Tampered payload must fail signature verification
    body = key[8:]
    p_b64, s_b64 = body.split(".", 1)
    tampered_p = base64.urlsafe_b64encode(
        json.dumps({**payload, "tier": "owner"}).encode()
    ).rstrip(b"=").decode()
    assert lic.verify_license(f"GREVIKT-{tampered_p}.{s_b64}") is None

    # Expired key must be rejected
    expired = lic.generate_license(org="acme", tier="basic", days=-1, seats=1)
    assert expired is not None
    assert lic.verify_license(expired) is None
    assert time.time() > 0
