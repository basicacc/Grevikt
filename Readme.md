<div align="center">

# Grevikt

**Self-hosted command-and-control platform for security testing, red-team labs and adversary emulation.**

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Node](https://img.shields.io/badge/Node-20%2B-339933?logo=node.js&logoColor=white)
![CI](https://github.com/basicacc/Grevikt/actions/workflows/ci.yml/badge.svg)

<img src="screenshots/sessions.png" alt="Grevikt session view" width="100%">

</div>

Grevikt is a self-hosted command-and-control platform for security testing, red-team labs and adversary emulation. It has a web console, a multi-platform implant builder, several C2 transports and relays, and an offline exfil archive viewer.

## Screenshots

<table>
  <tr>
    <td width="50%"><img src="screenshots/build.png" alt="Implant builder"></td>
    <td width="50%"><img src="screenshots/exploit.png" alt="Exploit and Metasploit console"></td>
  </tr>
  <tr>
    <td width="50%"><img src="screenshots/admin.png" alt="Admin overview"></td>
    <td width="50%"><img src="screenshots/api.png" alt="API explorer"></td>
  </tr>
  <tr>
    <td width="50%"><img src="screenshots/docs.png" alt="In-app documentation"></td>
    <td width="50%"><img src="screenshots/login.png" alt="Login screen"></td>
  </tr>
</table>

## Features

- Web console built with Svelte, served by the FastAPI backend
- Implant builds for Linux, Windows, macOS, Android and iOS
- Transports: TCP, HTTP(S), WebSocket, DNS, SMB, ICMP, SaaS relay, and fallback cycling
- Modules for shell, recon, process injection, persistence, keylogging, credential collection, screenshots, clipboard, audio, camera, file exfil, desktop streaming, privilege escalation, anti-forensics and more
- Relay bots for Telegram and Discord, plus gate/tunnel support
- Malleable HTTP profiles, payload encryption, obfuscation options and per-build signed command verification
- Exploit and Metasploit integration with a tunnel over the C2 channel
- Operations tools: campaigns, loot, timeline, exfil archive, schedules and playbooks
- Admin controls: roles, licenses, invites, TOTP 2FA, audit logs, backups, notifications, kill switch and server config
- Offline exfil viewer: `docs/grevikt-exfil-viewer.html` (single file, no network)
- Docker, systemd and reverse-proxy deployment samples

## Requirements

- Linux host (x86_64) with Python 3.12+ and Node.js 20+
- `gcc` for Linux builds and `mingw-w64` for Windows builds
- Optional per target: `musl` toolchains, `osxcross`/macOS SDK, Android SDK + JDK for Android builds
- Optional: Metasploit Framework (`MSF_PATH`) for exploit/console features

## Quick Start

```bash
git clone https://github.com/basicacc/Grevikt.git grevikt
cd grevikt
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
cp .env.example .env
# edit .env: set SERVER_DOMAIN, GREVIKT_ADMIN_PASSWORD, JWT_SECRET, relay tokens
./venv/bin/python start.py --rebuild --no-ssl --port 8000
```

Open `http://localhost:8000`.

On first start the backend creates one owner account:

- Username: `GREVIKT_ADMIN_USERNAME` (default `admin`)
- Password: `GREVIKT_ADMIN_PASSWORD`, or a random password printed once in the console if the variable is empty

Change the password after login and enable TOTP in Settings.

## Docker

```bash
cp .env.example .env
docker compose up -d --build
```

The compose file exposes the web/API port, shell listener, exfil listener and the SOCKS listener. Persistent data goes in `./data`, `./output` and `./exfil`.

## Configuration

See `.env.example` and `deploy/.env.example` for all variables. The most important ones:

| Variable | Default | Description |
|---|---|---|
| `DATABASE_PATH` | `data/grevikt.db` | SQLite database path |
| `JWT_SECRET` | auto | Auth signing secret; set it for stable sessions |
| `SERVER_DOMAIN` | empty | Public host used for generated build URLs |
| `GREVIKT_ADMIN_USERNAME` | `admin` | Initial owner username |
| `GREVIKT_ADMIN_PASSWORD` | random | Initial owner password |
| `GREVIKT_DNS_PORT` | `5353` | UDP port for the DNS transport listener |
| `GREVIKT_DNS_DOMAIN` | `c2.example.com` | Domain suffix accepted by the DNS listener |
| `GREVIKT_COOKIE_SECURE` | auto | Force `Secure` session cookies on or off |
| `DECOY_URL` | `https://www.google.com` | Redirect for unauthenticated visitors |
| `DISCORD_RELAY_BOT_TOKEN`, `TELEGRAM_RELAY_BOT_TOKEN` | empty | Optional relay bots |

DNS transport on a non-root host uses a high port (default `5353`); port `53` needs root. Set `GREVIKT_DNS_PORT` and `GREVIKT_DNS_DOMAIN` before starting the server, then use the same port and domain in the build form or build API.

## Building Implants

Builds run from the **Build** page or `POST /api/build`. The API request format and options are documented in `docs/04-build-pipeline/` and `docs/03-routes/build-routes.md`.

Toolchain checks:

```bash
./venv/bin/python scripts/build_matrix.py --full
./venv/bin/python scripts/build_matrix.py --render-only --full
```

Large optional toolchains and staged payloads are not stored in git. Use `./scripts/assets.sh pack` and `./scripts/assets.sh unpack` to move them between machines. Android builds need the Android SDK, and macOS builds need an osxcross toolchain with an SDK.

## Tests

```bash
./venv/bin/python -m pytest tests -q
./venv/bin/python scripts/scan_secrets.py --all
cd frontend && npm run build
```

The pre-commit hook in `.githooks/pre-commit` blocks commits containing secrets. Enable it with:

```bash
git config core.hooksPath .githooks
```

## Deployment

- `deploy/grevikt.service` — systemd unit (edit paths/user before installing)
- `scripts/start.sh`, `scripts/stop.sh`, `scripts/restart.sh`, `scripts/status.sh`, `scripts/logs.sh` — local service helpers
- `scripts/deploy.sh`, `scripts/update.sh` — pull/build/restart helpers

## Offline Exfil Viewer

Open `docs/grevikt-exfil-viewer.html` directly in a browser. It inlines all JavaScript and works with no network access. Export a session archive from the Exfil page, then drop the ZIP onto the viewer.

## Documentation

- `docs/01-overview/` — architecture and quickstart
- `docs/02-backend/` — backend internals
- `docs/03-routes/` — HTTP API reference
- `docs/04-build-pipeline/` — builders and payload toolchains
- `docs/05-implant-templates/` — implant templates
- `docs/07-tools/` — tools and deployment
- `frontend/public/help/` — in-app user guide

## Credits

Thanks to Toğrul Şirəliyev for development help and support.

## License

MIT — see `LICENSE`.

Use Grevikt only on systems you own or are explicitly authorized to test. You are responsible for complying with the laws and rules that apply to you.
