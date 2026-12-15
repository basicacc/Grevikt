---
tags: [grevikt, routes, gate, relay, go]
---

# Relay Routes

`backend/routes/relay_routes.py` manages gate relay nodes — the Go proxies that forward implant traffic to the C2 server.

---

## Gate Build & Management

### `POST /api/relay/generate`

Builds a Go gate binary with an embedded encrypted config.

**Body (JSON):**
```json
{
  "name": "gate-1",
  "listen_port": 4444,
  "protocol": "tcp",
  "c2_host": "10.0.0.1",
  "c2_port": 443,
  "tls": false
}
```

**Flow:**
1. Generates a random 32-byte AES key + 16-byte IV
2. JSON-encodes the gate config, AES-CBC-encrypts it with the generated key
3. Renders `config.go` template with the encrypted config blob baked in as a Go byte array
4. Runs `go build` in the `backend/relay/gate/` directory
5. Registers the gate in the DB via `db.create_gate(name, token, config_json)`
6. Stores the gate token in `app.state._gate_tokens` for heartbeat auth
7. Returns the compiled binary as a file download

**Output formats:** Linux ELF (default) or Windows EXE (`?platform=windows`).

---

### `GET /api/relay/download/{gate_id}`

Downloads the compiled gate binary for an existing gate record.

---

### `GET /api/relay/list`

Lists all registered gates with their status.

**Response:**
```json
[{
  "id": "...",
  "name": "gate-1",
  "protocol": "tcp",
  "last_heartbeat": 1693000000,
  "status": "online",
  "alerts": []
}]
```

Status is `"online"` if last heartbeat < 30 seconds ago, else `"offline"`.

---

### `DELETE /api/relay/delete/{gate_id}`

Removes a gate record and its token from state.

---

## Gate Heartbeat & Commands

### `POST /api/gate/heartbeat`

Called periodically by running gate binaries to report liveness and fetch pending commands.

**Auth:** `X-Gate-Token` header checked against `_gate_tokens`.

**Body:** `{ "gate_id": "...", "status": "ok", "active_tunnels": N }`

**Flow:**
1. Updates `_gate_heartbeats[gate_id] = time.time()`
2. Returns any pending commands for this gate from `_gate_pending_cmds[gate_id]`
3. Clears the command queue after returning

**Response:** `{ "commands": [...] }`

---

### `POST /api/gate/health/report`

Gate reports an error or warning condition.

**Body:** `{ "gate_id": "...", "level": "error", "message": "..." }`

Appends to `_gate_alerts[gate_id]` (capped at last 100 entries).

---

## In-Memory State (app.state)

| Key | Type | Notes |
|---|---|---|
| `_gate_tokens` | `dict[gate_id, token]` | For heartbeat auth |
| `_gate_heartbeats` | `dict[gate_id, float]` | Last heartbeat timestamp |
| `_gate_pending_cmds` | `dict[gate_id, list]` | Queued commands |
| `_gate_alerts` | `dict[gate_id, list]` | Last 100 health alerts per gate |

---

## Gate Source Code

The gate is a standalone Go program in `backend/relay/gate/`:

| File | Purpose |
|---|---|
| `main.go` | Gate entry point; reads encrypted config, starts listener |
| `config.go` | Generated file — contains encrypted config blob as Go byte array |
| `go.mod` | Go module file |
| `go.sum` | Dependency checksums |

The gate binary:
1. Decrypts its embedded config using the hardcoded AES key
2. Listens on the configured port for implant connections
3. For each connection: opens a TCP tunnel to the C2 via `/api/gate/tcp/open`, proxies data via `/send` + `/recv` polling, closes via `/close`
4. Sends heartbeats every 10 seconds to `/api/gate/heartbeat`

Also available in `backend/relay/`:
- `discord_relay.py` — Discord bot relay (sends implant data as Discord messages)
- `telegram_relay.py` — Telegram bot relay

---

## See Also

- [[gate-routes]] — DNS proxy and TCP tunnel endpoints (the other half of gate traffic)
- [[transport]] — how sessions arrive through gates
- [[database]] — `create_gate`, `get_gate`, `list_gates`, `delete_gate`
