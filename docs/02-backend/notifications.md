---
tags: [grevikt, backend]
---

# Notifications, Webhooks, Playbooks, Loot

---

## mailer.py — Email Notifications

SMTP email sender. Config comes from `server_config` (`smtp_host`, `smtp_port`, `smtp_user`, `smtp_pass`, `mailer_from`).

```python
async def send_email(to: str, subject: str, body_html: str, body_text: str = "")
```

Used for:
- Email verification (`/api/auth/email/confirm`)
- Password reset (`/api/auth/password-reset/`)
- Invite emails

---

## webhooks.py — Outbound Webhooks

Sends HTTP POST notifications to configured webhook URLs.

```python
async def notify_session_connect(session_id, hostname, os_name, username)
async def notify_new_country_session(session_id, hostname, country, username)
async def send_webhook(url, payload: dict)
```

Webhooks are configured per-user in `notification_configs` table (type = `"webhook"`). Config JSON contains `url` and optional `secret` for HMAC signing.

Webhook events:
- `session.new` — new session connected
- `session.new_country` — first session from a new country for this user

---

## db/notifications.py — Admin Notifications

Creates system-level notifications visible to all admin/operator users.

```python
async def create_admin_notification(category, title, body, link) -> str
# Creates DB record, pushes admin_notif_new event to WS
```

Called from:
- `state._webhook_session_new()` — on every new session
- Admin actions in `routes/admin/users.py` and `routes/admin/alert_rules.py`
- Auth events in `routes/auth_routes.py`

---

## playbook.py — Automated Playbooks

Playbooks define automated response chains triggered by events.

### Playbook Schema (DB)

| Field | Description |
|---|---|
| `name` | Display name |
| `trigger_type` | `on_session_new`, `on_exfil`, `manual`, `scheduled` |
| `trigger_config` | JSON: filter conditions |
| `steps_json` | Ordered list of step dicts |
| `enabled` | 0/1 |

### Step Types

Each step in `steps_json`:

| Type | Description |
|---|---|
| `run_command` | Send a command to the triggering session |
| `notify_webhook` | Fire a webhook |
| `notify_email` | Send email |
| `wait` | Sleep N seconds before next step |
| `tag_session` | Add tag to session |
| `add_loot` | Manually record loot item |

```python
async def check_playbook_triggers(trigger_type: str, context: dict)
# Called by listeners.py on session_new, exfil events
# Evaluates all enabled playbooks with matching trigger_type
# Runs matching playbook steps sequentially
```

---

## loot.py — Structured Loot

`loot.py` provides functions for creating and querying structured loot items.

```python
async def create_loot(campaign_id, session_id, loot_type, data: dict, source_file=None) -> str
async def get_loot(campaign_id=None, session_id=None, loot_type=None, limit=100) -> list
async def get_loot_by_id(loot_id) -> dict | None
async def delete_loot(loot_id)
async def create_credential_map_entry(loot_id, username, password_or_hash, domain, url, source) -> str
async def get_credentials(campaign_id=None, username=None) -> list
```

### Loot Types

| Type | Data fields |
|---|---|
| `credentials` | username, password, domain, url |
| `cookie` | name, value, domain, path, expires |
| `screenshot` | file_path, thumbnail_path |
| `keylog` | text, window, timestamp |
| `file` | path, size, mime_type |
| `recon` | output text |
| `ssh_key` | key_type, key_data, comment |

Loot is displayed in `OpsPage.svelte` under the LOOT tab, filterable by campaign.
