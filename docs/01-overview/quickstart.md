---
tags: [grevikt, overview, deployment]
---

# Quickstart

## Prerequisites

```bash
# Python 3.11+
# Node.js 18+ (frontend build)
apt install gcc-mingw-w64 gcc-mingw-w64-x86-64   # Windows targets
apt install gcc                                   # Linux targets
apt install musl-tools                            # static Linux builds (optional)
# Android: android-ndk, openjdk-17, gradle
# macOS: osxcross
```

## First run

```bash
git clone <repo>
cd Grevikt
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cd frontend && npm install && npm run build && cd ..

cp .env.example .env    # if the file is missing, create .env with the variables below
```

### Start it

```bash
# Plain HTTP on 8000. Use this when a TLS-terminating proxy sits in front.
venv/bin/python3 start.py --no-ssl --port 8000

# HTTPS directly, with your own certificate
venv/bin/python3 start.py --port 443 --ssl-cert cert.pem --ssl-key key.pem

# Local only
venv/bin/python3 start.py --no-ssl --port 8000 --local
```

`start.py` arguments: `--host`, `--port` (default 443), `--ssl-cert`, `--ssl-key`,
`--no-ssl`, `--local`, `--rebuild`.

Check it is up:

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/healthz    # 200
```

### Run it as a service

```bash
sudo systemctl enable --now grevikt
sudo systemctl status grevikt
```

## Cloudflare Tunnel (tested)

Named tunnel, TLS ends at Cloudflare:

`/etc/cloudflared/config.yml`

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

With the tunnel in place, the app stays on `--no-ssl --port 8000`.
The browser and the implants still speak HTTPS.

Quick tunnel, for a short test only:

```bash
cloudflared tunnel --url http://127.0.0.1:8000 --no-autoupdate
```

It prints `https://<random>.trycloudflare.com`. Quick tunnels have no uptime
promise. If the URL answers 404 at the edge, use a named tunnel.

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `DATABASE_PATH` | `data/grevikt.db` | SQLite file |
| `JWT_SECRET` | auto | HS256 secret. Persist it |
| `SERVER_DOMAIN` | `""` | Public host name |
| `DECOY_URL` | `https://www.google.com` | Redirect for unknown requests |
| `GREVIKT_ADMIN_USERNAME` | `admin` | Initial owner username |
| `GREVIKT_ADMIN_PASSWORD` | random | Initial owner password; random and printed once if empty |
| `GREVIKT_DNS_PORT` | `5353` | DNS transport listener port |
| `GREVIKT_DNS_DOMAIN` | `c2.example.com` | DNS transport domain |
| `GREVIKT_ROLE` | `hub` | `hub` or `spoke` |
| `SPOKE_ID` | `spoke-default` | Spoke ID |
| `SPOKE_HUB_URL` | `""` | `wss://hub.example.com/ws/spoke` |
| `SPOKE_SECRET` | `""` | Shared hub/spoke secret |
| `SPOKE_PUBLIC_URL` | `""` | Public URL of this spoke |
| `DEV_DIRECT_CONNECT` | `0` | `1` skips the gate token check. Dev only |

## Default admin

On the first start the database seeds one owner account:

- User: `GREVIKT_ADMIN_USERNAME` (default `admin`)
- Password: `GREVIKT_ADMIN_PASSWORD` or a generated one printed once in the console

Change the password at the first login. Turn on TOTP in Settings.

## Ports

| Port | Protocol | Use |
|---|---|---|
| `8000` | HTTP/HTTPS | API and UI |
| `4444` | TCP | Shell listener |
| `4445` | TCP | Exfil listener |
| `8765` | WSS | WebSocket transport |
| `53` | UDP | DNS transport (port is a build setting) |
| raw ICMP | ICMP | ICMP transport. Server needs root |
| `4455` | TCP | SMB / dead drop. Windows targets only |

## Transport note

The implant wire protocol is always TLS. A build enables TLS for every host,
including loopback. The transports differ in how the bytes travel
(HTTPS, WSS, DNS, ICMP, SMB), not in whether they are encrypted.

Every implant needs a build token. The server issues it at build time and stores
it in the database, so tokens survive a restart.

## Directory layout

```
Grevikt/
├── backend/          Python source
│   ├── codegen/      build pipeline
│   ├── db/           database modules
│   └── routes/       FastAPI handlers
├── templates/        Jinja2 C/Java implant templates
├── frontend/         Svelte source
├── frontend_dist/    built UI, served by FastAPI
├── data/             SQLite database
├── exfil/            received files
├── output/           built binaries
└── docs/             this documentation
```

## Docker

`Dockerfile` and `docker-compose.yml` are in the repo root.

```bash
docker compose up -d
```

## Open the UI

Go to `https://<your-server>/`. The SPA loads from `frontend_dist/index.html`.
Login is `#/login`, the dashboard is `#/dashboard`. Routing is hash based.
