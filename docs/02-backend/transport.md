---
tags: [grevikt, backend]
---

# transport.py — Stream Encryption Wrappers

`backend/transport.py` provides thin wrappers around asyncio streams that transparently encrypt/decrypt data.

---

## XorStream

Simple XOR stream cipher. Key is repeated cyclically.

```python
class XorStream:
    def __init__(self, key: bytes): ...
    def decrypt(self, data: bytes) -> bytes: ...
    def encrypt(self, data: bytes) -> bytes: ...
```

Maintains separate byte position counters for send (`send_pos`) and receive (`recv_pos`) so full-duplex works correctly.

Used in older/fallback builds where no transport key is configured.

---

## AesCtrStream

AES-256-CTR stream cipher using separate nonces for each direction.

```python
class AesCtrStream:
    def __init__(self, key: bytes, nonce_recv: bytes, nonce_send: bytes): ...
    def decrypt(self, data: bytes) -> bytes: ...
    def encrypt(self, data: bytes) -> bytes: ...
```

- Uses `cryptography` library's `Cipher(algorithms.AES(key), modes.CTR(nonce))`.
- `nonce_recv` decrypts incoming data (implant→server direction).
- `nonce_send` encrypts outgoing data (server→implant direction).
- Nonces are exchanged at connection time: implant sends 32 bytes = 16-byte client-send nonce + 16-byte client-recv nonce.

---

## XorReader / XorWriter

Wrappers that make a `XorStream` or `AesCtrStream` look like `asyncio.StreamReader` / `asyncio.StreamWriter`.

```python
class XorReader:
    async def readexactly(self, n: int) -> bytes: ...
    async def read(self, n: int) -> bytes: ...
    def at_eof(self) -> bool: ...

class XorWriter:
    def write(self, data: bytes): ...
    async def drain(self): ...
    def close(self): ...
    async def wait_closed(self): ...
    def get_extra_info(self, *args, **kwargs): ...
    @property transport: ...
    def is_closing(self) -> bool: ...
```

After wrapping, the rest of the code (handlers, command dispatchers) works the same whether the connection is plaintext or encrypted.

---

## SEAL Protocol

SEAL (Secure Encrypted Authenticated Link) is the custom asymmetric key exchange used over HTTP transport:

1. Server generates RSA-2048 keypair at build time (`_generate_seal_keypair()` in compiler.py)
2. Implant encrypts a random 32-byte session key with the server's RSA public key (PKCS#1 v1.5 or OAEP)
3. Server decrypts with private key stored in `build_dir/.seal_privkey.pem`
4. Subsequent HTTP requests/responses are encrypted with the 32-byte session key (ChaCha20 or AES-CTR)

SEAL session keys are stored in `state.seal_session_keys[http_sid]`.

---

## Server Auth Challenge-Response

For TCP connections with a transport key:

1. Server reads a 32-byte challenge from the implant
2. Server signs the challenge with `PKCS1v15 + SHA256` using the build's sign private key
3. Server sends the signature back
4. Implant verifies the signature with the embedded public key

This prevents man-in-the-middle attacks. If verification fails, the implant refuses to connect. The sign key PEMs are stored in `tcp_sign_keys[fingerprint]`.

---

## Relay transports

HTTPS, WS, DNS, ICMP, SMB and dead drop share one path. The implant writes an
HTTP-shaped request, a relay unwraps it, and the C2 receives a normal
`POST /api/report`.

Every relay sends `X-Via` with its own name, so a session keeps its real
transport in the database. The app accepts `X-Via` and falls back to `https`.

### ICMP framing

The ICMP transport does not use newline separators. HTTP headers contain CRLF,
so a newline split would cut them.

An echo request carries this payload:

```
magic(4)  "GRVT"
total(4)  size of the whole payload, big endian
path_len(4)  header_len(4)
path  headers  body
```

- A request larger than 1400 bytes is split. The listener joins the parts by
  ICMP id until it has `total` bytes.
- The listener needs root, and it reads the socket through the event loop
  (`add_reader`). A non-blocking socket read inside a thread pool returns
  nothing.
- The reply is one echo reply packet: `magic(4) + response bytes`.
