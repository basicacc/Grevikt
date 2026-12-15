---
tags: [grevikt, frontend]
---

# Frontend Overview

Svelte 4 SPA built with Vite. Built to `frontend_dist/` and served as static files by FastAPI.

---

## Tech Stack

| Item | Version |
|---|---|
| Framework | Svelte 4 |
| Bundler | Vite |
| Output | `frontend_dist/` |
| Theme | Custom CSS with obsidian/dark theme |
| ZIP processing | zip.js (browser-side archive streaming) |

Build: `npm run build` in `frontend/`

Dev: `npm run dev` (Vite dev server, proxies API to localhost:443)

---

## Routing

Hash-based routing (`window.location.hash`):

| Route | Page | Description |
|---|---|---|
| `#/login` | `LoginPage` | Login form |
| `#/` | `OpsPage` | Main operations dashboard |
| `#/build` | `BuildPage` | Implant builder |
| `#/exploit` | `ExploitPage` | Exploit tools, lure generator, topology |
| `#/c2` | `C2Page` | C2 listener configuration |
| `#/admin` | `AdminPage` | Admin panel |
| `#/settings` | `SettingsPage` | User settings, API keys, notifications |
| `#/badusb` | `BadUSBPage` | BadUSB script generator |
| `#/api-docs` | `ApiDocsPage` | Interactive API documentation |
| `#/help` | `HelpPage` | Help / quick reference |

Route changes update `route` store; `App.svelte` switches the active page component.

---

## Pages

### OpsPage (`OpsPage.svelte`)

Main operator view. Tabs:

| Tab | Content |
|---|---|
| SESSIONS | Session list, session detail panel |
| EXFIL | Exfil file browser, session tree, ZIP viewer |
| LOOT | Structured loot (credentials, cookies, etc.) |
| CHAT | Team chat |
| TOPOLOGY | D3 network graph of C2 → gates → sessions |

Session panel features:
- Command palette (send any module command)
- Shell terminal (WebSocket `/ws/shell/{id}`)
- Screenshot viewer (live refresh)
- Keylog viewer
- Watch mode (WS `/ws/watch/{id}`)
- Shadow desktop (WS `/ws/shadow/{id}`)
- RDP/VNC launcher
- Session tags, notes, scheduled commands
- Campaign assignment

### BuildPage (`BuildPage.svelte`)

Implant build wizard. Major sections:
- Target OS/arch/libc
- Transport config (host, port, protocol, fallbacks)
- Module selection with per-module options
- Obfuscation toggles (OLLVM, string encrypt, PE crypter, etc.)
- Execution config (persistence, format, hidden mode)
- Disguise config (version info, icon, code-sign donor)
- Android config (package, cover template, NDK, DEX encrypt)
- P2P config
- Offline buffer config

Reads `GET /api/build/restrictions` on load to pre-fill defaults and disable unavailable options.

### ExploitPage (`ExploitPage.svelte`)

Three sub-tabs:
- **Lures**: generate malicious Office/PDF/LNK lure documents
- **Staging**: manage one-time payload URLs
- **Topology**: D3 force-directed graph (sessions → gates → C2)

Topology fetched from `GET /api/topology`. Nodes: C2 (center), gates (hex), sessions (circle colored by OS). Edges show transport type.

### C2Page (`C2Page.svelte`)

Listener management:
- View active TCP/HTTP/WS/DNS/ICMP/SMB/deaddrop listeners
- Configure port bindings
- Gate registration and status
- Spoke node management (hub mode)

### AdminPage (`AdminPage.svelte`)

Admin-only panel. Sections:
- User management (list, create via invite, suspend, delete)
- Invite code management
- License management
- Server config editor
- IP rules
- Alert thresholds
- Password policy
- Audit log viewer
- System metrics and logs

### SettingsPage (`SettingsPage.svelte`)

Per-user settings:
- Password change
- TOTP setup/disable/backup codes
- Discord and Telegram notification config
- Custom domain for build form
- API key management
- Onboarding tour reset

---

## WebSocket Live Feed (`/ws/live`)

Connected on login. Receives all real-time events:

| Event | Payload | Trigger |
|---|---|---|
| `session_new` | session object | Implant connects |
| `session_update` | partial session | IDENT received |
| `session_close` | `{id}` | Implant disconnects |
| `session_file` | `{session_id, tag, filename, size}` | Exfil file received |
| `chat_message` | message object | Chat sent |
| `admin_notif_new` | notification | Admin notification created |
| `user_notif_new` | notification | User-specific notification |
| `announcement` | text | System announcement |
| `online_operators` | `[{id, username}]` | Operator list update |

Events are scoped by campaign: campaign members only see events for sessions in their campaign.

---

## Svelte Stores (`stores.js`)

See [[stores]] for full store reference.

| Store | Type | Description |
|---|---|---|
| `sessions` | `writable([])` | Active session list |
| `visibleSessions` | `derived` | Filtered by `activeCampaign` |
| `liveEvents` | `writable([])` | Recent live events |
| `wsLiveStatus` | `writable` | `'connected'`/`'disconnected'` |
| `authToken` | `writable` | JWT access token (localStorage) |
| `authUser` | `writable` | Current user object |
| `route` | `writable` | Current hash route |
| `activeCampaign` | `writable` | Active campaign or null |
| `theme` | `writable` | `'obsidian'` (localStorage) |
| `chatOpen` | `writable` | Chat panel visible |
| `chatUnread` | `writable` | Unread chat message count |
| `adminNotifCount` | `writable` | Unread admin notifications |
| `userNotifCount` | `writable` | Unread user notifications |
| `impersonating` | `writable` | Admin impersonation target |
| `lastBuild` | `writable` | Last build config (localStorage) |
| `shellReadyId` | `writable` | Session ID with shell ready |
| `desktopReadyId` | `writable` | Session ID with desktop ready |
| `msfEnabledStore` | `writable` | MSF integration enabled |

---

## Components Structure

```
frontend/src/
├── App.svelte              ← root, routing
├── lib/
│   ├── stores.js           ← all Svelte stores
│   ├── api.js              ← fetch wrapper with auth headers
│   ├── ws.js               ← WebSocket manager
│   └── utils.js            ← helpers
├── pages/
│   ├── OpsPage.svelte
│   ├── BuildPage.svelte
│   ├── ExploitPage.svelte
│   ├── C2Page.svelte
│   ├── AdminPage.svelte
│   ├── SettingsPage.svelte
│   ├── LoginPage.svelte
│   ├── BadUSBPage.svelte
│   └── ...
└── components/
    ├── SessionPanel.svelte  ← right-side session detail
    ├── Terminal.svelte      ← xterm.js shell terminal
    ├── ExfilViewer.svelte   ← in-app exfil file browser
    ├── Topology.svelte      ← D3 topology graph
    ├── Chat.svelte          ← team chat panel
    └── ...
```
