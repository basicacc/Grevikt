---
tags: [grevikt, backend]
---

# app.py — FastAPI Entry Point

`backend/app.py` is the root of the server. It creates the FastAPI app, registers all middleware, mounts static files, includes all routers, and defines the WebSocket endpoints.

---

## App Creation

```python
app = FastAPI(title="Grevikt", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1024)
```

`lifespan` comes from `listeners.py` — it runs all startup tasks (DB init, TCP listener launch, etc.) and teardown.

---

## Middleware Stack

Two HTTP middleware run on every request (in registration order):

### 1. `operator_gate` — Authentication + Access Control

This is the main auth middleware. It runs before every request and enforces:

1. **Lure paths** (`/payload/`, `/s/`, `/cpld/`) — pass through, no auth
2. **Implant paths** — validated by gate token (`X-Gate-Token` header) or `DEV_DIRECT_CONNECT=1`
3. **IP filter** — `ip_filter.py` checked for all `/api/` requests
4. **Auth-exempt paths** — login, register, refresh, password reset, email confirm — pass through
5. **Stage URLs** (`/api/exploit/stage/...`) — self-authenticating opaque token, pass through
6. **Drain mode** — when `state.draining = True`, non-admin API requests get 503
7. **Download tickets** (`/api/exfil/dl/`, `/api/admin/archive/dl/`) — self-auth, pass through
8. **JWT auth** (`Authorization: Bearer <token>`) — tries JWT then API key
9. **API key auth** (`X-API-Key: <key>`) — SHA256 hash lookup against `api_keys` table
10. **Account status checks** — disabled/suspended/expired accounts get 403
11. **Maintenance mode** — non-admin users get 503 when enabled
12. **Email verification** — unverified accounts blocked from most endpoints
13. **Password expiry** — accounts with `force_password_change=1` blocked from most endpoints
14. **Frontend static files** — `/assets`, `/static`, `/logo` pass through without auth

#### Implant Path Detection

```python
def is_implant_path(path: str) -> bool:
    return (
        path == "/api/report" or
        path == "/api/rd/frame" or
        path.startswith("/api/config/") or
        path.startswith("/api/shell/") or
        path.startswith("/api/loader/fetch/") or
        path == "/ws" or
        path.startswith("/api/dd/") or
        path.startswith("/api/gate/")
    )
```

#### API Key Scopes

API keys have optional scopes restricting which endpoints they can access:

| Scope | Allowed prefixes |
|---|---|
| `sessions` | `/api/sessions`, `/api/shell/` |
| `builds` | `/api/build` |
| `loot` | `/api/loot` |
| `exfil` | `/api/exfil` |
| `admin` | `/api/admin/` |
| `settings` | `/api/settings/`, `/api/auth/me` |

No scopes = full access (same as user role allows).

#### Token-in-query-param Allowlist

Some endpoints allow `?token=` in the URL (for browser `<img src>`, `<audio src>`, file downloads):

```python
_TOKEN_QUERY_ALLOWED_PREFIXES = (
    "/ws",
    "/api/exfil/",
    "/api/admin/audit/export",
    "/api/chat/attachments/",
)
```

### 2. `security_headers` — Security Response Headers

Added to every response:
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: no-referrer`
- `Permissions-Policy: camera=(), microphone=(), geolocation=()`
- `Strict-Transport-Security: max-age=63072000; includeSubDomains`

---

## Static File Mounts

| Mount | Source | Notes |
|---|---|---|
| `/logo` | `frontend/public/logo/` | Logo images |
| `/static` | `frontend/static/` | Legacy static assets |
| `/assets` | `frontend_dist/assets/` | Vite output, served with `immutable` cache headers |
| `/help` | `frontend_dist/help/` | Help pages |

`/assets` uses `_CachedStaticFiles` which adds `Cache-Control: public, max-age=31536000, immutable` to Vite-hashed assets.

---

## Router Includes

All API routers are included here. See [[03-routes/]] for each one. Prefix is set per router (most routers set their own prefix internally).

---

## WebSocket Endpoints

### `/ws/live` — Operator Live Feed

Real-time event stream for the dashboard. All connected operators receive:
- `session_new` / `session_closed` events
- `exfil` events
- `operator_join` / `operator_leave`
- `admin_notif_new`
- `notif_new` (per-user)
- `shell_output`, `shell_ready`, `session_update`, `msf_status`

On connect, the server immediately sends:
1. `operators_online` — list of currently connected operators
2. All active sessions as `session_new` events
3. Last 50 `exfil_events` from memory

Auth: `?token=<jwt>` query param.

Non-admin users only see events for sessions they own (`_USER_SCOPED_EVENT_TYPES`).

### `/ws/shell/{session_id}` — Shell Terminal

Bidirectional shell I/O for a session. Supports four session types:

| Session type | I/O mechanism |
|---|---|
| `ShellSession` (TCP) | Direct asyncio reader/writer |
| `ExfilSession` with `shell_reader` | Separate shell TCP stream |
| `ExfilSession` with `shell_output_queue` | Multiplexed over exfil TCP channel (`<<<CMD:shell_input:...>>>`) |
| `ExfilSession` via `http` | `http_shell_inputs[]` / `http_shell_outputs[]` queues |

Bytes from operator terminal → TCP → implant shell.
Bytes from implant stdout → operator terminal (and `session_watchers` if any).

### `/ws/watch/{session_id}` — Read-Only Watch

Operator can watch another operator's shell session (read-only). Operator role minimum. Sends output to watcher WebSocket. Logged to audit log.

### `/ws/shadow/{session_id}` — Shadow (Write) Mode

Like watch, but the watcher can also send keystrokes. Used for co-op sessions. Requires operator role.

### `/ws/desktop/{session_id}` — Desktop Streaming

RDP-like desktop stream. Receives `4-byte length + frame data` from TCP, forwards to WS. Operator sends mouse/keyboard events as text JSON back over TCP.

### `/ws/spoke` — Hub Spoke Receiver

Hub-only endpoint. Incoming spoke WebSocket connections are handled by `spoke_hub.handle_spoke_connection()`.

---

## Other Direct Routes

| Method | Path | Description |
|---|---|---|
| GET | `/api/settings` | Get `decoy_url` (admin only) |
| POST | `/api/settings` | Update `decoy_url` (admin only) |
| GET | `/api/operators/online` | List online operators |
| GET | `/api/announcements` | Active announcements for current user |
| POST | `/api/announcements/{id}/dismiss` | Dismiss announcement |
| GET | `/` | Serve `frontend_dist/index.html` |
| GET | `/api/spokes` | List spokes (admin) |
| POST | `/api/spokes/register` | Register a new spoke (admin) |
| POST | `/api/spokes/{id}/disconnect` | Disconnect a spoke (admin) |
| POST | `/api/spokes/{id}/drain` | Set drain flag on spoke (admin) |
| GET | `/api/exfil/spoke-file/{path}` | Spoke-mode file download (HMAC-authenticated) |
