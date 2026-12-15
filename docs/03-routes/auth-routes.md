---
tags: [grevikt, routes, auth]
---

# Auth Routes & Settings Routes

`backend/routes/auth_routes.py`

Two routers:
- `router` — prefix `/api/auth`
- `settings_router` — prefix `/api/settings`

---

## Login Flow

```
POST /api/auth/login
  → rate-limit check (20 req / 60s per IP)
  → bcrypt verify
  → TOTP check:
      admin/owner without TOTP set up → {requires_totp_setup: true, totp_pending_token}
      user with TOTP enabled → {requires_totp: true, totp_pending_token}
      no TOTP → issue tokens directly
POST /api/auth/totp/verify   ← submit OTP code with totp_pending_token
POST /api/auth/refresh       ← exchange refresh_token for new access_token
POST /api/auth/logout        ← revokes refresh token JTI
```

### Token issuance (`_issue_tokens`)

Creates access + refresh pair; stores refresh JTI in DB. Returns:

```json
{
  "user": {"id": "...", "username": "...", "role": "..."},
  "access_token": "...",
  "refresh_token": "..."
}
```

Flags `force_password_change` or `password_expired` in the user object if applicable.

---

## Auth Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/auth/login` | Username + password; returns tokens or TOTP challenge |
| `POST` | `/api/auth/refresh` | Refresh token → new access token |
| `POST` | `/api/auth/logout` | Revoke refresh token |
| `GET` | `/api/auth/me` | Current user profile, quotas, license info |
| `POST` | `/api/auth/password` | Change password (verifies current pw, checks policy) |
| `POST` | `/api/auth/onboarding/complete` | Mark onboarding tour as done |

### Invite System

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/auth/invite/{code}` | Validate invite code |
| `POST` | `/api/auth/invite/{code}/redeem` | Register via invite (creates user + license + permissions) |

Invite redemption:
1. Validates invite (active, not expired, uses < max_uses)
2. Creates user with invite's `role`
3. Generates a license with invite's `tier` (365 days)
4. Applies invite's `permissions_json` to user permissions
5. Sends email verification if SMTP configured
6. Increments invite uses; deactivates if max_uses reached
7. Fires `notify_invite_used` webhook

---

## TOTP Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/auth/totp/status` | Is TOTP enabled/required, backup codes remaining |
| `POST` | `/api/auth/totp/setup` | Generate secret + QR code (begins setup) |
| `POST` | `/api/auth/totp/enable` | Verify first code + activate; returns backup codes |
| `POST` | `/api/auth/totp/verify` | Complete login with OTP or backup code |
| `POST` | `/api/auth/totp/disable` | Disable (requires code + password; forbidden for admin/owner) |
| `POST` | `/api/auth/totp/backup-codes/regenerate` | Regenerate backup codes (requires valid OTP) |

### TOTP Pending Token

A short-lived JWT (`totp_pending_token`) is used to carry `user_id` through the two-step login without a full session:

```
Login → {requires_totp: true, totp_pending_token: "..."}
POST /totp/verify {totp_pending_token: "...", code: "123456"}
→ tokens issued
```

The token is single-use (`consume_totp_pending_token` removes it from the in-memory set).

---

## User Notifications

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/auth/notifications` | List user notifications |
| `GET` | `/api/auth/notifications/count` | Unread count |
| `POST` | `/api/auth/notifications/{id}/read` | Mark one read |
| `POST` | `/api/auth/notifications/read-all` | Mark all read |

---

## User Search

```
GET /api/auth/users/search?q=foo
```

Returns `[{id, username}]`. Non-admins only see users who share a campaign.

---

## Settings Routes (`/api/settings`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/settings/relay-info` | Discord invite URL + Telegram bot username |
| `POST` | `/api/settings/notifications` | Save Discord/Telegram notification config |
| `DELETE` | `/api/settings/notifications/{type}` | Remove notification config |
| `GET` | `/api/settings/domain` | Get custom domain |
| `POST` | `/api/settings/domain` | Set custom domain (pre-fills build form host) |
| `GET` | `/api/settings/password-policy` | Public password requirements |

### API Keys (`/api/settings/api-keys`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/settings/api-keys` | List keys (no secret returned) |
| `POST` | `/api/settings/api-keys` | Create key (returns raw `gvk_...` once) |
| `DELETE` | `/api/settings/api-keys/{id}` | Revoke key (soft delete) |
| `DELETE` | `/api/settings/api-keys/{id}/permanent` | Hard delete key |

Max 10 active keys per user. Keys have optional scopes and expiry. Raw key only shown on creation.

---

## Security Details

- **Rate limiting**: 20 login attempts per IP per 60s (in-memory sliding window)
- **Brute force**: ≥5 failures in 5 min → auto-suspend non-admin users; admin gets notified instead
- **Timing attack prevention**: dummy `check_password` call even when user not found
- **Maintenance mode**: non-admin logins return 503 with configured message
- **Token version**: `token_version` field on user invalidates all older tokens on increment
