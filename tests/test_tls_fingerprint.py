"""JA4S maths on a synthetic ServerHello — no network needed."""

import hashlib
import struct

from backend import tls_fingerprint as tf


def _ext(kind, body):
    return struct.pack("!HH", kind, len(body)) + body


def _server_hello_exts(exts, cipher=0x1301, version=0x0303, sid=b"\x00" * 32):
    body = (
        struct.pack("!H", version)
        + b"\x11" * 32
        + bytes([len(sid)]) + sid
        + struct.pack("!H", cipher)
        + b"\x00"                                   # compression: null
    )
    blob = b"".join(_ext(k, v) for k, v in exts)
    body += struct.pack("!H", len(blob)) + blob
    return b"\x02" + len(body).to_bytes(3, "big") + body


def test_tls13_hello_with_supported_versions():
    hs = _server_hello_exts([
        (0x002B, struct.pack("!H", 0x0304)),         # supported_versions -> 1.3
        (0x0033, b"\x00\x1d\x00\x02\x00\x00"),       # key_share
        (0x0A0A, b""),                               # GREASE, must be dropped
    ])
    parsed = tf.parse_server_hello(hs)
    assert parsed["version"] == 0x0304
    assert parsed["cipher"] == 0x1301
    assert parsed["extensions"] == [0x002B, 0x0033]

    out = tf.ja4s(parsed)
    digest = hashlib.sha256(b"002b,0033").hexdigest()[:12]
    assert out["ja4s"] == f"t130200_1301_{digest}"
    assert out["parts"]["protocol_version_extcount_alpn"] == "t130200"


def test_version_falls_back_to_legacy_version():
    hs = _server_hello_exts([(0x0033, b"")], cipher=0xC02F, version=0x0303)
    parsed = tf.parse_server_hello(hs)
    assert parsed["version"] == 0x0303
    assert tf.ja4s(parsed)["ja4s"].startswith("t120100_c02f_")


def test_alpn_in_server_hello_is_used():
    hs = _server_hello_exts([
        (0x002B, struct.pack("!H", 0x0303)),
        (0x0010, b"\x00\x03\x02h2"),                 # ALPN: h2
    ])
    out = tf.ja4s(tf.parse_server_hello(hs))
    # protocol + version + extension count + ALPN = 7 characters
    assert out["parts"]["protocol_version_extcount_alpn"] == "t1202h2"


def test_long_alpn_keeps_first_and_last_character():
    hs = _server_hello_exts([(0x0010, b"\x00\x09\x08http/1.1")])
    out = tf.ja4s(tf.parse_server_hello(hs))
    assert out["parts"]["protocol_version_extcount_alpn"].endswith("h1")


def test_no_extensions_gives_zero_hash():
    hs = _server_hello_exts([])
    out = tf.ja4s(tf.parse_server_hello(hs))
    assert out["ja4s"] == "t120000_1301_000000000000"


def test_rejects_non_server_hello():
    try:
        tf.parse_server_hello(b"\x01\x00\x00\x02\x00\x00")
    except ValueError as e:
        assert "not a ServerHello" in str(e)
    else:
        raise AssertionError("expected ValueError")
