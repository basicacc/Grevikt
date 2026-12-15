---
tags: [grevikt, routes, misc]
---

# Other route modules

These modules have no page of their own. Their endpoints are in
[`reference.md`](./reference.md), which is generated from the app, so it lists
exactly what exists.

| Module | Area |
|---|---|
| `detection_routes.py` | AV/EDR detection reports and stats (`/api/detections/*`) |
| `exploit.py` | Metasploit wiring: sessions, modules, payloads, jobs, tunnels |
| `delivery.py` | Donor binaries, icons and APK donors used by the build page |
| `loot_routes.py` | Collected credentials and files |
| `badusb.py` | BadUSB board profiles, builds and flashing |
| `audit_routes.py` | Audit log and its export |
| `chat.py` | Operator chat: rooms, direct messages, reactions, blocking |
| `playbooks` (in `sessions_routes.py`) | Response playbooks and their runs |
| `event_routes.py` | Live event feed and its WebSocket |
| `relay_routes.py` | Relay bots and file relay |

Spoke nodes are not a route module. The hub WebSocket `/ws/spoke` and the
spoke file download route live in `backend/app.py`; the logic is in
`backend/spoke_hub.py` and `backend/spoke_client.py`.

## Notes that are easy to get wrong

- Loot is read-only through `/api/loot`: `GET /api/loot`, `GET /api/loot/{loot_id}`
  and `GET /api/loot/credentials/search`. Rows are written by the implant report
  handlers, not by the panel.
- Chat has no bare `/api/chat/messages` route. Messages live under a room:
  `GET|POST /api/chat/rooms/{room_id}/messages`, and a single message is
  `/api/chat/messages/{msg_id}`.
- There is no `/api/media` route. Uploads go to `/api/icon/upload`,
  `/api/donor/upload`, `/api/trojan/upload` and `/api/android/donor/upload`.
- Detection results arrive on
  `/api/detections/*`.
