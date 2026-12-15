"""Admin API — admin API keys."""

import asyncio, time
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from ... import database as db
from ...audit import log_action
from ...state import (
    get_request_user, get_request_user_id, get_role_level,
)
from ...http_utils import request_json
from ._common import _require_role, router


@router.post("/api-keys")
async def admin_create_api_key(request: Request):
    await _require_role(request, "admin")
    body = await request_json(request)
    user_id = (body.get("user_id") or "").strip()
    name = (body.get("name") or "").strip()

    if not user_id:
        return JSONResponse({"error": "user_id required"}, 400)
    if not name or len(name) > 64:
        return JSONResponse({"error": "Name required (max 64 chars)"}, 400)

    target = await db.get_user_by_id(user_id)
    if not target:
        return JSONResponse({"error": "User not found"}, 404)

    scopes = body.get("scopes") or []
    from ...app import API_KEY_SCOPES
    valid_scopes = set(API_KEY_SCOPES.keys())
    if scopes and not all(s in valid_scopes for s in scopes):
        return JSONResponse({"error": f"Invalid scopes. Valid: {sorted(valid_scopes)}"}, 400)

    expires_days = body.get("expires_days")
    expires_at = None
    if isinstance(expires_days, int) and expires_days > 0:
        expires_at = int(time.time()) + expires_days * 86400

    import secrets as _sec
    raw_key = f"gvk_{_sec.token_hex(32)}"
    from ...app import _hash_api_key
    key_hash = _hash_api_key(raw_key)
    key_prefix = raw_key[:8]

    key_id = await db.create_api_key(
        user_id, key_hash, key_prefix, name, scopes,
        expires_at=expires_at)

    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_create_api_key",
                     {"key_id": key_id, "name": name, "target_user": user_id})
    return {"ok": True, "key_id": key_id, "api_key": raw_key, "prefix": key_prefix}




@router.get("/api-keys")
async def admin_list_api_keys(request: Request):
    await _require_role(request, "admin")
    keys = await db.get_api_keys()
    from ..auth_routes import _sanitize_key
    all_users = {u["id"]: u["username"] for u in (await db.list_users() or [])}
    result = []
    for k in keys:
        sk = _sanitize_key(k)
        sk["user_id"] = k["user_id"]
        sk["username"] = all_users.get(k["user_id"], k["user_id"][:8])
        result.append(sk)
    return result




@router.get("/users/{user_id}/api-keys")
async def admin_user_api_keys(user_id: str, request: Request):
    await _require_role(request, "admin")
    keys = await db.get_api_keys(user_id)
    from ..auth_routes import _sanitize_key
    return [_sanitize_key(k) for k in keys]




@router.get("/metrics/history")
async def admin_metrics_history(request: Request, seconds: int = 3600, since: float = None):
    await _require_role(request, "support")
    from ...metrics_collector import get_history
    return get_history(min(seconds, 86400), since=since)




@router.post("/metrics/clear")
async def admin_metrics_clear(request: Request):
    await _require_role(request, "admin")
    from ...metrics_collector import clear_history
    cleared = clear_history()
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_metrics_clear", {"cleared_samples": cleared})
    return {"ok": True, "cleared": cleared}




@router.delete("/api-keys/{key_id}")
async def admin_revoke_api_key(key_id: str, request: Request):
    await _require_role(request, "admin")
    key = await db.get_api_key_by_id(key_id)
    if not key:
        return JSONResponse({"error": "Key not found"}, 404)
    await db.revoke_api_key(key_id)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_revoke_api_key",
                     {"key_id": key_id, "target_user": key["user_id"]})
    return {"ok": True}




@router.delete("/api-keys/{key_id}/permanent")
async def admin_delete_api_key(key_id: str, request: Request):
    await _require_role(request, "admin")
    key = await db.get_api_key_by_id(key_id)
    if not key:
        return JSONResponse({"error": "Key not found"}, 404)
    await db.delete_api_key(key_id)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_delete_api_key",
                     {"key_id": key_id, "target_user": key["user_id"]})
    return {"ok": True}




@router.delete("/invites/{invite_id}/permanent")
async def admin_delete_invite(invite_id: str, request: Request):
    await _require_role(request, "admin")
    admin_id = get_request_user_id(request)
    await db.delete_invite(invite_id)
    await log_action(admin_id, "admin_delete_invite", {"invite_id": invite_id})
    return {"ok": True}




@router.delete("/loot/file")
async def admin_delete_loot_file(request: Request, rel_path: str = ""):
    await _require_role(request, "admin")
    from ...state import get_exfil_dir
    from pathlib import Path as _Path
    if not rel_path:
        return JSONResponse({"error": "rel_path required"}, 400)
    exfil_dir = get_exfil_dir()
    target = (exfil_dir / rel_path).resolve()
    if not target.is_relative_to(exfil_dir.resolve()):
        return JSONResponse({"error": "Invalid path"}, 400)
    if target.exists():
        target.unlink()
    meta = _Path(str(target) + ".meta")
    if meta.exists():
        meta.unlink()
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_delete_loot_file", {"rel_path": rel_path})
    return {"ok": True}




@router.post("/server/stop")
async def admin_server_stop(request: Request):
    """Disable the systemd service (if configured) and shut down the server process."""
    await _require_role(request, "owner")
    import os, signal, subprocess

    admin_id = get_request_user_id(request)
    await log_action(admin_id, "server_stop", {})

    svc = os.environ.get("GREVIKT_SERVICE_NAME", "").strip()
    disabled = False
    if svc:
        try:
            subprocess.run(
                ["systemctl", "disable", "--now", svc],
                timeout=10, check=False, capture_output=True,
            )
            disabled = True
        except Exception:
            pass

    async def _shutdown():
        await asyncio.sleep(0.5)
        os.kill(os.getpid(), signal.SIGTERM)

    asyncio.ensure_future(_shutdown())
    return {"ok": True, "service_disabled": disabled, "service_name": svc or None}




@router.post("/server/restart")
async def admin_server_restart(request: Request):
    """Graceful restart: SIGTERM without disabling the systemd service (systemd will restart)."""
    await _require_role(request, "owner")
    import os, signal

    admin_id = get_request_user_id(request)
    await log_action(admin_id, "server_restart", {})

    async def _shutdown():
        await asyncio.sleep(0.5)
        os.kill(os.getpid(), signal.SIGTERM)

    asyncio.ensure_future(_shutdown())
    return {"ok": True}




@router.get("/server/drain")
async def admin_server_drain_status(request: Request):
    await _require_role(request, "owner")
    from ... import state as _st
    return {"draining": _st.draining}




@router.post("/server/drain")
async def admin_server_drain_toggle(request: Request):
    await _require_role(request, "owner")
    from ... import state as _st
    body = await request_json(request)
    enabled = bool(body.get("enabled", True))
    _st.draining = enabled
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "server_drain", {"enabled": enabled})
    return {"draining": _st.draining}


_ADMIN_HELP_MD = r"""
# Admin

Administrator guide — server installation, user management, permissions, system configuration, and audit tools.

---

## Server installation

### Requirements

| Requirement | Version |
|-------------|---------|
| Python | 3.11+ |
| Node.js | 18+ (build only — not needed at runtime) |
| OS | Ubuntu 22.04+ / Debian 12+ recommended. Any Linux with systemd. |
| RAM | 512 MB minimum, 1 GB+ recommended |
| Disk | 10 GB+ (more if storing large exfil volumes) |

### Install steps

```bash
# 1. Clone the repository
git clone https://github.com/yourorg/grevikt /opt/grevikt
cd /opt/grevikt

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Build the frontend (one-time)
cd frontend && npm install && npx vite build && cd ..

# 4. First run — creates the database, generates keys
python start.py
```

On first run, Grevikt creates `data/grevikt.db`, generates the signing keys, and starts listening on port 8000 by default.

The default owner account credentials are printed to stdout on the very first start. **Copy them immediately** — they are not shown again.

### Running as a systemd service

```bash
cat > /etc/systemd/system/grevikt.service << 'EOF'
[Unit]
Description=Grevikt C2
After=network.target

[Service]
WorkingDirectory=/opt/grevikt
ExecStart=/usr/bin/python3 start.py
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now grevikt
```

View logs: `journalctl -u grevikt -f`

### TLS / HTTPS

**Option A — Cloudflare Tunnel** (no exposed ports, no certificates)

Traffic flows: browser/implant → Cloudflare edge → cloudflared daemon → localhost:8000.

```bash
curl -L --output cloudflared.deb \
  https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
sudo dpkg -i cloudflared.deb
cloudflared tunnel login
cloudflared tunnel create grevikt
cloudflared tunnel route dns grevikt your-c2-domain.com
```

Configure `~/.cloudflared/config.yml`:

```yaml
tunnel: <TUNNEL_ID>
credentials-file: /root/.cloudflared/<TUNNEL_ID>.json
ingress:
  - hostname: your-c2-domain.com
    service: http://localhost:8000
  - service: http_status:404
```

```bash
cloudflared service install
systemctl enable --now cloudflared
```

**Option B — Nginx reverse proxy**

Run Grevikt behind Nginx with a Let's Encrypt certificate:

```bash
sudo apt install nginx certbot python3-certbot-nginx
sudo certbot --nginx -d your-c2-domain.com
```

Nginx config for proxying to Grevikt (port 8000) with WebSocket support:

```nginx
server {
    listen 443 ssl;
    server_name your-c2-domain.com;

    ssl_certificate /etc/letsencrypt/live/your-c2-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-c2-domain.com/privkey.key;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 3600;
    }
}
```

### Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_PATH` | `data/grevikt.db` | Path to the SQLite database file |
| `GREVIKT_PORT` | `8000` | Port the backend listens on |
| `GREVIKT_HOST` | `0.0.0.0` | Bind address |
| `GREVIKT_ROLE` | `hub` | Set to `spoke` on spoke nodes |
| `SPOKE_ID` | `spoke-default` | Unique ID for this spoke node |
| `SPOKE_HUB_URL` | — | WebSocket URL of the hub (`ws://` or `wss://`) |
| `SPOKE_SECRET` | — | Shared HMAC secret between hub and all spokes |
| `SPOKE_PUBLIC_URL` | — | Public-facing base URL of this spoke |

### Updating

```bash
cd /opt/grevikt
git pull
pip install -r requirements.txt
cd frontend && npm install && npx vite build && cd ..
systemctl restart grevikt
```

Database migrations run automatically on startup — no manual steps needed.

### Backup

**Admin → Backups** backs up the database. For a full backup including exfil files:

```bash
# Stop the service (or use WAL checkpoint first)
systemctl stop grevikt
tar -czf grevikt-backup-$(date +%Y%m%d).tar.gz /opt/grevikt/data/
systemctl start grevikt
```

The `data/` directory contains the database, exfil files, chat attachments, and built gate binaries.

---

---

## Roles and access levels

Grevikt uses five roles. Every non-user role gets access to the main C2 interface.

| Role | Level | Can access |
|------|-------|-----------|
| **user** | 0 | Nothing — blocked at login |
| **support** | 1 | C2 sessions (read-only view), session feed, recon |
| **operator** | 2 | Full C2 — sessions, build, delivery, settings |
| **admin** | 3 | Everything operators have + user management, forced settings, audit log |
| **owner** | 4 | Everything + license management, server config, backups, server stop |

Role is assigned at invite time and can be changed at any time by any **admin** or **owner**.

---

## Users

### Creating a user

Go to **Admin → USERS → Invite**. Fill in the username, email (optional), initial password, and role. The user can be required to change their password on first login.

Alternatively, generate an **invite link** — the user sets their own password on first access.

![Screenshot: User invite modal](placeholder)

### Managing users

The user table shows all accounts with their role, last login, status (active / suspended), and session count.

From the row actions you can:
- **Edit** — change role, reset password, force password change, edit profile
- **Suspend / Activate** — suspended users are blocked at login but their data is preserved
- **Delete** — permanently removes the account; their sessions become unowned but remain in the database
- **Impersonate** — log in as this user without their password (owner only). A banner is shown during impersonation. All actions are attributed to the impersonated account in the audit log but flagged with the impersonator's ID.
- **Export** — download all data attributed to this user (sessions, exfil, builds) as a ZIP archive

### Password policy

**Admin → SECURITY → Password Policy** lets you enforce minimum requirements across all accounts:

| Setting | Description |
|---------|-------------|
| **Min length** | Minimum character count |
| **Require uppercase** | At least one A–Z |
| **Require number** | At least one 0–9 |
| **Require special** | At least one symbol |
| **Max age (days)** | Force password change after N days. 0 = no expiry. |
| **History depth** | Prevent reuse of the last N passwords. |

---

## Forced obfuscation

**Admin → BUILD POLICY → Forced Obfuscation** lets you lock obfuscation settings across all operator builds. Operators cannot disable a forced option — the UI shows a `FORCED` badge and the field is disabled.

![Screenshot: Forced obfuscation panel in Admin](placeholder)

Options that can be forced:

| Option | What it locks |
|--------|--------------|
| **Obfuscation enabled** | Forces the master obfuscation toggle on |
| **CFG Flattening** | Forces LLVM CFG pass |
| **Bogus Control Flow** | Forces LLVM bogus-cf pass |
| **MBA Substitution** | Forces LLVM MBA pass |
| **String Obfuscation** | Forces LLVM string encryption |
| **API Hashing** | Forces Win32 API hash resolution |
| **PE Crypter** | Forces the crypter wrapper |

Set each to **on** (force enabled), **off** (force disabled), or **unset** (operator chooses). Click **Save Policy** to apply. Running sessions are not affected — the policy applies to new builds.

---

## Download restrictions

**Admin → BUILD POLICY → Download Restrictions** controls whether operators can download built payloads.

| Setting | Effect |
|---------|--------|
| **Allow download** | Operators can download build output directly from the Build page |
| **Stage only** | Operators can only stage via the Gate — no direct binary download |
| **Block all** | Builds run but neither download nor staging is available |

This is useful in environments where the operator machine should never hold a payload file.

---

## API keys

**Admin → API KEYS** manages server-level API keys for automation and integrations. Each key has:

- A **name** (for identification in the audit log)
- **Scopes**: read-only (`sessions:read`, `exfil:read`) or write (`builds:write`, `commands:write`) — keys can be scoped to specific subsystems
- **Expiry**: optional expiry date
- **Status**: active / revoked

```bash
# Example: authenticate with an API key
curl -H "X-API-Key: gk_..." https://your-backend/api/sessions
```

Keys are shown once on creation — store them securely. To rotate a key, delete it and create a new one.

---

## Audit log

**Admin → AUDIT LOG** records every sensitive action with timestamp, actor, action type, target, and IP address. The log is append-only — no action can remove an audit entry.

Filterable by: user, action type, date range, IP.

Exportable as CSV or JSON from the toolbar.

![Screenshot: Audit log table](placeholder)

Key actions logged:

| Action | Triggered by |
|--------|-------------|
| `login` / `logout` | User auth events |
| `build_create` | Every implant compile |
| `build_delete` | Build deletion (implant deauthorized) |
| `command_send` | Every command sent to a session |
| `user_create` / `user_delete` | Account management |
| `role_change` | Role change on any account |
| `policy_update` | Forced obfuscation or download restriction changes |
| `impersonate_start` / `end` | Impersonation sessions |
| `server_stop` | Server shutdown |
| `backup_create` / `restore` | Backup operations |

---

## Backups

**Admin → BACKUPS** lets you create, download, and restore database backups.

- **Create backup**: snapshots the current database to a timestamped file
- **Download**: download any backup file
- **Restore**: restores from a selected backup — **this overwrites all current data**
- **Upload**: upload an external backup file to restore from

Backups include all sessions, exfil data, builds, users, and settings. They do NOT include Gate binaries or files on disk beyond the database.

**Retention**: configure automatic cleanup in **Admin → AUDIT RETENTION**. Set a max number of days to keep audit entries; entries older than the threshold are deleted on the next scheduled run.

---

## Two-factor authentication

Each operator manages 2FA in their own **Settings → SECURITY** panel. As an admin, you can:

- **Reset 2FA** for a user from the user management panel (disables their 2FA — they must re-enrol)
- **Require 2FA** globally from **Admin → SECURITY** — any account without 2FA enrolled is blocked from login

---

## Server configuration

**Admin → SERVER CONFIG** (owner only):

| Setting | Description |
|---------|-------------|
| **Registration mode** | Open (anyone can register), invite-only, or closed |
| **Session timeout** | JWT expiry duration |
| **Rate limits** | Login attempt rate limits |
| **Geo-block** | Block or allow logins by country |
| **IP allowlist** | Restrict admin routes to specific CIDRs |

---

## Operator groups

Groups let you organise operators and assign sessions or builds to a team.

**Admin → GROUPS → Create Group** — set name and add members. Sessions can be pinned to a group; only group members (and admins) see those sessions. Useful for multi-team engagements where each team should only see their own targets.

---

## Emergency controls

- **Admin → EMERGENCY → Kill All Sessions** — immediately terminates all active C2 connections and wipes the in-memory session state. Does not delete stored exfil data. Use if the backend is compromised or during an incident.
- **Admin → SERVER STOP** (owner only) — gracefully shuts down the Grevikt process. If running as a systemd service, the service is disabled first.

---

## Hub / Spoke — distributed multi-VPS setup

Grevikt supports a hub/spoke architecture that lets you spread implant listeners across multiple VPS machines while keeping all operator UI, builds, and the database on a single hub. Each spoke connects back to the hub over a persistent WebSocket and forwards session events, exfil metadata, and shell output in real time.

### When to use this

- Your VPS has per-month bandwidth, disk, RAM, or CPU limits and you want to distribute the load
- You want listeners in different geographic regions or ASNs
- You want to isolate implant traffic from the operator-facing server

### Architecture overview

| Component | Hub | Spoke |
|-----------|-----|-------|
| Operator UI | ✅ | — |
| Database | ✅ primary | local cache only |
| Builds | ✅ | — |
| Implant listeners | — | ✅ |
| Exfil file storage | — | ✅ local disk |
| Forwards metadata to hub | — | ✅ via WebSocket |

Exfil **files** never transit the hub. Only metadata (filename, tag, size, session ID) is forwarded. When an operator downloads an exfil file, their browser fetches it directly from the spoke using a short-lived signed token — hub bandwidth is not used.

### Hub setup

No special configuration required. The hub runs Grevikt normally. You can set `GREVIKT_ROLE=hub` explicitly, or omit it — hub is the default.

```bash
python start.py
```

The hub exposes `/ws/spoke` for spoke connections and `/api/spokes` for the admin panel.

### Spoke setup

Clone the same Grevikt repo on the spoke VPS, install requirements, then run with these environment variables:

```bash
GREVIKT_ROLE=spoke \
SPOKE_ID=nyc-1 \
SPOKE_HUB_URL=ws://HUB_IP:8000/ws/spoke \
SPOKE_SECRET=your_long_random_shared_secret \
SPOKE_PUBLIC_URL=http://SPOKE_IP:8000 \
python start.py
```

| Variable | Description |
|----------|-------------|
| `GREVIKT_ROLE` | Must be `spoke` |
| `SPOKE_ID` | Unique name for this node — shows in admin panel (e.g. `eu-west`, `nyc-1`) |
| `SPOKE_HUB_URL` | WebSocket URL of the hub. Use `wss://` if hub has TLS |
| `SPOKE_SECRET` | Shared secret for authentication — same value on hub and all spokes. Use a long random string |
| `SPOKE_PUBLIC_URL` | Public-facing base URL of this spoke. Operators' browsers use this to download exfil files directly |

### Running multiple spokes

Each spoke machine gets its own `SPOKE_ID` and `SPOKE_PUBLIC_URL`. All of them point at the same `SPOKE_HUB_URL` and use the same `SPOKE_SECRET`.

```
Hub:      GREVIKT_ROLE=hub (default)
Spoke 1:  SPOKE_ID=nyc-1   SPOKE_PUBLIC_URL=http://45.33.x.x:8000
Spoke 2:  SPOKE_ID=eu-1    SPOKE_PUBLIC_URL=http://139.59.x.x:8000
Spoke 3:  SPOKE_ID=sgp-1   SPOKE_PUBLIC_URL=http://128.199.x.x:8000
```

All appear in **Admin → Spokes** with online/offline status, session count, and last-seen time.

### How sessions and exfil work

1. An implant connects to a spoke listener. The spoke creates the session locally and forwards a `session_new` event to the hub over the WebSocket.
2. The hub registers the session in the main database with a `spoke_id` field. It appears in the operator UI with an indigo spoke badge showing which node it's on.
3. When the operator sends a command, the hub routes it down to the correct spoke which delivers it to the implant.
4. Exfil files are written to the spoke's disk at `data/exfil/`. The spoke forwards metadata to the hub. The hub generates a signed token for the operator to download the file directly from the spoke.
5. If a spoke disconnects, its sessions are marked offline on the hub. When it reconnects, sessions resume automatically.

### Security notes

- The `SPOKE_SECRET` authenticates spokes to the hub. Choose a strong random value (32+ characters). Anyone with this secret can register a fake spoke.
- Currently one secret is shared across all spokes. If you need per-spoke revocation (e.g. one spoke is seized), this requires a small backend change to store per-spoke secrets in the database — contact the owner to implement this before running production spokes for separate clients.
- `SPOKE_PUBLIC_URL` must be reachable by operator browsers for exfil downloads. If the spoke is behind a firewall, open only the necessary port. The file endpoint (`/api/exfil/spoke-file/`) validates an HMAC token on every request — direct access without a valid token is rejected.
- Spoke nodes do not serve the operator UI. The frontend exists on the spoke but there is no reason to expose it publicly.

### Monitoring

**Admin → Spokes** shows all registered spokes. A spoke is marked **online** only while its WebSocket connection to the hub is active. A spoke that has never connected appears after its first successful connection.

To check spoke logs, SSH into the spoke VPS and inspect the Grevikt process output directly.
"""




@router.get("/help")
async def get_admin_help(request: Request):
    user = get_request_user(request)
    if not user or get_role_level(user.get("role", "")) < get_role_level("admin"):
        raise HTTPException(status_code=403, detail="Forbidden")
    return JSONResponse({"content": _ADMIN_HELP_MD})




@router.get("/health")
async def admin_health(request: Request):
    await _require_role(request, "support")
    from ...state import active_listeners, live_ws_clients
    import os as _os

    # DB health
    db_ok = True
    db_size_mb = 0.0
    try:
        from ...database import DB_PATH as _db_path
        db_size_mb = round(_os.path.getsize(_db_path) / 1e6, 2)
    except Exception:
        db_ok = False

    listeners_up = sum(1 for l in active_listeners.values() if l.get("status") == "up")
    listeners_total = len(active_listeners)

    return {
        "db_ok": db_ok,
        "db_size_mb": db_size_mb,
        "ws_connections": len(live_ws_clients),
        "listeners_up": listeners_up,
        "listeners_total": listeners_total,
    }


# ── Metasploit management (owner only) ──────────────────────────────────────
