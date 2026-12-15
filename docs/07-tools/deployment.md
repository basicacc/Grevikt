---
tags: [grevikt, deployment]
---

# Deployment Guide

---

## Requirements

| Component | Min Version | Notes |
|---|---|---|
| Python | 3.11+ | For asyncio/aiosqlite |
| pip packages | see `requirements.txt` | |
| Node.js | 18+ | For frontend build only |
| gcc / g++ | any | For Linux implant compilation |
| x86_64-w64-mingw32-gcc | any | For Windows cross-compilation |
| Java SDK | 11+ | For Android compilation |
| Android SDK | API 21+ | For Android build tools |
| osxcross | — | For macOS builds (optional) |
| OLLVM | — | For obfuscated builds (optional) |

---

## Environment Variables

Create `.env` from `.env.example`:

| Variable | Required | Description |
|---|---|---|
| `JWT_SECRET` | no | JWT signing secret (generate with `openssl rand -hex 32`) |
| `SERVER_DOMAIN` | yes | Public hostname (e.g., `c2.example.com`) |
| `DATABASE_PATH` | no | SQLite path (default `data/grevikt.db`) |
| `EXFIL_DIR` | no | Exfil storage (default `data/exfil/`) |
| `OUTPUT_DIR` | no | Build output (default `data/output/`) |
| `IS_SPOKE` | no | `1` = spoke node, `0` = hub (default `0`) |
| `SPOKE_ID` | no | Spoke id |
| `SPOKE_SECRET` | no | Shared secret for hub/spoke auth |
| `SPOKE_HUB_URL` | no | Hub WebSocket URL (spoke mode) |
| `SPOKE_PUBLIC_URL` | no | Public URL of this spoke |
| `ANDROID_HOME` | no | Android SDK path |
| `ANDROID_NDK_ROOT` | no | Android NDK path |
| `OSXCROSS_ROOT` | no | osxcross installation |

---

## Initial Setup

```bash
# 1. Install Python deps
pip install -r requirements.txt

# 2. Build frontend
cd frontend && npm install && npm run build && cd ..

# 3. Create .env
cp .env.example .env
# Edit .env with your values

# 4. Start server
python start.py --no-ssl --port 8000

# Or with TLS enabled:
python start.py --port 443 --ssl-cert /path/to/cert.pem --ssl-key /path/to/key.pem
```

---

## Docker

```bash
cp .env.example .env
docker compose up -d --build
```

The compose file publishes ports `8000`, `4444`, `4445` and `1080`, and mounts `./data`, `./output` and `./exfil`.

---

## Database

SQLite at `data/grevikt.db`. Created automatically on first run with all tables.

WAL mode enabled: `PRAGMA journal_mode=WAL` allows concurrent reads during writes.

**First admin account**: created automatically when no admin exists:
- Username: `GREVIKT_ADMIN_USERNAME` (default `admin`)
- Password: `GREVIKT_ADMIN_PASSWORD`, or a random password printed once to stdout when unset
- Change it after first login

---

## Port Layout

| Port | Protocol | Purpose |
|---|---|---|
| `8000` | HTTP or HTTPS | Main web server (API + UI). `start.py` uses this by default; add `--no-ssl` only behind a TLS proxy |
| `4444` | TCP | Shell listener (implant TCP transport) |
| `4445` | TCP | Exfil listener (implant exfil channel) |
| `8765` | WSS | WebSocket implant transport |
| `53` | UDP | DNS implant transport. The port is a build setting (`dns_port`), so a gate can use any free port |
| raw ICMP | ICMP | ICMP implant transport. Needs root on the server |
| `4455` | TCP | SMB / dead-drop transport. Windows targets only |

TCP ports 4444/4445 can be changed in the C2 listener config. DNS and ICMP need elevated privileges.

**The implant wire protocol is always TLS.** The build enables TLS for every host, including loopback (`HT_SSL 1`). There is no plaintext HTTP implant path.

---

## Cloudflare Tunnel

This is tested on this host. A named tunnel points the public host name at the local app, and Cloudflare terminates TLS.

`/etc/cloudflared/config.yml`:

```yaml
tunnel: <tunnel-uuid>
credentials-file: /etc/cloudflared/<tunnel-uuid>.json
protocol: http2

ingress:
  - hostname: c2.example.com
    service: http://localhost:8000
  - service: http_status:404
```

```bash
sudo systemctl enable --now cloudflared
curl -sk -o /dev/null -w '%{http_code}\n' https://c2.example.com/healthz   # 200
```

**Quick tunnel** (no account, for a short test):

```bash
cloudflared tunnel --url http://127.0.0.1:8000 --no-autoupdate
```

It prints a `https://<random>.trycloudflare.com` URL. A quick tunnel has no uptime guarantee and needs an account in current Cloudflare versions; if the URL answers 404 at the edge, use a named tunnel as above.

Behind a tunnel, keep `--no-ssl` on `start.py`: Cloudflare sends plain HTTP to `localhost:8000`, and the browser still gets HTTPS.

---

## Hub/Spoke Deployment

### Hub Node

```bash
IS_SPOKE=0 python -m uvicorn backend.app:app ...
```

Register a spoke via admin panel → Spokes → Register Spoke. Note the returned `spoke_id` and `secret_token`.

### Spoke Node

Spoke nodes only run listeners (TCP, HTTP, etc.) and forward sessions to hub.

```bash
IS_SPOKE=1
SPOKE_ID=spoke-1
SPOKE_SECRET=<shared-secret>
SPOKE_HUB_URL=wss://hub.example.com/ws/spoke
python -m uvicorn backend.app:app ...
```

Spokes don't serve the web UI; only the hub has the operator interface.

---

## Gate Relay

The gate relay (`backend/relay/gate/`) is a Go binary that authenticates implant connections and forwards them to the C2.

```bash
cd backend/relay/gate
go build -o grevikt-gate .
./grevikt-gate \
  --c2-host 127.0.0.1 \
  --c2-port 4444 \
  --listen-port 4444 \
  --token <gate_token>
```

Gate tokens are generated in the admin panel → Gates. The gate acts as a TCP proxy with token authentication: the implant sends a `GATE` magic header + token before the SEAL handshake.

---

## Backup

Automatic scheduled backups are configured in admin → Server Config:

| Key | Description |
|---|---|
| `backup_enabled` | `1` to enable |
| `backup_interval_hours` | How often to back up |
| `backup_dest` | Local path, `s3://bucket/path`, or `sftp://user@host/path` |
| `backup_encrypt_key` | AES key for backup encryption |

Manual backup: `POST /api/admin/backup` (admin only).

---

## Detection reporting

Detection is AV/EDR result reporting. It has no admin page.
The API accepts reports from a build and returns stats:

```
POST /api/detections/report   {build_id, edr_name, detected, edr_version, os_version}
GET  /api/detections/stats    ?edr_name=&target_os=&days=90
```

Rows are stored in the `detection_events` table.

---

## Maintenance Mode

Enable via admin → Server Config → `maintenance_mode = 1`.

Non-admin users see a configurable message and cannot log in until disabled.
