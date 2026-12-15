---
tags: [grevikt, routes, admin]
---

# Admin Routes

> The tables below are a guide. `reference.md` is generated from the app
> and lists every route that exists, so trust it when the two differ.

`backend/routes/admin_routes.py` is a thin facade; the endpoints live in
`backend/routes/admin/` (one module per area: `users.py`, `licenses.py`,
`invites.py`, `backups.py`, `misc.py`, …). Gate admin endpoints
(`/api/admin/gates…`) are in `users.py`.
Prefix: `/api/admin`

All endpoints require at minimum `support` role. Higher-privilege actions require `admin` or `owner`.

Role hierarchy for reference: `user(0) → support(1) → operator(2) → admin(3) → owner(4)`

---

## User Management

| Method | Path | Min Role | Description |
|---|---|---|---|
| `GET` | `/api/admin/users` | support | List all users with license + build info |
| `GET` | `/api/admin/users/{id}` | support | Full user profile (builds, sessions, logins, audit) |
| `POST` | `/api/admin/users/{id}/role` | admin | Change user role (owner-only for admin/owner) |
| `POST` | `/api/admin/users/{id}/status` | support | Set `active/suspended/disabled` |
| `POST` | `/api/admin/users/{id}/expiry` | support | Set account expiry timestamp |
| `POST` | `/api/admin/users/{id}/extend` | support | Extend license by N days |
| `POST` | `/api/admin/users/{id}/revoke` | support | Revoke license + suspend + kill sessions + revoke builds |
| `POST` | `/api/admin/users/{id}/revoke_tokens` | support | Increment token_version + revoke all refresh tokens |
| `DELETE` | `/api/admin/users/{id}` | admin | Permanently delete user + their data |
| `POST` | `/api/admin/users/{id}/notes` | support | Add admin note on user |
| `DELETE` | `/api/admin/users/{id}/notes/{note_id}` | support | Delete admin note |
| `GET` | `/api/admin/users/{id}/logins` | support | Login history |
| `POST` | `/api/admin/impersonate/{user_id}` | admin | Act as this user. Swaps the session cookies and also returns the token. |
| `POST` | `/api/admin/impersonate/stop` | any | Return to the account that started impersonating |
| `POST` | `/api/admin/users/{user_id}/set_password` | admin | Force-set a user's password |
| `POST` | `/api/admin/users/{user_id}/force_password_change` | admin | Flag user to change password on next login |

### Status side effects

Setting `disabled`:
- Kills all active sessions for that user
- Revokes all HTTP build tokens in memory
- Revokes all refresh tokens

Setting `suspended`: revokes refresh tokens, fires `notify_user_suspended` webhook.

### Role enforcement

- Promoting to `admin` or `owner` requires the caller to be `owner`
- Cannot change the role of an `owner` unless caller is `owner`
- Cannot change your own role

---

## Invite Management

| Method | Path | Min Role | Description |
|---|---|---|---|
| `GET` | `/api/admin/invites` | support | List all invites |
| `POST` | `/api/admin/invites` | admin | Create new invite |
| `DELETE` | `/api/admin/invites/{invite_id}` | admin | Delete invite |
| `DELETE` | `/api/admin/invites/{invite_id}/permanent` | owner | Delete the invite and its history |

Invite fields: `code`, `role`, `tier`, `max_uses`, `expires_at`, `template` (permissions JSON), `permissions_json`.

---

## License Management

| Method | Path | Min Role | Description |
|---|---|---|---|
| `POST` | `/api/admin/license/create` | admin | Create and sign a licence (rate-limited: 20 per minute per actor) |
| `POST` | `/api/admin/users/{user_id}/extend` | support | Extend a user's licence by N days |
| `POST` | `/api/admin/users/{user_id}/revoke` | support | Revoke a user's licence and every build it covers |

The tier is checked with `license.canonical_tier()`: an unknown value is a `400`,
and a permission-template name is reinterpreted as the template.

---

## User Groups

| Method | Path | Min Role | Description |
|---|---|---|---|
| `GET` | `/api/admin/groups` | support | List groups |
| `POST` | `/api/admin/groups` | admin | Create group |
| `DELETE` | `/api/admin/groups/{id}` | admin | Delete group |
| `POST` | `/api/admin/groups/{id}/members` | admin | Add user to group |
| `DELETE` | `/api/admin/groups/{id}/members/{uid}` | admin | Remove user from group |

---

## Permissions Management

| Method | Path | Min Role | Description |
|---|---|---|---|
| `GET` | `/api/admin/users/{id}/permissions` | support | Get per-user permissions |
| `PUT` | `/api/admin/users/{id}/permissions` | admin | Set per-user permissions |
| `DELETE` | `/api/admin/users/{id}/permissions` | admin | Reset to defaults |

---

## Server Configuration

| Method | Path | Min Role | Description |
|---|---|---|---|
| `GET` | `/api/admin/server-config` | admin | Get all runtime config values |
| `PUT` | `/api/admin/server-config` | admin | Update one or more config values |
| `GET` | `/api/admin/roles` | support | List role hierarchy |

---

## Gates Management

| Method | Path | Min Role | Description |
|---|---|---|---|
| `GET` | `/api/admin/gates` | operator | List registered gates |
| `GET` | `/api/admin/gates/{gate_id}` | operator | One gate with its sessions |
| `POST` | `/api/admin/gates/{gate_id}/config` | admin | Update gate config |
| `POST` | `/api/admin/gates/{gate_id}/revoke` | admin | Revoke the gate's token |
| `POST` | `/api/admin/gates/{gate_id}/kill` | admin | Kill the gate |

---

## IP Rules

| Method | Path | Min Role | Description |
|---|---|---|---|
| `GET` | `/api/admin/ip-rules` | admin | List IP allow/block rules |
| `POST` | `/api/admin/ip-rules` | admin | Add rule |
| `DELETE` | `/api/admin/ip-rules/{rule_id}` | admin | Remove rule |

---

## Alert Thresholds

| Method | Path | Min Role | Description |
|---|---|---|---|
| `GET` | `/api/admin/alert-thresholds` | admin | List alert thresholds |
| `POST` | `/api/admin/alert-thresholds` | admin | Create threshold |
| `PATCH` | `/api/admin/alert-thresholds/{tid}` | admin | Update threshold |
| `DELETE` | `/api/admin/alert-thresholds/{tid}` | admin | Delete threshold |

---

## Audit Log

| Method | Path | Min Role | Description |
|---|---|---|---|
| `GET` | `/api/admin/audit` | support | Paginated audit log (filter by user_id, action, date) |

---

## System / Metrics

| Method | Path | Min Role | Description |
|---|---|---|---|
| `GET` | `/api/admin/metrics/history` | admin | Server metrics history (CPU, memory, request count) |
| `POST` | `/api/admin/metrics/clear` | admin | Clear the metrics history |
| `GET` | `/api/admin/logs` | admin | Recent server log lines |
| `GET` | `/api/admin/notifications` | operator | System-level admin notifications |
| `GET` | `/api/admin/notifications/count` | operator | Unread count |
| `POST` | `/api/admin/notifications/{notif_id}/read` | operator | Mark one notification read |
| `POST` | `/api/admin/notifications/read-all` | operator | Mark all read |

---

## Audit Archives

| Method | Path | Min Role | Description |
|---|---|---|---|
| `GET` | `/api/admin/audit-archives` | admin | List audit archives |
| `POST` | `/api/admin/audit-archives/create` | admin | Write an archive now |
| `DELETE` | `/api/admin/audit-archives/{filename}` | admin | Delete an archive |
| `GET` | `/api/admin/audit-archives/{filename}/download` | admin | Download an archive |
| `POST` | `/api/admin/audit-retention/run` | admin | Run the retention job now |
| `GET` | `/api/admin/audit/export` | support | Export the audit log |

---

## Password Policy

| Method | Path | Min Role | Description |
|---|---|---|---|
| `GET` | `/api/admin/password-policy` | admin | Get policy |
| `PUT` | `/api/admin/password-policy` | admin | Update policy |

---

## Code-Signing

| Method | Path | Min Role | Description |
|---|---|---|---|
| `POST` | `/api/admin/codesign/upload` | admin | Upload PFX certificate |
| `GET` | `/api/admin/codesign/status` | admin | Codesign status |

---

## Webhook Config (Admin)

| Method | Path | Min Role | Description |
|---|---|---|---|
| `GET` | `/api/admin/webhooks` | admin | List webhook configs |
| `POST` | `/api/admin/webhooks` | admin | Add webhook |
| `PUT` | `/api/admin/webhooks/{webhook_id}` | admin | Update webhook |
| `DELETE` | `/api/admin/webhooks/{webhook_id}` | admin | Remove webhook |
| `POST` | `/api/admin/webhooks/{webhook_id}/test` | admin | Send a test delivery |
| `GET` | `/api/admin/webhooks/{webhook_id}/log` | admin | Delivery log |
| `GET` | `/api/admin/logs` | admin | Recent server log lines |
| `POST` | `/api/admin/logs/clear` | admin | Clear the log buffer |
