import asyncio

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


class XorStream:
    def __init__(self, key: bytes):
        self.key = key
        self.key_len = len(key)
        self.recv_pos = 0
        self.send_pos = 0

    def decrypt(self, data: bytes) -> bytes:
        out = bytearray(data)
        for i in range(len(out)):
            out[i] ^= self.key[self.recv_pos % self.key_len]
            self.recv_pos += 1
        return bytes(out)

    def encrypt(self, data: bytes) -> bytes:
        out = bytearray(data)
        for i in range(len(out)):
            out[i] ^= self.key[self.send_pos % self.key_len]
            self.send_pos += 1
        return bytes(out)


class AesCtrStream:
    def __init__(self, key: bytes, nonce_recv: bytes, nonce_send: bytes):
        self._decryptor = Cipher(algorithms.AES(key), modes.CTR(nonce_recv)).decryptor()
        self._encryptor = Cipher(algorithms.AES(key), modes.CTR(nonce_send)).encryptor()

    def decrypt(self, data: bytes) -> bytes:
        return self._decryptor.update(data)

    def encrypt(self, data: bytes) -> bytes:
        return self._encryptor.update(data)


class XorReader:
    def __init__(self, reader: asyncio.StreamReader, xor):
        self._reader = reader
        self._xor = xor

    async def readexactly(self, n: int) -> bytes:
        data = await self._reader.readexactly(n)
        return self._xor.decrypt(data)

    async def read(self, n: int) -> bytes:
        data = await self._reader.read(n)
        return self._xor.decrypt(data) if data else data

    def at_eof(self):
        return self._reader.at_eof()


class XorWriter:
    def __init__(self, writer: asyncio.StreamWriter, xor):
        self._writer = writer
        self._xor = xor

    def write(self, data: bytes):
        self._writer.write(self._xor.encrypt(data))

    async def drain(self):
        await self._writer.drain()

    def close(self):
        self._writer.close()

    async def wait_closed(self):
        await self._writer.wait_closed()

    def get_extra_info(self, *args, **kwargs):
        return self._writer.get_extra_info(*args, **kwargs)

    @property
    def transport(self):
        return self._writer.transport

    def is_closing(self) -> bool:
        return self._writer.is_closing()
