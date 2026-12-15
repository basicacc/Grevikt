---
tags: [grevikt, backend]
---

# listeners.py + Alt Listeners

The listener layer handles all inbound implant connections. The main TCP listener is in `backend/listeners.py`. Alternate transport listeners live in their own files.

---

## lifespan(app) — Startup/Shutdown

`listeners.py` exports `lifespan` as a FastAPI lifespan context manager. On startup:

1. `init_db()` — create tables, run migrations
2. `seed_admin()` — create default admin if none exists
3. `_load_transport_keys()` — load AES keys from build configs
4. Load SEAL private keys from DB into `state.server_sign_keys`
5. Load gate tokens from DB into `state.gate_tokens`
6. Restore HTTP live sessions from `live_http_sessions` table
7. Start all listeners (TCP, HTTP shell poller, cleanup task, scheduler)
8. If `IS_SPOKE`: start `spoke_client.connect_loop()`
9. If `IS_HUB` + has spoke config: start spoke hub

On shutdown: cancel all listener tasks.

---

## TCP Exfil Listener — `handle_exfil_client()`

The main TCP handler. Listens on the configured port (default 443 alongside HTTPS via STARTTLS or a separate TCP port, depending on deployment).

### Connection Handshake

```
Implant → Server:
1. Optional: "GATE" magic bytes (4) + 2-byte token length + token
2. 4-byte key fingerprint
3. 32-byte nonces (if fingerprint known) → AES-CTR established
4. Optional: 32-byte server auth challenge → server signs + sends back
5. Data frames: <<<TAG:LENGTH>>>\n[data][FOOTER]
```

After the gate check (if any), the server looks up `transport_keys[fingerprint]`. If found, an `AesCtrStream` is established. Unknown fingerprint = plaintext mode.

### Frame Protocol

Every exfil frame:
```
<<<TAG:SIZE>>>\n
[SIZE bytes of data]
<<<END>>>\n
```

Tags processed by the TCP handler:

| Tag | Action |
|---|---|
| `IDENT` | Parse `hostname\nuser\nos_type`, create ExfilSession, broadcast session_new |
| `PARENT` | Set `parent_session_id` (P2P chains) |
| `SHELL_OUTPUT` | Put data in `shell_output_queue`, broadcast `shell_output` event |
| `MSFX` | Forward data to active MSF tunnel recv_queue |
| `MSFSTATUS` | Update MSF tunnel status, broadcast `msf_status` |
| `SELFDESTRUCT` | Close the session |
| `SCREENSHOT` | Save as `screenshots/screenshot_{ts}_{pid}.jpg` |
| `WEBCAM` | Save as `screenshots/webcam_{ts}_{pid}.jpg` |
| `KEYLOG` | Save as `keylog/keylog_{ts}_{pid}.txt` |
| `CLIPBOARD` | Save as `clipboard/clipboard_{ts}_{pid}.txt` |
| `AUDIO` | Save as `audio/audio_{ts}_{pid}.wav` |
| `CREDS` | Save as `credentials/creds_{ts}_{pid}.txt` |
| `COOKIES` | Save as `credentials/cookies_{ts}_{pid}.txt` |
| `RECON` | Save as `recon/recon_{ts}_{pid}.txt` |
| `FILE` | Parse original path from first line, save as `files/file_{ts}_{pid}_{safe_name}` |
| `DEBUG` | Save as `debug/debug_{ts}_{pid}.txt` |
| `BOF_OUTPUT` | Save as `bof/bof_output_{ts}_{pid}.txt` |
| `SMS` | Save as `sms/sms_{ts}_{pid}.txt` |
| `LOCATION` | Save as `location/location_{ts}_{pid}.txt` |

After saving, broadcasts `exfil` event on live WS feed.

### Shell Handler — `handle_shell_client()`

Separate TCP handler for the shell port (if configured). Handles encrypted shell connections. The implant connects first, sends its fingerprint, and then waits for `pending_shells[fingerprint]` event (set when the exfil session's IDENT arrives). Once matched, the reader/writer are attached to the ExfilSession as `shell_reader`/`shell_writer`.

---

## HTTP Transport — `listeners.py` HTTP handlers

HTTP transport is handled inside the main FastAPI routes:

- `GET /api/config/{sid}` — poll endpoint, returns pending command
- `POST /api/report` — exfil endpoint, processes same tags as TCP
- `POST /api/shell/{sid}` — shell I/O for HTTP transport

The HTTP session state is persisted in `live_http_sessions` table so sessions survive server restarts.

---

## Alt Listeners

### `listeners_dns.py` — DNS Tunnel

DNS-based covert channel. Implant encodes data in DNS queries (TXT/A records); server decodes.

- Starts its own UDP server
- Data is base32/hex-encoded in query labels
- Commands are encoded in DNS responses

### `listeners_ws.py` — WebSocket Transport

WebSocket-based transport (alternative to raw TCP). Implant connects to `/ws` endpoint.

Router mounted directly in `app.py` as `ws_transport_router`.

### `listeners_icmp.py` — ICMP Covert Channel

ICMP echo covert channel. Requires root/CAP_NET_RAW on server. Data hidden in ICMP payload.

### `listeners_smb.py` — SMB Named Pipe

SMB named pipe transport for lateral movement within Windows networks. Server exposes a named pipe endpoint.

### `listeners_deaddrop.py` — Dead Drop

Two-phase fetch-based transport:
1. Implant checks a staging URL for commands
2. Implant posts results to staging URL
3. No persistent connection to server

Router: `/api/dd/` endpoints.

---

## Periodic Cleanup

`_periodic_cleanup()` runs on a timer (default every 60s):
- Removes sessions from `shell_sessions` where the implant hasn't been seen in > timeout seconds
- Calls `close_session()` on stale sessions
- Cleans up orphaned exfil state maps

## Gate TCP Validation

```python
async def _validate_gate_tcp(reader, writer, first4: bytes) -> str | None:
    # first4 == b"GATE"
    # Read 2-byte token length, then token
    # Call verify_gate_token_raw(token)
    # Return gate_id on success, None on failure
```

The gate token is a 32-char random string generated at gate registration and stored in `gates` table. Tokens are loaded into `state.gate_tokens` at startup and kept in sync.
