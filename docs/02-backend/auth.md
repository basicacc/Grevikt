---
tags: [grevikt, backend]
---

# auth.py + totp.py — Authentication

---

## auth.py — JWT Tokens

### Secret Key

Loaded from `JWT_SECRET` env var, then `.jwt_secret` file, then generated fresh and saved:

```python
JWT_SECRET = _load_or_create_secret()
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE = 15 * 60       # 15 minutes
REFRESH_TOKEN_EXPIRE = 7 * 24 * 3600  # 7 days
```

**Persist `.jwt_secret`** between restarts — losing it invalidates all active sessions.

---

### Token Types

#### Access Token

```json
{
  "sub": "<user_id>",
  "role": "operator",
  "type": "access",
  "tv": 3,
  "iat": 1725000000,
  "exp": 1725000900,
  "impersonated_by": "<admin_id>"  // optional
}
```

- `tv` = token version. Must match `users.token_version`. If token's `tv` < DB value, the token is revoked.
- `impersonated_by` is set when an admin impersonates another user.

#### Refresh Token

```json
{
  "sub": "<user_id>",
  "type": "refresh",
  "jti": "<uuid hex>",
  "tv": 3,
  "iat": 1725000000,
  "exp": 1725604800
}
```

Stored in `refresh_tokens` DB table by `jti`. Must be present in DB and unexpired to be valid.

#### TOTP Pending Token

Short-lived (5 minutes). Used when login succeeds but TOTP is not yet verified:

```json
{
  "sub": "<user_id>",
  "type": "totp_pending",
  "jti": "<uuid hex>",
  "iat": ...,
  "exp": ...
}
```

---

### Functions

| Function | Description |
|---|---|
| `hash_password(pw)` | bcrypt hash |
| `check_password(pw, hashed)` | bcrypt verify |
| `create_access_token(user_id, role, ...)` | Returns JWT string |
| `create_refresh_token(user_id, tv)` | Returns `(token, jti)` |
| `decode_access_token(token)` | Decodes and validates type=access |
| `decode_refresh_token(token)` | Decodes and validates type=refresh |
| `create_totp_pending_token(user_id)` | Short-lived pre-TOTP token |
| `decode_totp_pending_token(token)` | Decode pending token |
| `consume_totp_pending_token(data)` | Mark JTI as used (replay protection) |

---

## totp.py — TOTP / HOTP

Uses `pyotp` for TOTP generation and verification (RFC 6238).

### Setup Flow

1. `GET /api/auth/totp/setup` — generates secret, stores `pending=1` in `totp_secrets` table
2. Returns QR code URI for authenticator app
3. User scans and enters first code
4. `POST /api/auth/totp/enable` — verifies code, sets `enabled=1, pending=0`

### Verify Flow (Login)

1. User logs in with username/password → gets `totp_pending_token`
2. Frontend sends TOTP code + pending token to `POST /api/auth/totp/verify`
3. Server verifies TOTP with `pyotp.TOTP(secret).verify(code, valid_window=1)`
4. On success: returns access + refresh tokens

### Backup Codes

10 one-time backup codes generated at setup time. Stored as bcrypt hashes in `totp_backup_codes`.

When a backup code is used: `used=1, used_at=<ts>` set in DB.

### DB Schema: `totp_secrets`

| Column | Type | Description |
|---|---|---|
| `user_id` | TEXT PK | FK → users |
| `secret` | TEXT | base32 TOTP secret |
| `enabled` | INTEGER | 1 if active |
| `pending` | INTEGER | 1 during setup |
| `created_at` | INTEGER | unix ts |
| `last_used_code` | TEXT | for replay prevention |
| `last_used_at` | INTEGER | |

---

## Token Version (Forced Invalidation)

`users.token_version` (integer, default 1) is incremented by `increment_token_version()` whenever:
- Password is changed
- Admin revokes sessions
- Admin disables account

All existing access tokens with `tv < current version` are rejected by the middleware.

---

## Impersonation

Admins can impersonate users (`POST /api/admin/users/{id}/impersonate`). The resulting access token has `impersonated_by: <admin_id>` in the payload. The middleware sets `user["impersonated_by"]` so audit logs can record it.
