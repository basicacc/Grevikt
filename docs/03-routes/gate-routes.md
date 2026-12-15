---
tags: [grevikt, routes, gate, relay, tcp, dns]
---

# Gate Routes

Two files handle gate-related traffic: `backend/routes/gate_routes.py` (DNS proxy) and `backend/routes/gate_tcp_routes.py` (TCP-over-HTTP tunnel). See also [[relay-routes]] for gate registration and heartbeat.

---

## DNS Gate Proxy (`gate_routes.py`)

### `POST /api/gate/dns`

Receives a DNS query from a gate relay and proxies it to the internal HTTP server.

**Flow:**
1. Body contains the raw DNS query
2. Extract the QNAME (query name) from the DNS packet
3. Base32-decode the QNAME to get the encoded HTTP path/headers/body
4. Make a request to the C2 at `GREVIKT_INTERNAL_URL` (the server sets this; it is never a hardcoded port) with the decoded path/headers/body
5. Encode the HTTP response as Base64
6. Return a DNS TXT record containing the Base64-encoded response

This allows implants to communicate with the C2 server through a DNS resolver (gate), bypassing HTTP-level network monitoring.

**Encoding scheme:** QNAME labels are base32-encoded chunks of `{method}\n{path}\n{headers}\n{body}`. The gate concatenates labels, base32-decodes, and reconstructs the HTTP request.

---

## TCP-over-HTTP Tunnel (`gate_tcp_routes.py`)

Simulates a bidirectional TCP stream over HTTP polling. Used when an implant connects to a gate that forwards to the C2 via HTTP.

### State

```python
_tunnels: dict[str, TcpTunnel]
```

Each `TcpTunnel` holds:
- `reader: VirtualStreamReader` — buffer for data from implant → server
- `writer: VirtualStreamWriter` — buffer for data from server → implant
- `task: asyncio.Task` — the handler coroutine running the session
- `lock: asyncio.Lock`

### `VirtualStreamReader`

Implements `asyncio.StreamReader`-compatible interface over an internal byte buffer. `feed_data(data)` appends bytes; `read(n)` / `readexactly(n)` / `readline()` consume from the buffer. Used to pass implant data to session handler code that expects a real `asyncio.StreamReader`.

### `VirtualStreamWriter`

Buffer for server → implant data. `write(data)` appends; `drain()` is a no-op. The `/recv` endpoint polls this buffer and returns whatever has accumulated.

---

### `POST /api/gate/tcp/open`

Creates a new TCP tunnel. Called by the gate when an implant connects.

**Body:** `{ "tunnel_id": "...", "remote_addr": "..." }`

**Flow:**
1. Creates a `TcpTunnel` with fresh `VirtualStreamReader` / `VirtualStreamWriter`
2. Spawns `asyncio.create_task(handle_implant(reader, writer, remote_addr))` — this is the same handler that processes real TCP connections
3. Stores tunnel in `_tunnels[tunnel_id]`
4. Returns `{ "ok": true }`

---

### `POST /api/gate/tcp/send`

Feeds data from implant → server into the tunnel's reader.

**Body:** `{ "tunnel_id": "...", "data": "<base64>" }`

Decodes base64 data and calls `tunnel.reader.feed_data(bytes)`. Returns `{ "ok": true }`.

---

### `GET /api/gate/tcp/recv`

Polls for data from server → implant.

**Query:** `tunnel_id`

Waits up to 25 seconds for data to appear in `tunnel.writer`'s buffer. Returns `{ "data": "<base64>" }` or `{ "data": "" }` on timeout. The gate polls this repeatedly to get outbound data.

---

### `POST /api/gate/tcp/close`

Closes a tunnel.

**Body:** `{ "tunnel_id": "..." }`

Cancels the handler task, removes the tunnel from `_tunnels`. Returns `{ "ok": true }`.

---

## See Also

- [[relay-routes]] — gate registration, heartbeat, build
- [[transport]] — TCP/HTTP transport layer
- [[sessions]] — session creation from both real and tunnelled connections
