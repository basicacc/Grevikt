---
tags: [grevikt, routes, sessions]
---

# Sessions Routes

> The tables below are a guide. `reference.md` is generated from the app
> and lists every route that exists, so trust it when the two differ.

`backend/routes/sessions_routes.py`

---

## Authorization Helper

Every session endpoint calls `_authorize_session(session_id, request)`:

1. Checks in-memory `shell_sessions` first
2. Falls back to `db.get_session_by_id()`
3. Non-admins must own the session (`user_id` match)
4. If session has `campaign_id`, caller must be a campaign member
5. Returns `404` (not `403`) to avoid leaking session existence

---

## Command Routing

Commands are dispatched differently by transport:

| Transport (`via`) | How commands are sent |
|---|---|
| `shell` (TCP) | `\x01C2:{cmd}:{arg}\n` written to `session.writer` |
| `exfil` (TCP exfil channel) | `<<<CMD:{cmd}:{arg}>>>\n` written to `session.writer` |
| `http` | Command queued in `http_pending_cmds[raw_sid]`, polled on next check-in |

---

## Session Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/sessions` | List active + recent sessions |
| `DELETE` | `/api/sessions/{id}` | Kill + remove session |
| `DELETE` | `/api/sessions` | Bulk delete inactive sessions (`?inactive=1`) |
| `POST` | `/api/sessions/{id}/command` | Send command to session |
| `POST` | `/api/sessions/bulk/command` | Send command to multiple sessions |
| `GET` | `/api/sessions/{id}/tags` | List session tags |
| `POST` | `/api/sessions/{id}/tags` | Add tag to session |
| `DELETE` | `/api/sessions/{id}/tags/{tag}` | Remove tag |
| `GET` | `/api/sessions/{id}/notes` | Get operator notes |
| `POST` | `/api/sessions/{id}/notes` | Save operator notes |

---

## Bulk Command

```
POST /api/sessions/bulk/command
{
  "session_ids": ["id1", "id2"],   // or omit for all
  "filter_tag": "target",          // optional: only sessions with this tag
  "filter_os": "linux",            // optional: only sessions matching OS
  "cmd": "screenshot",
  "arg": ""
}
```

Sends command to all matching sessions the caller owns. Non-admins need `bulk_commands` feature permission.

---

## Cleanup System

Schedules staggered `selfdestruct` to multiple sessions with configurable delay between each.

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/cleanup/schedule` | Schedule cleanup across matching sessions |
| `GET` | `/api/cleanup/{id}` | Status of a cleanup task |
| `DELETE` | `/api/cleanup/{id}` | Cancel a cleanup task |
| `GET` | `/api/cleanup` | List all cleanup tasks |

```python
CleanupRequest:
  session_ids: list[str] = []     # specific sessions, or empty for all
  filter_tag: str = ""
  filter_os: str = ""
  stagger_seconds: int = 30       # delay between each selfdestruct
  wipe: bool = False              # wipe=True sends "selfdestruct:wipe"
```

Cleanup runs as an async task. Results accumulate in `_cleanup_tasks` dict.

---

## Network Topology

```
GET /api/topology
```

Returns the full network graph for the topology visualizer:

```json
{
  "c2": {"id": "c2", "label": "Grevikt C2", "type": "c2"},
  "gates": [{"id", "name", "last_seen", "health", "session_count"}],
  "sessions": [{"id", "addr", "hostname", "os_type", "transport_via", "gate_id", "active"}],
  "edges": [{"from", "to", "transport"}]
}
```

Edge logic:
- Gate → C2: `{from: gate_id, to: "c2"}`
- Session with gate: `{from: session_id, to: gate_id}`
- Direct session: `{from: session_id, to: "c2"}`

```
GET /api/gates/health         — current gate health scores
POST /api/gates/health/check  — trigger immediate health check
```

---

## Command Names

Built-in command names available via `POST /api/sessions/{id}/command`:

| Command | Description |
|---|---|
| `shell` | Interactive shell |
| `screenshot` | Capture screen |
| `keylog` | Start/stop keylogger |
| `recon` | System reconnaissance |
| `file_exfil` | Exfiltrate files |
| `credentials` | Harvest credentials |
| `audio` | Record microphone |
| `download_exec` | Download & execute |
| `rdp` | Start RDP/VNC viewer |
| `selfdestruct` | Self-destruct |
| `selfdestruct:wipe` | Self-destruct + wipe |

Remote desktop commands (`rdp`, `vnc`, `remote_desktop`, `screen_share`) require `remote_desktop` feature permission for non-admins.
