---
tags: [grevikt, backend]
---

# Infrastructure — Hub/Spoke, Gate, MSF, Staging

---

## Hub/Spoke Cluster

Grevikt supports a multi-node hub/spoke deployment where multiple collection nodes (spokes) forward sessions to a central ops hub.

### spoke_hub.py — Hub Side

The hub manages incoming spoke WebSocket connections on `/ws/spoke`.

```python
connected_spokes: dict   # spoke_id → WebSocket
drained_spokes: set      # spoke_ids that are drained
spoke_info: dict         # spoke_id → {cpu_pct, mem_pct, uptime_s, version}

async def handle_spoke_connection(ws, spoke_id, secret)
# Authenticates the spoke, registers it, then processes forwarded events

async def disconnect_spoke(spoke_id) -> bool
def set_drain(spoke_id, drain: bool)
def is_drained(spoke_id) -> bool
```

**Event forwarding**: The spoke sends events to the hub over the WebSocket. The hub injects them into its own `broadcast_live()` as if the sessions were local.

**File downloads**: When an operator tries to download a file from a spoke session, the hub fetches it from the spoke via `GET /api/exfil/spoke-file/{path}?token=<hmac>` and streams it back to the operator.

### spoke_client.py — Spoke Side

```python
async def connect_loop()
# Persistent WebSocket connection to hub.
# Forwards all local broadcast_live() events upstream.
# Also handles hub→spoke commands (e.g. "send command to session X").
```

Spoke nodes only run listeners. They do NOT run the admin UI, build system, or operator routes.

---

## gate_monitor.py — Gate Health Monitoring

Monitors gate relay health. Periodically pings each registered gate and updates `gates.last_seen`.

```python
async def monitor_gates()
# For each gate in DB: send a health check, update last_seen
# Gates not seen recently are marked offline
```

---

## msf_manager.py — Metasploit Integration

Manages Metasploit Framework sessions via MSF RPC.

```python
class MsfManager:
    async def connect(host, port, user, password)
    async def list_sessions()
    async def run_module(module, options)
    async def execute_command(session_id, command)
```

Used by the exploit routes to interact with an MSF instance.

---

## msf_relay.py — MSF Tunnel

Handles the MSF tunnel module on the implant side. When an implant has `mod_msf_tunnel` enabled, the server acts as a relay between the implant and a local MSF listener.

```python
class MsfTunnel:
    recv_queue: asyncio.Queue   # data from implant → MSF
    send_queue: asyncio.Queue   # data from MSF → implant
    status: str                 # stopped/running/error
```

Data flow:
```
MSF listener (local port) ←→ msf_relay.py ←→ <<<MSFX:...>>> TCP ←→ implant
```

The implant connects to an internal proxy, which relays data through the exfil TCP channel.

---

## staging.py — Staged Payload Delivery

Manages one-time-use payload URLs for staged delivery.

```python
async def create_stage(payload_bytes, format_str, user_id) -> str
# Returns opaque token, stores in loader_pending dict
# URL: /api/exploit/stage/{token}

async def consume_stage(token) -> tuple[bytes, str] | None
# Removes from loader_pending on first access
```

Staged URLs are self-authenticating — the opaque token IS the credential. They're single-use and exempt from normal auth middleware.

---

## spoke_hub.py — Spoke Registration

```python
# In app.py:
@app.post("/api/spokes/register")  # admin creates a spoke config
@app.get("/api/spokes")            # list all spokes with online/drained status
@app.post("/api/spokes/{id}/drain")  # set drain flag (new connections rejected)
@app.post("/api/spokes/{id}/disconnect")  # disconnect a spoke
```

Registration returns:
- `spoke_id` — unique ID
- `secret_token` — shared secret (same as `SPOKE_SECRET` on hub)
- `config_template` — `.env` snippet ready to paste on the spoke node
