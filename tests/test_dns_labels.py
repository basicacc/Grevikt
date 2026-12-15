"""DNS labels with camouflage (item #11).

A build can put a random, CDN-looking label in front of the payload. The
listener has to walk the labels until the base32 decodes to a path.
"""

import asyncio
import base64
import random
import struct
from types import SimpleNamespace

from backend import listeners_dns


class FakeClient:
    def __init__(self):
        self.calls = []

    async def post(self, path, content=None, headers=None):
        self.calls.append((path, content, headers))
        return SimpleNamespace(content=b'{"ok":true}')

    async def get(self, path, headers=None):
        self.calls.append((path, None, headers))
        return SimpleNamespace(content=b'{"ok":true}')


class FakeTransport:
    def __init__(self):
        self.sent = []

    def sendto(self, data, addr):
        self.sent.append((data, addr))


def _query(labels, zone, txid=0x1234):
    qname = ".".join(labels + zone.split("."))
    wire = b""
    for label in qname.split("."):
        wire += bytes([len(label)]) + label.encode()
    wire += b"\x00"
    return struct.pack("!HHHHHH", txid, 0x0100, 1, 0, 0, 0) + wire + struct.pack("!HH", 16, 1)


def _payload_labels(path="/api/report", headers="X-Tag: IDENT", body=b"lab"):
    raw = path.encode() + b"\n" + headers.encode() + b"\n" + body
    b32 = base64.b32encode(raw).decode().rstrip("=").lower()
    return [b32[i:i + 63] for i in range(0, len(b32), 63)]


def _run(labels, zone, monkeypatch):
    fake = FakeClient()
    monkeypatch.setattr(listeners_dns, "_http", fake)
    proto = listeners_dns.DnsProtocol(zone, 8000)
    proto.transport = FakeTransport()
    asyncio.run(proto._handle(_query(labels, zone), ("10.0.0.9", 5353)))
    return fake, proto


def test_camouflage_label_is_skipped(monkeypatch):
    labels = ["img1a2b3"] + _payload_labels()
    fake, proto = _run(labels, "cdn-look.example.net", monkeypatch)
    assert fake.calls, "the listener did not post anything"
    path, body, headers = fake.calls[0]
    assert path == "/api/report"
    assert body.strip() == b"lab"
    assert headers.get("X-Tag") == "IDENT"
    assert proto.transport.sent, "no answer was sent back"


def test_plain_labels_still_work(monkeypatch):
    fake, _ = _run(_payload_labels(), "c2.example.com", monkeypatch)
    assert fake.calls and fake.calls[0][0] == "/api/report"


def test_wrong_zone_is_ignored(monkeypatch):
    fake, _ = _run(_payload_labels(), "cdn-look.example.net", monkeypatch)
    other = listeners_dns.DnsProtocol("c2.example.com", 8000)
    other.transport = FakeTransport()
    asyncio.run(other._handle(_query(_payload_labels(), "cdn-look.example.net"),
                              ("10.0.0.9", 5353)))
    assert other.transport.sent == []


def test_random_label_each_time(monkeypatch):
    seen = set()
    for _ in range(5):
        labels = [f"media{random.randint(0, 0xfffff):05x}"] + _payload_labels()
        fake, _ = _run(labels, "cdn-look.example.net", monkeypatch)
        assert fake.calls, labels[0]
        seen.add(labels[0])
    assert len(seen) == 5
