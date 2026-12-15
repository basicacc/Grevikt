---
tags: [grevikt, backend, database]
---

# database.py — Complete Function Reference

`backend/database.py` · 3,670 lines · 254 functions · aiosqlite / SQLite WAL mode

[[app]] calls `init_db()` at startup via `lifespan`. All functions go through the singleton `get_db()` connection. WAL mode + foreign keys are enabled on every open.

---

## Schema Overview

| Table | Purpose |
|---|---|
| `users` | Operator accounts |
| `licenses` | License keys (per user) |
| `builds` | Compiled implant records |
| `sessions` | Active + historical implant sessions |
| `refresh_tokens` | Active JWT refresh tokens (by JTI) |
| `notification_configs` | Per-user webhook/Discord/Telegram configs |
| `user_permissions` | Per-user JSON permission overrides |
| `campaigns` | Multi-user scoped workspaces |
| `campaign_members` | campaign ↔ user membership with role |
| `live_events` | Implant activity feed (append-only log) |
| `audit_log` | Full operator audit trail |
| `loot` | Structured extracted data |
| `credential_map` | Normalised credentials from loot |
| `session_tags` | Operator-applied tags on sessions |
| `session_notes` | Free-text notes on sessions |
| `session_locks` | Exclusive session lock (prevents double-op) |
| `user_notes` | Admin notes on users |
| `gates` | Registered gate relay nodes |
| `live_http_sessions` | HTTP session state (survives restarts) |
| `scheduled_commands` | Cron-style commands per session |
| `session_commands` | Sent-command history + results |
| `admin_alerts` | Admin alert rule configs |
| `user_logins` | Login history with geo data |
| `download_log` | Build download log |
| `invites` | Invite codes for registration |
| `announcements` | System-wide broadcast messages |
| `announcement_dismissals` | Per-user dismissal records |
| `user_groups` | Permission groups |
| `user_group_members` | Group membership |
| `ip_rules` | IP allow/block rules |
| `admin_notifications` | In-app admin notifications |
| `user_notifications` | In-app per-user notifications |
| `api_keys` | API key records |
| `api_daily_usage` | Per-user daily API call counts |
| `password_history` | Previous password hashes (reuse prevention) |
| `playbooks` | Automation playbooks |
| `totp_secrets` | TOTP secrets per user |
| `totp_backup_codes` | TOTP recovery codes |
| `build_presets` | Saved build configs |
| `spokes` | Hub/spoke relay nodes |
| `email_tokens` | Email verification / reset tokens |
| `remote_exfil` | Exfil file records from spoke nodes |
| `chat_rooms` | Chat room metadata |
| `chat_room_members` | Room membership + last-read timestamp |
| `chat_messages` | Chat messages |
| `chat_reactions` | Emoji reactions on messages |
| `chat_attachments` | File attachments on messages |
| `chat_blocks` | User block list |
| `user_tags` | Admin-applied tags on users |
| `alert_rules` | Event-based alert trigger rules |
| `build_checkins` | Build check-in tracking |
| `build_policy_rules` | Build permission enforcement rules |
| `alert_thresholds` | Metric-based alert thresholds |
| `exfil_archives` | Remote exfil ZIP archive records |
| `detection_events` | AV/EDR detection telemetry |

---

## Connection & Init

#### `get_db()`
Returns the singleton aiosqlite connection, creating it on first call with WAL mode and foreign key enforcement.

**Returns:** `aiosqlite.Connection`

---

#### `init_db()`
Creates all tables if they don't exist and runs a list of additive `ALTER TABLE` migrations for columns added after initial deploy. Called once at startup from `lifespan`.

**Returns:** None

---

#### `new_id() -> str`
Generates a random UUID4 as a 32-char hex string (no hyphens).

**Returns:** `str` — e.g. `"a3f2b1c4d5e6..."`

---

#### `seed_admin()`
Creates the initial owner account (`GREVIKT_ADMIN_USERNAME`, default `admin`) if no admin/owner user exists in the DB. The password comes from `GREVIKT_ADMIN_PASSWORD` or is generated and printed once. Runs once at startup; exits silently if an owner already exists.

**Returns:** None

---

#### `close_db()`
Closes the singleton DB connection and sets `_db = None`. Called in the `lifespan` shutdown handler.

**Returns:** None

---

## Users

#### `get_user_by_discord_id(discord_id)`
Looks up a user by their Discord snowflake ID.

| Param | Type | Notes |
|---|---|---|
| `discord_id` | str | Discord user snowflake |

**Returns:** `dict | None`

---

#### `create_user(username, password_hash, role, discord_id, license_id)`
Inserts a new user row. ID is generated with `new_id()`. `created_at` is set to current unix time.

| Param | Type | Notes |
|---|---|---|
| `username` | str | Must be unique |
| `password_hash` | str | bcrypt hash |
| `role` | str | Default `"user"` |
| `discord_id` | str\|None | Optional |
| `license_id` | str\|None | FK → licenses |

**Returns:** `dict` with `id`, `username`, `role`

---

#### `get_user_by_username(username)`
Looks up a user by exact username match.

**Returns:** `dict | None` — full row

---

#### `get_user_by_id(user_id)`
Looks up a user by primary key.

**Returns:** `dict | None` — full row

---

#### `list_users()`
Returns all users. Does NOT include `password_hash`.

**Returns:** `list[dict]` — id, username, discord_id, license_id, role, created_at, expires_at, status, last_login_at, last_login_ip, email, email_verified

---

#### `get_user_by_email(email)`
Case-insensitive lookup by email address.

**Returns:** `dict | None`

---

#### `create_email_token(user_id, token_type, expires_in)`
Creates a time-limited URL-safe token for email verification or password reset.

| Param | Type | Notes |
|---|---|---|
| `user_id` | str | FK → users |
| `token_type` | str | e.g. `"verify"`, `"reset"` |
| `expires_in` | int | Seconds; default 3600 |

**Returns:** `str` — the raw token (not hashed)

---

#### `get_email_token(token)`
Looks up an email token record by raw token string.

**Returns:** `dict | None` — includes `used`, `expires_at`, `type`

---

#### `mark_email_token_used(token_id)`
Sets `used = 1` on the token row. Called immediately after successful verification.

**Returns:** None

---

#### `update_user(user_id, **fields)`
Generic user update — builds a `SET col=? ...` from keyword arguments.

| Param | Type | Notes |
|---|---|---|
| `user_id` | str | Target user |
| `**fields` | any | Column=value pairs to update |

**Returns:** None

---

#### `set_onboarding_version(user_id, version)`
Updates `users.onboarding_version`. Used to track which onboarding screen the user has seen.

**Returns:** None

---

#### `increment_token_version(user_id)`
Atomically increments `users.token_version`. This invalidates all existing JWTs for the user (they embed the version and are rejected if it mismatches).

**Returns:** `int` — new token_version value

---

## Admin Notifications

#### `create_admin_notification(category, title, body, link)`
Inserts a new in-app notification visible to admins.

| Param | Type | Notes |
|---|---|---|
| `category` | str | e.g. `"session"`, `"build"`, `"security"` |
| `title` | str | Short heading |
| `body` | str | Optional detail text |
| `link` | str | Optional frontend deep-link |

**Returns:** `str` — new notification ID

---

#### `get_admin_notifications(limit, unread_only)`
Returns admin notifications ordered by newest first.

| Param | Type | Notes |
|---|---|---|
| `limit` | int | Default 50 |
| `unread_only` | bool | If True, adds `WHERE read = 0` |

**Returns:** `list[dict]`

---

#### `get_admin_notification_count()`
Returns count of unread admin notifications.

**Returns:** `int`

---

#### `mark_notification_read(notif_id)`
Sets `read = 1` on a single admin notification.

**Returns:** None

---

#### `mark_all_notifications_read()`
Sets `read = 1` on all unread admin notifications.

**Returns:** None

---

#### `delete_old_notifications(days)`
Hard-deletes admin notifications older than `days` days.

| Param | Type | Notes |
|---|---|---|
| `days` | int | Default 30 |

**Returns:** None

---

## User Notifications

#### `create_user_notification(user_id, category, title, body, link)`
Inserts an in-app notification for a specific user.

**Returns:** `str` — notification ID

---

#### `get_user_notifications(user_id, limit)`
Returns per-user notifications newest first.

**Returns:** `list[dict]`

---

#### `get_user_notification_count(user_id)`
Returns count of unread notifications for a user.

**Returns:** `int`

---

#### `mark_user_notification_read(user_id, notif_id)`
Sets `read = 1` for a single notification, scoped to the user (prevents reading others' notifications).

**Returns:** None

---

#### `mark_all_user_notifications_read(user_id)`
Sets `read = 1` on all unread notifications for a user.

**Returns:** None

---

## API Keys

#### `create_api_key(user_id, key_hash, key_prefix, name, scopes, expires_at)`
Stores a new API key. The raw key is never stored — only its hash and 8-char prefix for display.

| Param | Type | Notes |
|---|---|---|
| `key_hash` | str | SHA-256 or bcrypt of raw key |
| `key_prefix` | str | First 8 chars for display |
| `scopes` | list | List of scope strings e.g. `["builds:read"]` |
| `expires_at` | int\|None | Unix ts or None for no expiry |

**Returns:** `str` — key ID

---

#### `get_api_keys(user_id)`
Returns API keys for a user (or all keys if `user_id` is None).

**Returns:** `list[dict]`

---

#### `get_api_key_by_id(key_id)`
Looks up a key by its ID.

**Returns:** `dict | None`

---

#### `get_all_api_key_hashes()`
Returns all non-revoked API keys including their hashes. Used by the auth middleware to validate incoming requests.

**Returns:** `list[dict]`

---

#### `revoke_api_key(key_id)`
Sets `revoked = 1`. Key is no longer accepted by auth.

**Returns:** None

---

#### `touch_api_key(key_id)`
Updates `last_used_at = now` and increments `use_count`. Called on each authenticated API request.

**Returns:** None

---

#### `check_and_increment_api_daily(user_id, limit)`
Atomically upserts today's usage row and returns whether the count is within the limit. Uses `ON CONFLICT ... DO UPDATE` to increment atomically.

| Param | Type | Notes |
|---|---|---|
| `limit` | int | Max allowed calls today |

**Returns:** `bool` — True if under limit, False if exceeded

**SQL:** `INSERT INTO api_daily_usage ... ON CONFLICT ... DO UPDATE SET count = count + 1`

---

#### `get_api_daily_count(user_id)`
Returns today's API call count for a user.

**Returns:** `int`

---

#### `revoke_user_api_keys(user_id)`
Revokes all API keys for a user. Called when an account is suspended.

**Returns:** None

---

#### `delete_api_key(key_id)`
Hard-deletes an API key row.

**Returns:** None

---

## Login Tracking

#### `record_login(user_id, ip, user_agent, success, failure_reason, country, city, lat, lng)`
Appends a login event. If `success=True`, also updates `users.last_login_at` and `users.last_login_ip`.

| Param | Type | Notes |
|---|---|---|
| `success` | bool | True = successful login |
| `failure_reason` | str\|None | e.g. `"bad_password"`, `"totp_required"` |
| `country`, `city` | str\|None | From geolookup |
| `lat`, `lng` | float\|None | For map display |

**Returns:** None

---

#### `get_recent_failures(user_id)`
Returns count of failed login attempts for a user within `BRUTEFORCE_WINDOW` (300s). Used by brute-force protection.

**Returns:** `int`

---

#### `get_recent_logins_geo(limit, since, until, user_id, country)`
Returns login records that have lat/lng set. Supports time range, user, and country filters.

**Returns:** `list[dict]` — includes joined `username`

---

#### `get_user_logins(user_id, limit)`
Returns recent login history for a user.

**Returns:** `list[dict]`

---

## Licenses

#### `create_license(license_id, key_hash, org, tier, seats, expires_at, raw_payload, user_id, template)`
Inserts a new license record.

| Param | Type | Notes |
|---|---|---|
| `key_hash` | str | Hash of the raw license key |
| `tier` | str | `"starter"`, `"basic"`, `"pro"`, `"elite"` etc. |
| `template` | str | Permission template name |
| `raw_payload` | str | Serialised license data for offline verification |

**Returns:** `dict`

---

#### `update_license_tier_template(license_id, tier, template)`
Updates the tier and template on an existing license.

**Returns:** None

---

#### `get_license_by_keyhash(key_hash)`
Looks up a license by key hash. Used during activation.

**Returns:** `dict | None`

---

#### `get_license_by_id(license_id)`
Looks up a license by its ID.

**Returns:** `dict | None`

---

#### `get_license_for_user(user_id)`
Returns the most recently expiring non-revoked license for a user.

**Returns:** `dict | None`

---

#### `revoke_license(license_id)`
Sets `revoked = 1`.

**Returns:** None

---

## Builds

#### `create_build(build_id, user_id, name, config_json, build_token, transport_key_hex, saas_privkey_pem, server_sign_privkey_pem)`
Inserts a build record. Automatically inherits `campaign_id` from the creator's `active_campaign_id`.

| Param | Type | Notes |
|---|---|---|
| `build_id` | str | Directory name / primary key |
| `build_token` | str | `X-Grevikt-Build` auth token (unique) |
| `transport_key_hex` | str | 32-byte AES key hex for SEAL |
| `saas_privkey_pem` | str | RSA private key for SEAL exchange |
| `server_sign_privkey_pem` | str | RSA private key for command signing |

**Returns:** `dict` with `id`, `user_id`, `name`, `campaign_id`

---

#### `get_builds_for_user(user_id)`
Returns all builds owned by a user, newest first.

**Returns:** `list[dict]`

---

#### `get_all_builds()`
Returns all builds across all users, newest first. Admin only.

**Returns:** `list[dict]`

---

#### `get_builds_for_campaign(campaign_id)`
Returns builds associated with a campaign.

**Returns:** `list[dict]`

---

#### `get_build_by_id(build_id)`
Looks up a build by its directory-name ID.

**Returns:** `dict | None`

---

#### `get_build_by_token(token)`
Looks up a build by its `build_token`. Used during implant check-in.

**Returns:** `dict | None`

---

#### `upsert_build_checkin(build_id, ip)`
Atomically updates the build's last-seen timestamp and increments check-in count. `first_seen_ip` is only set on first insert.

**SQL:** `INSERT INTO build_checkins ... ON CONFLICT DO UPDATE SET last_seen = ..., checkin_count = checkin_count + 1`

**Returns:** None

---

#### `get_build_checkin(build_id)`
Returns the check-in record for a single build.

**Returns:** `dict | None` — `last_seen`, `checkin_count`, `first_seen_ip`

---

#### `get_build_checkins_bulk(build_ids)`
Returns check-in records for multiple build IDs in one query.

| Param | Type | Notes |
|---|---|---|
| `build_ids` | list[str] | List of build IDs |

**Returns:** `dict[str, dict]` — keyed by `build_id`

---

#### `get_build_policy_rules(enabled_only)`
Returns build policy rules (used to enforce tier/permission limits during builds).

**Returns:** `list[dict]`

---

#### `create_build_policy_rule(name, condition_json, action, tiers_json, msg)`
Creates a policy rule that gates certain build features by condition.

| Param | Type | Notes |
|---|---|---|
| `condition_json` | str | JSON condition expression |
| `action` | str | `"block"` or `"warn"` |
| `tiers_json` | str | JSON list of tiers this applies to |
| `msg` | str | Error message shown to user |

**Returns:** `dict`

---

#### `update_build_policy_rule(rule_id, **fields)`
Updates allowed fields on a policy rule: `name`, `condition_json`, `action`, `tiers_json`, `msg`, `enabled`.

**Returns:** None

---

#### `delete_build_policy_rule(rule_id)`
Hard-deletes a policy rule.

**Returns:** None

---

#### `delete_build(build_id)`
Nulls out `build_id` on any sessions that reference this build, then deletes the build record.

**Returns:** None

---

#### `revoke_build_token(build_id)`
Sets `build_token = NULL`, preventing further check-ins. Returns the old token.

**Returns:** `str | None` — old token

---

#### `get_user_for_build_token(token)`
Convenience wrapper: resolves a build token to its owner's user ID.

**Returns:** `str | None` — user_id

---

## Spokes

#### `upsert_spoke(spoke_id, status, last_seen, session_count, public_url)`
Creates or updates a hub/spoke relay record. Uses `COALESCE` so only non-None fields are updated.

**Returns:** None

---

#### `get_spokes()`
Returns all registered spoke nodes.

**Returns:** `list[dict]`

---

#### `upsert_remote_session(session_id, user_id, spoke_id, addr, os_type, hostname, connected_at)`
Registers or refreshes a session that lives on a remote spoke node. On conflict, clears `disconnected_at`.

**Returns:** None

---

#### `update_spoke_session(session_id, data)`
Updates allowed fields on a session: `hostname`, `os_type`, `last_seen`.

**Returns:** None

---

#### `mark_spoke_sessions_offline(spoke_id)`
Sets `disconnected_at = now` on all sessions from a spoke that are not already disconnected. Called when a spoke goes offline.

**Returns:** None

---

#### `insert_remote_exfil(spoke_id, data)`
Records an exfil file event from a remote spoke.

| Param | Type | Notes |
|---|---|---|
| `data` | dict | `session`, `filename`, `tag`, `size`, `ts`, `rel_path` |

**Returns:** None

---

#### `get_remote_exfil(session_ids, spoke_id, limit)`
Returns exfil records with optional session list and spoke filters.

**Returns:** `list[dict]`

---

## Sessions

#### `upsert_session(session_id, user_id, build_id, build_token, implant_id, addr, transport_via, os_type, gate_id)`
Creates or refreshes a session record. Inherits `campaign_id` from the build on insert. On conflict: updates `last_seen`, `addr`, `gate_id`, `os_type`, clears `disconnected_at`.

**Returns:** None

---

#### `delete_session(session_id)`
Hard-deletes a session record.

**Returns:** None

---

#### `mark_session_disconnected(session_id)`
Sets `disconnected_at = now` and `last_seen = now`.

**Returns:** None

---

#### `update_session_parent(session_id, parent_session_id)`
Sets the `parent_session_id` link for child sessions (e.g. port-forward tunnels, injected processes).

**Returns:** None

---

#### `disconnect_orphaned_tcp_sessions()`
On server startup, marks as disconnected all non-HTTP, non-spoke sessions with no `disconnected_at`. These are TCP sessions whose sockets died when the process was last stopped.

**Returns:** None

---

#### `touch_session_last_seen(session_id, ts)`
Updates `last_seen = ts` and clears `disconnected_at`. Called on each HTTP beacon.

**Returns:** None

---

#### `get_stale_http_sessions(cutoff)`
Returns HTTP sessions whose `last_seen < cutoff` with no `disconnected_at`. Used by the stale-session cleanup task.

**Returns:** `list[dict]`

---

#### `get_session_by_id(session_id)`
Looks up a session by primary key.

**Returns:** `dict | None`

---

#### `get_db_sessions(user_id, admin)`
Returns sessions — all 500 if `admin=True`, or user-scoped 500 if not. Does not filter by campaign (that happens in the route layer).

**Returns:** `list[dict]`

---

#### `get_user_id_for_transport_key(fingerprint_hex)`
Looks up which user owns a build by its transport key fingerprint (first N hex chars). Used during SEAL handshake.

**SQL:** `SELECT user_id FROM builds WHERE transport_key_hex LIKE ?`

**Returns:** `str | None`

---

#### `count_sessions_per_build()`
Returns a map of `build_id → session count` for all builds.

**Returns:** `dict[str, int]`

---

#### `get_user_bandwidth_mb(user_id)`
Sums `size` from `exfil_received` audit log entries for a user and converts to MB.

**Returns:** `float`

---

## Notification Configs

#### `get_notification_configs(user_id)`
Returns enabled notification configs (webhook, Discord, Telegram) for a user.

**Returns:** `list[dict]`

---

#### `upsert_notification_config(user_id, ntype, config_json)`
Creates or replaces a notification config for a given type.

| Param | Type | Notes |
|---|---|---|
| `ntype` | str | `"discord"`, `"telegram"`, `"webhook"` |
| `config_json` | str | Serialised config |

**Returns:** None

---

#### `delete_notification_config(user_id, ntype)`
Removes a notification config by user + type.

**Returns:** None

---

#### `get_all_telegram_chat_ids()`
Returns a set of all Telegram chat IDs from enabled notification configs. Used by the Telegram notifier to broadcast.

**Returns:** `set[str]`

---

## Live HTTP Sessions

These persist across server restarts in `live_http_sessions`.

#### `save_live_session(sid, folder, addr, user_id, os_type, seal_key)`
Upserts a live HTTP session record including the SEAL symmetric key hex.

| Param | Type | Notes |
|---|---|---|
| `sid` | str | Session folder name |
| `seal_key` | bytes\|None | ChaCha20 key bytes |

**Returns:** None

---

#### `update_live_session_seal_key(sid, seal_key)`
Updates only the SEAL key for an existing live session. Called after key renegotiation.

**Returns:** None

---

#### `load_live_sessions()`
Returns all rows from `live_http_sessions`. Called at startup to restore HTTP session state.

**Returns:** `list[dict]`

---

#### `delete_live_session(sid)`
Removes a live session record. Called on disconnect.

**Returns:** None

---

## Refresh Tokens

#### `store_refresh_token(jti, user_id, expires_at)`
Stores a refresh token JTI in the allowlist.

**Returns:** None

---

#### `is_refresh_token_valid(jti)`
Returns True if the JTI exists in `refresh_tokens`.

**Returns:** `bool`

---

#### `revoke_refresh_token(jti)`
Hard-deletes a single refresh token.

**Returns:** None

---

#### `revoke_all_refresh_tokens(user_id)`
Hard-deletes all refresh tokens for a user. Forces full re-login.

**Returns:** None

---

#### `cleanup_expired_refresh_tokens()`
Deletes all refresh tokens whose `expires_at < now`. Called by the periodic cleanup task.

**Returns:** None

---

#### `count_active_refresh_tokens(user_id)`
Returns count of non-expired refresh tokens for a user. Used to enforce a maximum active session limit.

**Returns:** `int`

---

#### `expire_oldest_refresh_tokens(user_id, keep)`
Deletes the oldest refresh tokens for a user, keeping only the `keep` most recent.

| Param | Type | Notes |
|---|---|---|
| `keep` | int | Number of tokens to retain |

**Returns:** `int` — number of tokens deleted

---

## Helpers

#### `load_build_token_map()`
Returns `{build_token: user_id}` for all builds with a non-null token. Loaded into memory at startup for fast token lookups.

**Returns:** `dict[str, str]`

---

#### `load_sign_key_map()`
Returns `{build_token: server_sign_privkey_pem}` for builds that have a sign key. Used to verify command signatures.

**Returns:** `dict[str, str]`

---

#### `is_license_active(user_id)`
Returns True if the user has a valid, non-revoked, non-expired license.

**Returns:** `bool`

---

## Campaigns

#### `create_campaign(name, description, created_by)`
Creates a campaign and automatically adds the creator as an `admin` member.

**Returns:** `dict` — `id, name, description, created_by, created_at, status`

---

#### `get_campaign(campaign_id)`
Returns a single campaign by ID.

**Returns:** `dict | None`

---

#### `list_campaigns_for_user(user_id)`
Returns campaigns the user is a member of, newest first.

**SQL:** `SELECT c.* FROM campaigns c JOIN campaign_members cm ON c.id = cm.campaign_id WHERE cm.user_id = ?`

**Returns:** `list[dict]`

---

#### `list_all_campaigns()`
Returns all campaigns. Admin view.

**Returns:** `list[dict]`

---

#### `update_campaign(campaign_id, **fields)`
Generic campaign update via keyword args.

**Returns:** None

---

#### `delete_campaign(campaign_id)`
Hard-deletes a campaign (cascade deletes members via FK).

**Returns:** None

---

#### `add_campaign_member(campaign_id, user_id, role)`
Adds or replaces a user's membership in a campaign.

| Param | Type | Notes |
|---|---|---|
| `role` | str | `"admin"`, `"operator"`, `"viewer"` |

**Returns:** None

---

#### `remove_campaign_member(campaign_id, user_id)`
Removes a user from a campaign.

**Returns:** None

---

#### `get_campaign_members(campaign_id)`
Returns all members of a campaign with their usernames.

**SQL:** `SELECT cm.user_id, cm.role, u.username FROM campaign_members cm JOIN users u ON cm.user_id = u.id`

**Returns:** `list[dict]`

---

#### `is_campaign_member(campaign_id, user_id)`
Returns True if the user is in the campaign.

**Returns:** `bool`

---

#### `get_active_campaign(user_id)`
Returns the campaign set as the user's active workspace.

**SQL:** `SELECT c.* FROM campaigns c JOIN users u ON u.active_campaign_id = c.id WHERE u.id = ?`

**Returns:** `dict | None`

---

#### `set_active_campaign(user_id, campaign_id)`
Sets or clears the user's active campaign.

| Param | Type | Notes |
|---|---|---|
| `campaign_id` | str\|None | None clears the active campaign |

**Returns:** None

---

#### `get_campaign_member_role(campaign_id, user_id)`
Returns the role string for a user in a campaign.

**Returns:** `str | None` — `"admin"`, `"operator"`, `"viewer"` or None if not a member

---

## Audit Log

#### `insert_audit(user_id, action, detail_json, campaign_id, session_id, ip)`
Appends an audit log entry. This table is append-only — there is no update or delete.

| Param | Type | Notes |
|---|---|---|
| `action` | str | e.g. `"build_created"`, `"session_cmd"`, `"exfil_received"` |
| `detail_json` | str\|None | Serialised detail payload |

**Returns:** None

---

#### `get_audit_log(limit, offset, user_id, campaign_id, session_id, action, ip, since, until, q)`
Flexible audit log query with all filter combinations. `q` does a LIKE search across action, detail_json, ip, session_id, user_id.

**Returns:** `list[dict]`

---

## Live Events

#### `insert_live_event(event)`
Appends an event dict to `live_events`. Used by the implant activity feed.

| Param | Type | Notes |
|---|---|---|
| `event` | dict | Must have `type`; optionally `ts`, `session` (id), `tag` |

**Returns:** None

---

#### `get_live_events(limit, after, before, session_id, event_type)`
Returns event dicts with time range and type/session filters.

**Returns:** `list[dict]` — deserialised from `data_json`

---

#### `delete_old_live_events(before_ts)`
Purges events older than `before_ts`. Called by the retention cleanup task.

**Returns:** None

---

## Loot

#### `insert_loot(session_id, loot_type, data_json, source_file, campaign_id)`
Inserts a structured loot record.

| Param | Type | Notes |
|---|---|---|
| `loot_type` | str | e.g. `"credentials"`, `"cookies"`, `"sysinfo"`, `"keylog"` |
| `source_file` | str\|None | Originating exfil filename |

**Returns:** `str` — loot ID

---

#### `get_loot(limit, offset, loot_type, session_id, campaign_id, user_id)`
Returns loot with optional filters. When `user_id` is set, JOINs to sessions to scope by owner.

**Returns:** `list[dict]`

---

#### `get_loot_by_id(loot_id)`
Returns a single loot record.

**Returns:** `dict | None`

---

## Credential Map

#### `insert_credential(loot_id, username, password_or_hash, domain, url, source, hosts_json)`
Inserts a normalised credential entry linked to a loot record.

| Param | Type | Notes |
|---|---|---|
| `hosts_json` | str\|None | JSON list of associated hostnames/IPs |

**Returns:** None

---

#### `search_credentials(username, domain, campaign_id, limit, user_id)`
Searches credentials with wildcard matching. When `user_id` is set, adds a session JOIN to scope to that user's data.

**Returns:** `list[dict]` — includes `session_id`, `loot_type` from JOIN

---

## Session Tags

#### `add_session_tag(session_id, tag, created_by)`
Adds a tag to a session. `INSERT OR IGNORE` — no error on duplicate.

**Returns:** None

---

#### `remove_session_tag(session_id, tag)`
Removes a specific tag from a session.

**Returns:** None

---

#### `get_session_tags(session_id)`
Returns all tags for a session.

**Returns:** `list[str]`

---

## Session Notes

#### `add_session_note(session_id, user_id, text)`
Creates a free-text note on a session.

**Returns:** `dict` — the new note record

---

#### `get_session_notes(session_id)`
Returns all notes on a session, with author usernames, oldest first.

**SQL:** `SELECT n.*, u.username FROM session_notes n JOIN users u ON n.user_id = u.id`

**Returns:** `list[dict]`

---

#### `delete_session_note(note_id)`
Hard-deletes a note.

**Returns:** None

---

## User Notes (Admin)

#### `add_user_note(user_id, author_id, text)`
Creates an admin note on a user account.

**Returns:** `dict` — the new note record

---

#### `get_user_notes(user_id)`
Returns all notes on a user, with author usernames, newest first.

**Returns:** `list[dict]`

---

#### `delete_user_note(note_id)`
Hard-deletes a note.

**Returns:** None

---

## Session Locks

#### `lock_session(session_id, user_id, duration)`
Acquires an exclusive lock on a session. Returns False if another user already holds a non-expired lock.

| Param | Type | Notes |
|---|---|---|
| `duration` | int | Lock duration in seconds; default 1800 |

**Returns:** `bool` — True if acquired, False if blocked

---

#### `unlock_session(session_id, user_id)`
Releases a session lock. If `user_id` is provided, only releases if the lock is held by that user.

**Returns:** None

---

#### `get_session_lock(session_id)`
Returns the active (non-expired) lock record for a session, with the locking user's username.

**Returns:** `dict | None`

---

## User Permissions

The permission system uses a layered merge:
1. **Tier defaults** (`TIER_LIMITS`) — numeric caps from license tier
2. **Template** (`PERM_TEMPLATES`) — feature matrix from license template
3. **Group permissions** — merged from all groups the user belongs to
4. **Per-user overrides** — stored in `user_permissions`

#### Permission constants

`DEFAULT_PERMISSIONS` — base permission dict with all keys at their "no restriction" defaults (e.g. `max_builds: 0` = unlimited).

`TIER_LIMITS` — numeric limits per tier:

| Tier | max_builds | max_sessions | max_exfil_mb | api_calls/day |
|---|---|---|---|---|
| starter | 20 | 10 | 1,024 | 1,000 |
| basic/standard | 75 | 30 | 5,120 | 5,000 |
| pro | 300 | 150 | 20,480 | 25,000 |
| elite/enterprise | 2,000 | 500 | 102,400 | 100,000 |

`PERM_TEMPLATES` — 7 platform combinations: `windows_only`, `linux_only`, `android_only`, `windows_linux`, `windows_android`, `linux_android`, `all_platforms`. Each controls allowed OS targets, formats, transports, module blocklists, and feature flags.

---

#### `_mk_tpl(os_list, formats, transports, blocked_mods, ...)` *(sync)*
Internal builder that assembles a permission template dict.

**Returns:** `dict`

---

#### `_deep_merge(base, overrides)` *(sync)*
Recursively merges `overrides` into `base`. Nested dicts are merged; scalars are replaced.

**Returns:** `dict`

---

#### `get_default_permissions(tier, template)` *(sync)*
Returns the effective permission dict for a tier+template combination by merging defaults → template → tier limits.

**Returns:** `dict`

---

#### `get_user_permissions(user_id)`
Returns the fully-resolved permission dict for a user: tier+template base → group merges → per-user overrides.

**Returns:** `dict`

---

#### `get_user_permissions_raw(user_id)`
Returns only the per-user override row (not merged with defaults).

**Returns:** `dict | None` — includes `permissions` key (parsed JSON)

---

#### `set_user_permissions(user_id, permissions, updated_by)`
Upserts the per-user permission override using `ON CONFLICT`.

**Returns:** None

---

#### `update_user_permissions(user_id, updates, updated_by)`
Loads current raw overrides, deep-merges `updates` into them, then saves.

**Returns:** `dict` — fully resolved permissions

---

#### `delete_user_permissions(user_id)`
Removes the per-user permission override row. The user falls back to tier defaults.

**Returns:** None

---

#### `list_user_permissions()`
Returns all per-user permission override rows with usernames.

**Returns:** `list[dict]`

---

## Gates

#### `create_gate(gate_id, user_id, token, name, transports_json, listen_port)`
Registers a new gate relay node.

| Param | Type | Notes |
|---|---|---|
| `token` | str | Authentication token for the gate |
| `transports_json` | str | JSON list e.g. `'["tcp","http"]'` |
| `listen_port` | int | Default 443 |

**Returns:** None

---

#### `get_gate_by_token(token)`
Looks up a gate by its token and side-effects `last_seen = now`.

**Returns:** `dict | None`

---

#### `get_gates_for_user(user_id)`
Returns all gates owned by a user.

**Returns:** `list[dict]`

---

#### `get_all_gates()`
Returns all gates. Admin view.

**Returns:** `list[dict]`

---

#### `delete_gate(gate_id)`
Hard-deletes a gate record.

**Returns:** None

---

#### `get_all_gate_tokens()`
Returns a set of all gate tokens. Loaded into memory at startup for fast token validation.

**Returns:** `set[str]`

---

#### `get_gate_token_to_id_map()`
Returns `{token: gate_id}` for all gates. Used to resolve the gate_id from an incoming token.

**Returns:** `dict[str, str]`

---

## Scheduled Commands

#### `create_scheduled_command(session_id, command, arg, schedule_cron, next_run, created_by)`
Creates a new scheduled command for a session.

| Param | Type | Notes |
|---|---|---|
| `schedule_cron` | str | Cron expression e.g. `"0 * * * *"` |
| `next_run` | int | Unix ts of next execution |

**Returns:** `str` — scheduled command ID

---

#### `get_scheduled_commands(session_id, enabled_only)`
Returns scheduled commands with optional session and enabled filters.

**Returns:** `list[dict]`

---

#### `get_due_scheduled_commands(now)`
Returns all enabled scheduled commands whose `next_run <= now`. Called by the scheduler loop.

**Returns:** `list[dict]`

---

#### `update_scheduled_next_run(sched_id, next_run)`
Updates the next_run timestamp after a command fires.

**Returns:** None

---

#### `toggle_scheduled_command(sched_id, enabled)`
Enables or disables a scheduled command.

**Returns:** None

---

#### `delete_scheduled_command(sched_id)`
Hard-deletes a scheduled command.

**Returns:** None

---

## Session Command History

#### `record_session_command(session_id, user_id, command, args, status)`
Appends a command to the session's history.

| Param | Type | Notes |
|---|---|---|
| `status` | str | Default `"sent"` |

**Returns:** `str` — command record ID

---

#### `update_session_command(cmd_id, status, result)`
Updates status and/or result on an existing command record.

**Returns:** None

---

#### `get_session_commands(session_id, limit)`
Returns recent command history for a session, newest first.

**Returns:** `list[dict]`

---

## Download Log

#### `record_download(user_id, build_id, filename, ip, user_agent)`
Logs a build file download.

**Returns:** None

---

#### `get_download_log(limit, user_id, build_id)`
Returns download log with optional user/build filters.

**Returns:** `list[dict]`

---

## Admin Alerts

#### `create_admin_alert(alert_type, config_json, created_by)`
Creates an admin alert configuration rule.

| Param | Type | Notes |
|---|---|---|
| `alert_type` | str | e.g. `"new_session"`, `"exfil_threshold"` |
| `config_json` | str | Serialised alert config |

**Returns:** `str` — alert ID

---

#### `get_admin_alerts(enabled_only)`
Returns all admin alert configs.

**Returns:** `list[dict]`

---

#### `update_admin_alert(alert_id, enabled, config_json)`
Updates enable state and/or config on an alert.

**Returns:** None

---

#### `delete_admin_alert(alert_id)`
Hard-deletes an alert config.

**Returns:** None

---

## Playbooks

#### `create_playbook(name, description, trigger_type, trigger_config, steps_json, created_by)`
Creates an automation playbook.

| Param | Type | Notes |
|---|---|---|
| `trigger_type` | str | `"manual"`, `"session_new"`, `"exfil_received"`, etc. |
| `trigger_config` | str | Serialised trigger condition |
| `steps_json` | str | JSON array of step objects |

**Returns:** `str` — playbook ID

---

#### `get_playbooks(enabled_only, user_id)`
Returns playbooks with optional enabled and user filters.

**Returns:** `list[dict]`

---

#### `get_playbook(playbook_id)`
Returns a single playbook.

**Returns:** `dict | None`

---

#### `update_playbook(playbook_id, name, description, trigger_type, trigger_config, steps_json, enabled)`
Updates any combination of playbook fields. Always updates `updated_at`.

**Returns:** None

---

#### `delete_playbook(playbook_id)`
Hard-deletes a playbook.

**Returns:** None

---

#### `get_playbooks_by_trigger(trigger_type)`
Returns enabled playbooks matching a trigger type. Called by the event system to fire automation.

**Returns:** `list[dict]`

---

## Invites

#### `create_invite(code, tier, role, permissions_json, max_uses, expires_at, created_by, template)`
Creates an invite code.

| Param | Type | Notes |
|---|---|---|
| `code` | str | URL-safe invite code |
| `tier` | str | License tier for redeemed accounts |
| `template` | str | Permission template |
| `max_uses` | int | Default 1 (single-use) |

**Returns:** `dict`

---

#### `get_invite_by_code(code)`
Looks up an invite by code.

**Returns:** `dict | None`

---

#### `get_all_invites()`
Returns all invites. Admin view.

**Returns:** `list[dict]`

---

#### `increment_invite_uses(invite_id)`
Atomically increments the use counter.

**Returns:** None

---

#### `deactivate_invite(invite_id)`
Sets `active = 0` without deleting the record.

**Returns:** None

---

#### `delete_invite(invite_id)`
Hard-deletes an invite.

**Returns:** None

---

## Announcements

#### `create_announcement(message, ann_type, target, created_by)`
Creates a broadcast announcement.

| Param | Type | Notes |
|---|---|---|
| `ann_type` | str | `"info"`, `"warning"`, `"critical"` |
| `target` | str | `"all"` or `"users:id1,id2,..."` |

**Returns:** `dict`

---

#### `get_announcements(active_only, exclude_user_id, for_user_id)`
Returns announcements. `exclude_user_id` filters out ones the user has already dismissed. `for_user_id` filters by target audience (handles `users:` prefix targeting).

**Returns:** `list[dict]`

---

#### `dismiss_announcement(ann_id)`
Sets `active = 0` globally (admin dismissal).

**Returns:** `bool`

---

#### `dismiss_announcement_for_user(user_id, ann_id)`
Records a per-user dismissal in `announcement_dismissals`. The announcement stays active for others.

**Returns:** None

---

## User Tags

#### `get_user_tags(user_id)`
Returns all tags applied to a user.

**Returns:** `list[str]`

---

#### `add_user_tag(user_id, tag)`
Adds a tag to a user. `INSERT OR IGNORE`.

**Returns:** `bool`

---

#### `remove_user_tag(user_id, tag)`
Removes a tag from a user.

**Returns:** `bool`

---

#### `get_users_by_tag(tag)`
Returns user IDs of all users with a given tag.

**Returns:** `list[str]`

---

## Alert Rules

#### `get_alert_rules(enabled_only)`
Returns event-based alert rules.

**Returns:** `list[dict]`

---

#### `get_alert_rule(rule_id)`
Returns a single alert rule.

**Returns:** `dict | None`

---

#### `create_alert_rule(name, event_type, field, operator, value, webhook_id)`
Creates an alert rule that fires when a live event matches the condition.

| Param | Type | Notes |
|---|---|---|
| `event_type` | str | Live event type to match |
| `field` | str\|None | Field within event data |
| `operator` | str\|None | `"eq"`, `"gt"`, `"contains"`, etc. |
| `value` | str\|None | Comparison value |
| `webhook_id` | str\|None | FK to alert_thresholds or external webhook config |

**Returns:** `dict`

---

#### `update_alert_rule(rule_id, **fields)`
Updates any fields on a rule.

**Returns:** `bool`

---

#### `delete_alert_rule(rule_id)`
Hard-deletes an alert rule.

**Returns:** `bool`

---

## Alert Thresholds

#### `get_alert_thresholds()`
Returns all metric-based alert thresholds.

**Returns:** `list[dict]`

---

#### `create_alert_threshold(label, metric, operator, value, duration_s, webhook_id)`
Creates a metric threshold alert.

| Param | Type | Notes |
|---|---|---|
| `metric` | str | e.g. `"session_count"`, `"cpu_usage"` |
| `operator` | str | `"gt"`, `"lt"`, `"eq"` |
| `value` | float | Threshold value |
| `duration_s` | int | Sustained duration before firing; 0 = immediate |

**Returns:** `dict`

---

#### `update_alert_threshold(tid, **fields)`
Updates allowed fields: `label`, `metric`, `operator`, `value`, `duration_s`, `webhook_id`, `enabled`.

**Returns:** `bool`

---

#### `delete_alert_threshold(tid)`
Hard-deletes a threshold rule.

**Returns:** `bool`

---

## User Groups

#### `create_group(name, description, permissions, created_by)`
Creates a user group with a permission JSON blob.

**Returns:** `dict`

---

#### `get_groups()`
Returns all groups, eagerly loading member lists.

**Returns:** `list[dict]` — each has `members: [{user_id, username}]` and `permissions: dict`

---

#### `get_group(group_id)`
Returns a single group with members.

**Returns:** `dict | None`

---

#### `update_group(group_id, name, description, permissions)`
Updates any combination of group fields.

**Returns:** None

---

#### `delete_group(group_id)`
Deletes the group and all memberships (cascade handled manually).

**Returns:** None

---

#### `add_group_member(group_id, user_id, added_by)`
Adds a user to a group. `INSERT OR IGNORE`.

**Returns:** None

---

#### `remove_group_member(group_id, user_id)`
Removes a user from a group.

**Returns:** None

---

#### `get_user_groups(user_id)`
Returns all groups a user belongs to, with permissions parsed.

**Returns:** `list[dict]`

---

## IP Rules

#### `get_ip_rules()`
Returns all IP rules across all scopes.

**Returns:** `list[dict]`

---

#### `get_ip_rules_by_type(rule_type)`
Returns rules by type: `"allow"` or `"block"`.

**Returns:** `list[dict]`

---

#### `create_ip_rule(rule_type, scope, ip_pattern, user_id, note, created_by)`
Creates an IP allow/block rule.

| Param | Type | Notes |
|---|---|---|
| `rule_type` | str | `"allow"` or `"block"` |
| `scope` | str | `"global"` or `"user"` |
| `ip_pattern` | str | CIDR or exact IP |
| `user_id` | str\|None | Only relevant for `scope="user"` |

**Returns:** `str` — rule ID

---

#### `delete_ip_rule(rule_id)`
Hard-deletes an IP rule.

**Returns:** None

---

#### `get_user_ip_rules(user_id)`
Returns global rules + user-scoped rules for a user. Used by `ip_filter.py` to evaluate requests.

**SQL:** `WHERE (scope = 'global') OR (scope = 'user' AND user_id = ?)`

**Returns:** `list[dict]`

---

## TOTP

#### `_migrate_totp_replay_columns()` *(internal)*
Adds `last_used_code` and `last_used_at` columns if missing. Migration guard.

**Returns:** None

---

#### `is_totp_replay(user_id, code)`
Returns True if the given code was used in the last 30 seconds. Prevents TOTP replay attacks.

**Returns:** `bool`

---

#### `record_totp_use(user_id, code)`
Records the last-used TOTP code and timestamp.

**Returns:** None

---

#### `upsert_totp_secret(user_id, secret, enabled, pending)`
Creates or replaces the TOTP secret for a user.

| Param | Type | Notes |
|---|---|---|
| `pending` | bool | True while awaiting first verification |

**Returns:** None

---

#### `get_totp_secret(user_id)`
Returns the TOTP record for a user.

**Returns:** `dict | None`

---

#### `delete_totp_secret(user_id)`
Deletes the TOTP secret and all backup codes.

**Returns:** None

---

#### `store_totp_backup_codes(user_id, code_hashes)`
Replaces all backup codes for a user (deletes old ones first).

| Param | Type | Notes |
|---|---|---|
| `code_hashes` | list[str] | Hashed backup codes |

**Returns:** None

---

#### `get_totp_backup_codes(user_id)`
Returns all backup code records.

**Returns:** `list[dict]`

---

#### `use_totp_backup_code(code_id)`
Marks a backup code as used.

**Returns:** None

---

#### `count_totp_backup_codes_remaining(user_id)`
Returns count of unused backup codes.

**Returns:** `int`

---

## Build Presets

#### `get_build_presets(user_id)`
Returns saved build config presets for a user.

**Returns:** `list[dict]` — `id, name, config_json, created_at`

---

#### `save_build_preset(preset_id, user_id, name, config_json)`
Saves a new build preset.

**Returns:** None

---

#### `delete_build_preset(preset_id, user_id)`
Deletes a preset. Scoped to user to prevent deleting others' presets.

**Returns:** `bool` — True if a row was deleted

---

## Chat

#### `chat_get_rooms_for_user(user_id, role)`
Returns all rooms the user can see. Operators/admins/owners see all rooms including `type='support'`. Regular users see only their joined rooms. Each row includes unread message count and, for DMs, the other user's username.

**Returns:** `list[dict]`

---

#### `chat_get_room(room_id)`
Returns a single room record.

**Returns:** `dict | None`

---

#### `chat_is_member(room_id, user_id)`
Returns True if the user is a member of the room.

**Returns:** `bool`

---

#### `chat_get_members(room_id)`
Returns all members of a room with username and role.

**Returns:** `list[dict]`

---

#### `chat_get_member_ids(room_id)`
Returns only user IDs of room members.

**Returns:** `list[str]`

---

#### `chat_create_room(room_id, rtype, name, created_by, member_ids)`
Creates a chat room and adds all `member_ids` as members.

| Param | Type | Notes |
|---|---|---|
| `rtype` | str | `"group"`, `"dm"`, `"support"` |

**Returns:** `dict`

---

#### `chat_get_dm_room(user_a, user_b)`
Looks up a DM room between two users. DM room IDs are `"dm:{sorted_user_ids}"`.

**Returns:** `dict | None`

---

#### `chat_get_reactions(message_id)`
Returns emoji reaction counts for a message.

**Returns:** `dict` — `{emoji: [user_id, ...]}`

---

#### `chat_get_messages(room_id, before_ts, limit)`
Returns messages for a room in chronological order. Supports pagination via `before_ts`. Eagerly loads attachments and reactions.

**Returns:** `list[dict]`

---

#### `chat_insert_message(msg_id, room_id, user_id, username, content, reply_to, gif_url)`
Inserts a new chat message. `ts` is millisecond unix timestamp.

**Returns:** `dict` — the new message

---

#### `chat_edit_message(msg_id, user_id, content)`
Updates message content and sets `edited_at`. Scoped to the author (user_id check in SQL).

**Returns:** `bool` — True if a row was updated

---

#### `chat_delete_message(msg_id, user_id, is_admin_user)`
Soft-deletes a message (sets `deleted=1`). Admins can delete any message; regular users can only delete their own.

**Returns:** `bool`

---

#### `chat_toggle_reaction(message_id, user_id, emoji)`
Toggles an emoji reaction — adds if not present, removes if present.

**Returns:** `dict` — updated reactions for the message

---

#### `chat_mark_read(room_id, user_id)`
Upserts `last_read_ts = now` for the user in the room. Used to compute unread counts.

**Returns:** None

---

#### `chat_add_member(room_id, user_id)`
Adds a user to a room. `INSERT OR IGNORE`.

**Returns:** None

---

#### `chat_insert_attachment(att_id, message_id, filename, mimetype, size, rel_path)`
Records a file attachment on a message.

**Returns:** `dict`

---

#### `chat_get_attachment(att_id)`
Returns an attachment record by ID.

**Returns:** `dict | None`

---

#### `chat_block(blocker_id, blocked_id)`
Creates a block relationship. `INSERT OR IGNORE`.

**Returns:** None

---

#### `chat_unblock(blocker_id, blocked_id)`
Removes a block relationship.

**Returns:** None

---

#### `chat_is_blocked(user_a, user_b)`
Returns True if either user has blocked the other.

**SQL:** `WHERE (blocker_id=? AND blocked_id=?) OR (blocker_id=? AND blocked_id=?)`

**Returns:** `bool`

---

#### `chat_get_blocked_usernames(user_id)`
Returns usernames of users blocked by `user_id`.

**Returns:** `list[str]`

---

#### `chat_delete_room(room_id)`
Fully deletes a room and all its messages, reactions, and attachments. Returns attachment file paths for the caller to clean up from disk.

**Returns:** `list[str]` — `rel_path` values of deleted attachments

---

#### `chat_leave_room(room_id, user_id)`
Removes a user from a room's member list.

**Returns:** None

---

#### `chat_purge_expired(cutoff_ms)`
Hard-deletes messages older than `cutoff_ms` (millisecond timestamp). Returns attachment rel_paths for file cleanup.

**Returns:** `list[str]`

---

## Exfil Archives

#### `create_exfil_archive(user_id, r2_key, presigned_url, expires_at, size_bytes, file_count)`
Registers an exfil ZIP archive that has been uploaded to R2/S3.

| Param | Type | Notes |
|---|---|---|
| `r2_key` | str | Object key in the storage bucket |
| `presigned_url` | str | Time-limited download URL |
| `expires_at` | int | Unix ts when the presigned URL expires |

**Returns:** `dict`

---

#### `get_exfil_archive_by_id(archive_id)`
Returns a single archive record.

**Returns:** `dict | None`

---

#### `update_exfil_archive_url(archive_id, presigned_url)`
Replaces the presigned URL (e.g. after regeneration).

**Returns:** None

---

#### `get_exfil_archives(user_id, limit)`
Returns archives for a user (or all archives with username JOIN if `user_id=None`).

**Returns:** `list[dict]`

---

#### `delete_expired_exfil_archives()`
Hard-deletes archives whose `expires_at < now`. Returns count of deleted rows.

**Returns:** `int`

---

## Detection Events

#### `insert_detection_event(build_id, user_id, edr_name, detected, edr_version, os_version)`
Records an AV/EDR detection test result. Auto-extracts build config fields (`loader_type`, `crypter`, `ollvm`, `sleep_obf`, `techniques`, `target_os`) from the build's `config_json`.

| Param | Type | Notes |
|---|---|---|
| `detected` | bool | True = detected by the EDR |

**Returns:** `str` — event ID

---

#### `get_detection_stats(edr_name, target_os, days)`
Aggregates detection rates grouped by EDR name and by loader type, over the last `days` days.

| Param | Type | Notes |
|---|---|---|
| `days` | int | Default 90 |

**Returns:** `dict` — `{"by_edr": [...], "by_loader": [...]}` each with `total`, `caught`, `detection_rate`
