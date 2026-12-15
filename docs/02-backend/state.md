---
tags: [grevikt, backend]
---

# state.py — Global Runtime State

`backend/state.py` is the shared in-memory state module. Everything that needs to be accessible across request handlers and WebSocket connections lives here.

---

## Environment / Config

Loaded from `.env` file at startup (sets `os.environ` with `setdefault`).

| Variable | Default | Description |
|---|---|---|
| `OPERATOR_TOKEN` | random `token_urlsafe(24)` | Legacy operator token |
| `SERVER_DOMAIN` | `""` | Public server domain |
| `DECOY_URL` | `https://www.google.com` | Redirect for unknown visitors |
| `IS_SPOKE` | `False` | `GREVIKT_ROLE=spoke` |
| `IS_HUB` | `True` | inverse of IS_SPOKE |
| `SPOKE_ID` | `"spoke-default"` | This node's ID |
| `SPOKE_HUB_URL` | `""` | Hub WebSocket URL |
| `SPOKE_SECRET` | `""` | Shared secret |
| `SPOKE_PUBLIC_URL` | `""` | This spoke's public URL |
| `DEV_DIRECT_CONNECT` | `False` | Skip gate token validation |

---

## Path Functions

```python
def get_exfil_dir() -> Path   # reads server_config "exfil_dir", falls back to ./exfil
def get_payload_dir() -> Path  # reads server_config "payload_dir", falls back to ./payloads
```

---

## Core State Variables

### Sessions

```python
shell_sessions: dict  # session_id → ShellSession | ExfilSession
```

The central session registry. All connected implants live here. Key = session ID (format: `{ip}_{hostname}_{user}` for exfil, UUID for shell).

### WebSocket Clients

```python
live_ws_clients: set            # all connected /ws/live WebSocket objects
live_ws_users: dict             # WebSocket → user dict
session_watchers: dict          # session_id → set[WebSocket]  (read-only watchers)
session_shadow_writers: dict    # session_id → set[WebSocket]  (shadow writers)
```

### Active Listeners

```python
active_listeners: dict  # name → {name, type, port, status, task}
```

Populated by `register_listener()` when TCP/DNS/etc listeners start.

### HTTP Transport State

```python
http_sessions: dict        # implant_sid → session_id (exfil session lookup)
http_sessions_rev: dict    # session_id → implant_sid
http_pending_cmds: dict    # implant_sid → pending command string
http_auth_tokens: set      # build tokens (X-Grevikt-Build header)
http_shell_inputs: dict    # implant_sid → list[str]  (queued stdin lines)
http_shell_outputs: dict   # implant_sid → asyncio.Queue  (stdout output)
http_desktop_viewers: dict # session_id → set[WebSocket]
http_desktop_inputs: dict  # session_id → list[str]
```

### Encryption Keys

```python
transport_keys: dict        # fingerprint(4 bytes) → 32-byte AES key
seal_session_keys: dict     # http_sid → 32-byte SEAL session key
encrypt_keys: dict          # user_id → list[{key_id, key_hex}]
server_sign_keys: dict      # build_token → RSA privkey PEM
tcp_sign_keys: dict         # fingerprint → RSA privkey PEM
```

`transport_keys` is populated at startup by `_load_transport_keys()` which scans all `output/*/build_config.json` files.

### Gate State

```python
gate_tokens: set             # all valid gate tokens (constant-time compared)
gate_token_to_id: dict       # token → gate_id
gate_pending_cmds: dict      # gate_id → list[str]
```

### Misc

```python
exfil_events: list[dict]    # last N exfil events (for WS replay on connect)
exfil_cmd_writers: dict     # addr → StreamWriter (send commands to exfil session)
loader_pending: dict        # token → (payload_bytes, format_str)
build_token_to_user: dict   # build_token → user_id
draining: bool              # when True, non-admin API requests get 503
```

---

## TAG_SUBDIRS

Maps exfil tag names to subdirectory names within a session folder:

```python
TAG_SUBDIRS = {
    "SCREENSHOT":    "screenshots",
    "WEBCAM":        "screenshots",
    "CLIPBOARD_IMG": "screenshots",
    "KEYLOG":        "keylog",
    "CLIPBOARD":     "clipboard",
    "RECON":         "recon",
    "AUDIO":         "audio",
    "FILE":          "files",
    "CREDS":         "credentials",
    "COOKIES":       "credentials",
    "SMS":           "sms",
    "LOCATION":      "location",
    "DEBUG":         "debug",
    "BOF_OUTPUT":    "bof",
}
```

---

## Role System

```python
ROLE_LEVELS = {"user": 0, "support": 1, "operator": 2, "admin": 3, "owner": 4}
ALL_ADMIN_ROLES = {"support", "operator", "admin", "owner"}
```

Helper functions:

| Function | Description |
|---|---|
| `get_role_level(role)` | Returns int level for a role string |
| `has_role_level(request, min_role)` | True if request user has >= min_role |
| `is_admin(request)` | True if user is in `ALL_ADMIN_ROLES` |
| `get_request_user(request)` | Returns user dict from `request.state.user` |
| `get_request_user_id(request)` | Returns user ID string |

---

## Key Functions

### `broadcast_live(event: dict)`

Sends a JSON event to all connected `/ws/live` clients. Filters per-user events so non-admin operators only see their own sessions.

**Event scoping**: `_USER_SCOPED_EVENT_TYPES = {"session_new", "session_closed", "exfil", "shell_output", "shell_ready", "session_update", "notif_new"}` — these are only sent to the session owner or admins.

After broadcasting:
- Persists `exfil`, `session_new`, `session_closed` events to `live_events` DB table
- On `session_new`: fires webhooks and creates admin notification
- On `session_new`/`exfil`: fires per-user notification
- Calls `_broadcast_hooks` (used by spoke_client to forward events to hub)

### `close_session(session_id: str)`

Removes a session from `shell_sessions`, cleans up all HTTP state maps, marks DB session as disconnected, broadcasts `session_closed`.

### `verify_http_auth(request)` / `verify_gate_token(request)`

Constant-time comparison of `X-Grevikt-Build` / `X-Gate-Token` headers against known tokens.

### `_load_transport_keys()`

Called at startup. Scans `output/*/build_config.json` for `transport_key_hex` entries and loads them into `transport_keys`. Also loads `http_auth_tokens` and sign key PEMs.
