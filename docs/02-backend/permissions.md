---
tags: [grevikt, backend]
---

# Permissions, IP Filter, Password Policy, License

---

## permissions.py — Per-User Permissions

Stores a JSON blob in `user_permissions.permissions_json`. Provides typed accessors:

```python
async def get_user_permissions(user_id) -> dict | None
async def set_user_permissions(user_id, perms: dict)
```

Common permission keys:

| Key | Type | Description |
|---|---|---|
| `max_builds` | int | Max builds user can create |
| `max_sessions` | int | Max concurrent sessions |
| `max_exfil_mb` | int | Max exfil storage in MB |
| `max_api_calls_per_day` | int | API rate limit |
| `allowed_modules` | list | Allowed implant modules |
| `allowed_transports` | list | Allowed transport types |
| `can_create_campaigns` | bool | |
| `can_invite_users` | bool | |

Admins and owners ignore all permission limits.

---

## ip_filter.py — IP Allow/Block Rules

Checks incoming IPs against `ip_rules` table.

```python
async def check_ip(ip: str, user_id: str = None) -> tuple[bool, str]
# Returns (allowed, reason)
```

Rule types:
- `allow` — explicit allow (bypasses block rules for this IP)
- `block` — block the IP

Scopes:
- `global` — applies to all requests
- `user` — applies only to a specific `user_id`

IP patterns support:
- Exact: `192.168.1.5`
- CIDR: `10.0.0.0/8`
- Wildcard: `192.168.*`

Rules are checked global first, then user-specific.

---

## password_policy.py — Password Policy

Password policy stored in `server_config`. Loaded via `get_policy()`.

Policy fields:

| Field | Default | Description |
|---|---|---|
| `min_length` | 8 | Minimum password length |
| `require_uppercase` | false | Require uppercase letter |
| `require_lowercase` | false | Require lowercase letter |
| `require_digit` | false | Require digit |
| `require_special` | false | Require special character |
| `max_age_days` | 0 | 0 = never expires |
| `history_count` | 0 | Prevent reuse of last N passwords |

```python
async def get_policy() -> dict
def validate_password(pw: str, policy: dict) -> tuple[bool, str]
# Returns (valid, error_message)

def is_password_expired(user: dict, policy: dict) -> bool
# Checks password_changed_at + max_age_days
```

Password history is checked by hashing the new password against the last `history_count` entries in `password_history` table.

---

## license.py — License System

Simple license validation. Licenses are stored in `licenses` table with a SHA256 key hash.

```python
async def is_license_active(user_id: str) -> bool
# Returns True if user has an active, non-expired, non-revoked license
# OR if user is admin/owner (always active)
```

License tiers (stored in `licenses.tier`): `standard`, `pro`, `enterprise`

Licenses can have:
- `seats` — how many users share this license
- `expires_at` — optional expiry
- `revoked` — hard disable
- `template` — JSON of permission overrides applied to licensed users

---

## server_config.py — Runtime Configuration

Runtime key/value store in SQLite `server_config` table.

```python
async def get_config() -> dict          # all config values
def get(key: str, default=None)         # sync read from cache
async def set_config(key, value)        # async write + cache update
```

Common config keys:

| Key | Description |
|---|---|
| `server_domain` | Public hostname |
| `decoy_url` | Decoy redirect URL |
| `maintenance_mode` | 0/1 — blocks non-admin API |
| `maintenance_message` | Message shown during maintenance |
| `exfil_dir` | Override exfil storage path |
| `payload_dir` | Override payload storage path |
| `output_dir` | Override build output path |
| `smtp_host/port/user/pass` | Email config |
| `mailer_from` | From address for outbound email |
| `password_policy` | JSON password policy |
| `invite_only` | 1 = registration requires invite code |
