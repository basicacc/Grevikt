---
tags: [grevikt, routes, email, auth]
---

# Email Routes

`backend/routes/email_routes.py` handles password reset and email verification flows.

---

## Rate Limiting

Two in-memory dicts track request timestamps:

| Dict | Key | Window | Max |
|---|---|---|---|
| `_reset_by_email` | email address | 1800 s | 1 |
| `_reset_by_ip` | client IP | 1800 s | 1 |

Both use `_RESET_WINDOW = 1800` and `_RESET_MAX = 1`. A request is rejected (429) if either key has an entry within the window.

---

## Endpoints

### `POST /api/auth/request-password-reset`

Sends a password reset email.

**Body:** `{ "email": "..." }`

**Flow:**
1. Rate-check by email + IP (1800 s window, max 1 request)
2. Look up user by email via `db.get_user_by_email`
3. If found: generate a `secrets.token_hex(32)` token, store via `db.create_email_token(user_id, token, "password_reset", ttl=3600)`
4. Send email via configured SMTP (subject: "Password Reset") with reset link
5. Always returns 200 (no email enumeration)

---

### `POST /api/auth/reset-password`

Consumes a reset token and sets a new password.

**Body:** `{ "token": "...", "new_password": "..." }`

**Flow:**
1. Validate token via `db.get_email_token(token, "password_reset")`
2. Check token not expired (`expires_at > now`)
3. bcrypt-hash the new password
4. `db.update_user(user_id, password_hash=..., force_password_change=0)`
5. `db.delete_email_token(token)` — single-use
6. `db.increment_token_version(user_id)` — invalidates all existing sessions

---

### `POST /api/auth/set-email`

Sets or changes the user's email address. Requires auth.

**Body:** `{ "email": "..." }`

**Flow:**
1. Check email not already taken by another user
2. Store new email with `email_verified = 0`
3. Generate verification token, send confirmation email
4. Returns 200

---

### `POST /api/auth/verify-email`

Marks an email as verified.

**Body:** `{ "token": "..." }`

**Flow:**
1. Validate token via `db.get_email_token(token, "email_verify")`
2. `db.update_user(user_id, email_verified=1)`
3. `db.delete_email_token(token)`

---

### `GET /api/auth/email-status`

Returns current email + verified status for the authenticated user.

**Response:** `{ "email": "...", "email_verified": true/false }`

---

## See Also

- [[auth]] — JWT auth middleware
- [[database]] — `create_email_token`, `get_email_token`, `delete_email_token`
- [[auth-routes]] — login, register, TOTP
