---
tags: [grevikt, routes, events]
---

# Event Routes

`backend/routes/event_routes.py` exposes the live event feed — session connects, exfil arrivals, and operator actions.

---

## Endpoints

### `GET /api/events`

Returns recent live events. Requires operator role.

**Query params:**
- `limit` (int, default 100) — max events to return
- `since` (int, optional) — only events after this unix timestamp

**Response:** `[ { "id", "type", "session_id", "data_json", "created_at" } ]`

Events are stored in the `live_events` table via `db.get_live_events()`. Events are created by:
- Session check-in (`type = "session_connect"`)
- Exfil arrival (`type = "exfil"`)
- Command result (`type = "cmd_result"`)
- Detection report (`type = "detection"`)

---

### `DELETE /api/events`

Deletes old live events. Requires admin role.

**Query params:**
- `older_than` (int, default 86400) — delete events older than this many seconds

Calls `db.delete_old_live_events(older_than)`. Returns `{ "deleted": N }`.

---

## See Also

- [[database]] — `get_live_events`, `delete_old_live_events`, `create_live_event`
- [[sessions-routes]] — session endpoints that emit events
- [[notifications]] — user and admin notifications (separate from live events)
