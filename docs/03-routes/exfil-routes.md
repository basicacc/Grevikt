---
tags: [grevikt, routes, exfil]
---

# Exfil Routes

> The tables below are a guide. `reference.md` is generated from the app
> and lists every route that exists, so trust it when the two differ.

`backend/routes/exfil_routes.py`

Handles both the implant-side exfil receiving (HTTP transport) and the operator-side exfil browsing/download API.

---

## Exfil File Storage Layout

```
exfil/
  {session_id}/           ← folder named by session ID
    screenshots/
    keylog/
    credentials/
    files/
    audio/
    ...
    {filename}.meta       ← JSON sidecar with orig_path
```

Session IDs follow the format `{ip}_{hostname}_{user}` or `tunnel-{hash}_{hostname}_{user}`.

`TAG_SUBDIRS` in `state.py` maps file tag names to these subfolder names.

---

## Operator Browse API

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/exfil/sessions` | List all session exfil folders (name + file count) |
| `GET` | `/api/exfil/list` | Flat list of all exfil files with metadata |
| `GET` | `/api/exfil/file/{rel_path}` | Serve file inline (with Content-Type) |
| `GET` | `/api/exfil/file/{rel_path}?download=1` | Force download with attachment header |
| `GET` | `/api/exfil/thumb/{rel_path}?w=320` | Thumbnail (images only, cached to `.thumbs/`) |
| `DELETE` | `/api/exfil/file/{rel_path}` | Delete exfil file (+ .meta sidecar) |
| `POST` | `/api/exfil/dl-ticket` | Create 15-minute download ticket |
| `GET` | `/api/exfil/dl/{ticket}` | Redeem ticket (no JWT required) |

### Download Tickets

One-time-use tokens (192-bit random) stored in `_dl_tickets` dict:
```
POST /api/exfil/dl-ticket  {rel_path: "..."}
→ {ticket: "abc123...", expires_in: 900}

GET /api/exfil/dl/{ticket}
→ FileResponse (single-use, 15 min TTL)
```

Tickets are for browser navigation where adding `Authorization` headers is impractical (e.g., `<a href>` links in the exfil viewer).

---

## Exfil Search

```
GET /api/exfil/search?q=password&session=optional_id
```

Searches filenames and (for text files) content. Returns matching `rel_path` entries.

---

## ZIP Archive Export

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/exfil/archives` | List this user's archives |
| `POST` | `/api/exfil/archive-now` | Start an archive now (returns at once, the job runs in the background) |

`exfil_archiver.py` walks the user's session directories and writes one ZIP per
run. The admin side can list and download every user's archive under
`/api/admin/archive/...` (see `reference.md`).

---

## HTTP Transport (Implant Check-In)

These endpoints are hit by the HTTP transport implant (not the operator UI).

### Check-In Flow

```
POST /api/c2/checkin
  → Verifies http_auth_token (build token)
  → Creates/updates session in shell_sessions
  → Returns pending commands
  
POST /api/c2/result
  → Receives command output from implant

POST /api/c2/exfil
  → Receives file upload from implant

GET /api/c2/poll
  → Long-poll for pending commands
```

### HTTP Session Lifecycle

1. Implant POSTs `/api/c2/checkin` with `Authorization: Bearer {http_auth_token}`
2. Server maps `http_auth_token` → `user_id` (via `build_token_to_user`)
3. Session created/updated in `shell_sessions` and `http_sessions`
4. Implant polls `/api/c2/poll` every `sleep_interval` ms
5. If no ping for 30s (`HTTP_ACTIVE_THRESHOLD`), session considered inactive

### Shell I/O over HTTP

```
POST /api/c2/shell/input    ← keystrokes from implant's PTY
GET  /api/c2/shell/output   ← buffered output for implant to send to operator
POST /api/c2/desktop/frame  ← screenshot frame upload
```

Desktop frames land in `http_desktop_viewers` for WebSocket consumers.

---

## Spoke Exfil (Hub Mode)

When running as hub, exfil files from spoke nodes are:
1. Listed via `GET /api/exfil/list` with `spoke_id` + `spoke_token` fields
2. Downloaded via `GET /api/exfil/spoke-file/{rel_path}?token={hmac}`

The HMAC token is computed with `SPOKE_SECRET` and verified on the spoke node.

---

## Ownership Enforcement

`_get_allowed_sessions(request)` returns:
- `None` for admins (no restriction)
- A set of session IDs the caller owns (active + historical DB sessions)

All browse endpoints check file's session folder against this set. Violations return 403.

File resolution (`_resolve_exfil`) also validates the resolved path stays under `EXFIL_DIR` to prevent path traversal.
