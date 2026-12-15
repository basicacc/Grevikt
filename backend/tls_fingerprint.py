"""Self-fingerprint of a TLS listener.

A scanner sees a listener by three things: the ServerHello it gets back, the
certificate, and the negotiated parameters. This module connects to a listener,
captures the real ServerHello bytes, and reports what the scanner would see,
including the JA4S hash.

The ClientHello comes from OpenSSL itself (`ssl.MemoryBIO`), so it is always
well formed. The bytes the server sends back are copied before they go into
OpenSSL, which gives the exact ServerHello that any client would receive.

JA4S is ``t<version><extension count><alpn>_<cipher>_<extension hash>``:

- version: the selected version from the ``supported_versions`` extension, else
  the ServerHello ``legacy_version``; 13 = TLS 1.3, 12 = TLS 1.2, ...
- extension count: two digits, capped at 99
- alpn: first and last character of the selected ALPN (``00`` when none)
- cipher: the one cipher suite the server picked, 4 lowercase hex digits
- extension hash: first 12 hex digits of SHA-256 over the comma-joined extension
  hex codes in wire order (GREASE values removed, list not sorted)

Example shape: ``t130300_h2_c02b_8daaf6152771``.
"""

from __future__ import annotations

import hashlib
import socket
import ssl
import struct
import time

GREASE = {
    0x0a0a, 0x1a1a, 0x2a2a, 0x3a3a, 0x4a4a, 0x5a5a, 0x6a6a, 0x7a7a,
    0x8a8a, 0x9a9a, 0xaaaa, 0xbaba, 0xcaca, 0xdada, 0xeaea, 0xfafa,
}

VERSION_MAP = {
    0x0304: "13", 0x0303: "12", 0x0302: "11", 0x0301: "10",
    0x0300: "s3", 0x0002: "s2", 0xfefc: "13", 0xfefd: "12", 0xfeff: "10",
}

VERSION_NAME = {
    0x0304: "TLS 1.3", 0x0303: "TLS 1.2", 0x0302: "TLS 1.1",
    0x0301: "TLS 1.0", 0x0300: "SSL 3.0",
}


def _is_ip(host: str) -> bool:
    for fam in (socket.AF_INET, socket.AF_INET6):
        try:
            socket.inet_pton(fam, host)
            return True
        except OSError:
            continue
    return False


def _handshake_bytes(records: bytes) -> bytes:
    """Pull the handshake messages out of the TLS records collected so far."""
    out = b""
    i = 0
    while i + 5 <= len(records):
        ctype = records[i]
        length = int.from_bytes(records[i + 3:i + 5], "big")
        body = records[i + 5:i + 5 + length]
        if len(body) < length:
            break
        if ctype == 0x16:
            out += body
        i += 5 + length
    return out


def parse_server_hello(hs: bytes) -> dict:
    """Parse a ServerHello handshake message (type 0x02) or HelloRetryRequest."""
    if not hs or hs[0] != 0x02:
        raise ValueError("not a ServerHello (handshake type %s)" % (hs[0] if hs else None))
    body = hs[4:]
    legacy_version = struct.unpack("!H", body[0:2])[0]
    p = 2 + 32                                   # legacy_version + random
    sid_len = body[p]
    p += 1 + sid_len
    cipher = struct.unpack("!H", body[p:p + 2])[0]
    p += 2
    comp_len = body[p]
    p += 1 + comp_len
    exts: list[int] = []
    selected_version = None
    alpn = None
    if p + 2 <= len(body):
        ext_total = struct.unpack("!H", body[p:p + 2])[0]
        p += 2
        end = min(p + ext_total, len(body))
        while p + 4 <= end:
            etype, elen = struct.unpack("!HH", body[p:p + 4])
            p += 4
            edata = body[p:p + elen]
            p += elen
            if etype not in GREASE:
                exts.append(etype)
            if etype == 0x002B and len(edata) >= 2:          # supported_versions
                selected_version = struct.unpack("!H", edata[0:2])[0]
            elif etype == 0x0010 and len(edata) >= 3:        # ALPN
                alen = edata[2]
                alpn = edata[3:3 + alen].decode("latin-1", "replace")
    return {
        "legacy_version": legacy_version,
        "version": selected_version or legacy_version,
        "cipher": cipher,
        "extensions": exts,
        "alpn": alpn,
    }


def ja4s(parsed: dict) -> dict:
    version = VERSION_MAP.get(parsed["version"], "00")
    exts = parsed["extensions"]
    count = len(exts)
    ext_hex = [f"{e:04x}" for e in exts]
    digest = hashlib.sha256(",".join(ext_hex).encode()).hexdigest()[:12] if ext_hex else "0" * 12
    alpn = parsed.get("alpn") or ""
    if not alpn:
        alpn_code = "00"
    elif len(alpn) > 2:
        alpn_code = f"{alpn[0]}{alpn[-1]}"
    elif len(alpn) == 1:
        alpn_code = alpn + alpn
    else:
        alpn_code = alpn if all(ord(c) < 128 for c in alpn) else "99"
    a = f"t{version}{min(count, 99):02d}{alpn_code}"
    return {
        "ja4s": f"{a}_{parsed['cipher']:04x}_{digest}",
        "parts": {
            "protocol_version_extcount_alpn": a,
            "cipher": f"{parsed['cipher']:04x}",
            "extensions": ",".join(ext_hex),
            "extension_hash": digest,
        },
    }


def _handshake(host: str, port: int, timeout: float) -> tuple[ssl.SSLObject, bytes]:
    """Handshake with OpenSSL's client and keep the raw bytes the server sent."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    # Ask for ALPN: a server that speaks HTTP will choose one, and the choice
    # is part of the fingerprint.
    ctx.set_alpn_protocols(["h2", "http/1.1"])
    incoming = ssl.MemoryBIO()
    outgoing = ssl.MemoryBIO()
    obj = ctx.wrap_bio(incoming, outgoing, server_side=False,
                       server_hostname=None if _is_ip(host) else host)
    raw = b""
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        while True:
            try:
                obj.do_handshake()
                break
            except ssl.SSLWantReadError:
                pass
            data = outgoing.read()
            if data:
                sock.sendall(data)
            chunk = sock.recv(16384)
            if not chunk:
                raise ValueError("the server closed the connection during the handshake")
            raw += chunk
            incoming.write(chunk)
    return obj, raw


def fingerprint(host: str, port: int, timeout: float = 6.0) -> dict:
    """Connect, capture the ServerHello, and report what a scanner sees."""
    started = time.time()
    obj, raw = _handshake(host, port, timeout)
    hs = _handshake_bytes(raw)
    parsed = parse_server_hello(hs)
    out: dict = {
        "host": host,
        "port": port,
        "tls": True,
        "elapsed_ms": int((time.time() - started) * 1000),
        "version": VERSION_NAME.get(parsed["version"], f"0x{parsed['version']:04x}"),
        "cipher": f"0x{parsed['cipher']:04x}",
        "alpn": parsed["alpn"],
        "extensions": [f"0x{e:04x}" for e in parsed["extensions"]],
        "negotiated": {
            "version": obj.version(),
            "cipher": (obj.cipher() or [None])[0],
            "alpn": obj.selected_alpn_protocol(),
        },
    }
    out.update(ja4s(parsed))
    out["certificate"] = _certificate_summary(obj)
    return out


def _certificate_summary(obj: ssl.SSLObject) -> dict:
    der = obj.getpeercert(binary_form=True)
    if not der:
        return {"error": "no certificate"}
    info: dict = {"size": len(der)}
    try:
        from cryptography import x509
        cert = x509.load_der_x509_certificate(der)
        info.update({
            "subject": cert.subject.rfc4514_string(),
            "issuer": cert.issuer.rfc4514_string(),
            "not_before": cert.not_valid_before_utc.isoformat(),
            "not_after": cert.not_valid_after_utc.isoformat(),
            "serial": format(cert.serial_number, "x"),
            "public_key": type(cert.public_key()).__name__,
            "san": _san(cert),
        })
    except Exception as e:
        info["parse_error"] = str(e)
    return info


def _san(cert) -> list[str]:
    try:
        from cryptography import x509
        from cryptography.x509.oid import ExtensionOID
        ext = cert.extensions.get_extension_for_oid(ExtensionOID.SUBJECT_ALTERNATIVE_NAME)
        return ext.value.get_values_for_type(x509.DNSName)
    except Exception:
        return []
