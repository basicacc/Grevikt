import asyncio
import struct
import httpx

SMB_RELAY_PORT = 4455

_http = None


async def _handle_smb_client(reader: asyncio.StreamReader,
                              writer: asyncio.StreamWriter,
                              http_port: int):
    global _http
    addr = writer.get_extra_info("peername", ("?", 0))[0]
    print(f"[smb] connection from {addr}")

    if _http is None:
        from .http_utils import internal_client
        _http = internal_client()

    try:
        while True:
            len_hdr = await asyncio.wait_for(reader.readexactly(4), timeout=30)
            msg_len = struct.unpack("!I", len_hdr)[0]
            if msg_len <= 0 or msg_len > 10 * 1024 * 1024:
                break

            data = await asyncio.wait_for(reader.readexactly(msg_len), timeout=30)
            text = data.decode("utf-8", errors="replace")
            parts = text.split("\n", 2)
            path = parts[0] if parts else "/"
            hdrs_str = parts[1] if len(parts) > 1 else ""
            body = parts[2].encode("utf-8") if len(parts) > 2 else b""

            headers = {}

            headers.setdefault("X-Via", "smb")
            if hdrs_str:
                for line in hdrs_str.split("\r\n"):
                    if ":" in line:
                        k, v = line.split(":", 1)
                        headers[k.strip()] = v.strip()

            try:
                if body:
                    resp = await _http.post(path, content=body, headers=headers)
                else:
                    resp = await _http.get(path, headers=headers)
                resp_data = resp.content
            except Exception:
                resp_data = b""

            resp_hdr = struct.pack("!I", len(resp_data))
            writer.write(resp_hdr + resp_data)
            await writer.drain()

    except (asyncio.TimeoutError, asyncio.IncompleteReadError, ConnectionResetError):
        pass
    except Exception as e:
        print(f"[smb] error from {addr}: {e}")
    finally:
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass


async def start_smb_listener(port: int = SMB_RELAY_PORT, http_port: int = 8443):
    server = await asyncio.start_server(
        lambda r, w: _handle_smb_client(r, w, http_port),
        "0.0.0.0", port,
    )
    print(f"[+] SMB relay listener on :{port}")
    async with server:
        await server.serve_forever()
