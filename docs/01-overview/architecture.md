---
tags: [grevikt, overview]
---

# Architecture

## System Overview

Grevikt is a client-server C2 framework. The **server** is a Python/FastAPI application. **Implants** connect back to it over TCP (direct), HTTPS, WebSocket, DNS, ICMP, SMB, or a dead-drop mechanism. An optional **gate relay** (Go binary) acts as a forward proxy — implants connect to the gate, the gate forwards to the hub.

![architecture_1](../assets/diagrams/architecture_1.svg)

---

## Component Map

| Component | Location | Purpose |
|---|---|---|
| FastAPI app | `backend/app.py` | HTTP + WebSocket server, middleware, router mounts |
| Global state | `backend/state.py` | In-memory session dict, live WS clients, broadcast |
| Session types | `backend/sessions.py` | `ShellSession`, `ExfilSession` dataclasses |
| Stream encryption | `backend/transport.py` | `XorStream`, `AesCtrStream` wrappers |
| Auth | `backend/auth.py` + `totp.py` | JWT HS256, bcrypt, TOTP/HOTP |
| Database | `backend/database.py` | aiosqlite, 40+ tables, all query functions |
| TCP listener | `backend/listeners.py` | Exfil TCP handler, shell TCP handler |
| Alt listeners | `backend/listeners_*.py` | DNS/WS/ICMP/SMB/deaddrop transports |
| Build codegen | `backend/codegen/` | Jinja2 template rendering + gcc compilation |
| Templates | `templates/` | C/C++/Java/Zig Jinja2 source templates |
| Gate relay | `backend/relay/gate/` | Go binary — authenticates implant connections |
| Frontend | `frontend/src/` | Svelte 4 SPA, built to `frontend_dist/` |
| Exfil viewer | `grevikt-exfil-viewer.html` | Standalone HTML viewer for exfil ZIP archives |

---

## Data Flows

### Session Connect (TCP exfil)

![architecture_2](../assets/diagrams/architecture_2.svg)

### Build Flow

![architecture_3](../assets/diagrams/architecture_3.svg)

### Exfil File Receive

![architecture_4](../assets/diagrams/architecture_4.svg)

---

## Role Hierarchy

```
owner  →  admin  →  operator  →  support  →  user
  4           3           2           1          0
```

`ALL_ADMIN_ROLES = {"support", "operator", "admin", "owner"}` — these bypass most user-facing restrictions.

---

## Campaign Scoping

Sessions and builds inherit a `campaign_id` from the build's creator's `active_campaign_id` at build time. Non-admin operators only see sessions/builds in their active campaign (or unassigned ones with `campaign_id = NULL`).

![architecture_5](../assets/diagrams/architecture_5.svg)

---

## Hub/Spoke Cluster

Multiple Grevikt instances can run in a hub/spoke topology:
- **Hub**: full UI + admin, receives forwarded sessions from spokes via `WSS /ws/spoke`
- **Spoke**: listeners only (`GREVIKT_ROLE=spoke`), forwards sessions to hub

Spoke nodes send events upstream via `spoke_client.py`. The hub maps spoke sessions into its own `shell_sessions` dict.
