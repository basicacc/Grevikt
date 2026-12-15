import os
import time
import uuid
from pathlib import Path
import bcrypt
import jwt

_SECRET_FILE = Path(__file__).parent.parent / ".jwt_secret"


def _load_or_create_secret() -> str:
    env = os.environ.get("JWT_SECRET")
    if env:
        return env
    if _SECRET_FILE.exists():
        return _SECRET_FILE.read_text().strip()
    secret = os.urandom(32).hex()
    _SECRET_FILE.write_text(secret)
    return secret


JWT_SECRET = _load_or_create_secret()
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE = 15 * 60       # 15 minutes
REFRESH_TOKEN_EXPIRE = 7 * 24 * 3600  # 7 days


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def check_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_access_token(user_id: str, role: str, impersonated_by: str = None,
                        token_version: int = 1, expire: int = None) -> str:
    now = int(time.time())
    payload = {
        "sub": user_id,
        "role": role,
        "type": "access",
        "tv": token_version,
        "iat": now,
        "exp": now + (expire or ACCESS_TOKEN_EXPIRE),
    }
    if impersonated_by:
        payload["impersonated_by"] = impersonated_by
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def create_refresh_token(user_id: str, token_version: int = 1,
                         expire: int = None) -> tuple[str, str]:
    now = int(time.time())
    jti = uuid.uuid4().hex
    payload = {
        "sub": user_id,
        "type": "refresh",
        "jti": jti,
        "tv": token_version,
        "iat": now,
        "exp": now + (expire or REFRESH_TOKEN_EXPIRE),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token, jti


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None


def decode_access_token(token: str) -> dict | None:
    data = decode_token(token)
    if data and data.get("type") == "access":
        return data
    return None


def decode_refresh_token(token: str) -> dict | None:
    data = decode_token(token)
    if data and data.get("type") == "refresh":
        return data
    return None


TOTP_PENDING_EXPIRE = 5 * 60  # 5 minutes

# Pending (challenge) tokens that are consumed separately from the one-time
# challenge itself. A challenged login may use /totp/verify several times
# (wrong code, then right code) and may switch to /totp/setup + /totp/enable
# (enrolment). Only the successful outcome is single-use, enforced via "purpose".
TOTP_PURPOSE_LOGIN = "login"
TOTP_PURPOSE_ENROLL = "enroll"
TOTP_PURPOSE_DISABLE = "disable"


def create_totp_pending_token(user_id: str, purpose: str | None = None) -> str:
    """Short-lived token proving a successful password check for ``user_id``.

    ``purpose`` (optional) binds the token to one terminal action so that it can
    only ever be redeemed once, e.g. ``enroll`` is burned when 2FA is enabled.
    Login challenges carry no purpose and may be retried until they expire.
    """
    now = int(time.time())
    payload = {
        "sub": user_id,
        "type": "totp_pending",
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": now + TOTP_PENDING_EXPIRE,
    }
    if purpose:
        payload["purpose"] = purpose
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_totp_pending_token(token: str) -> dict | None:
    data = decode_token(token)
    if data and data.get("type") == "totp_pending":
        return data
    return None


def consume_totp_pending_token(data: dict) -> bool:
    """Mark a pending token as used. Returns False if already consumed.

    The used-JTI set lives in the process, which means a restart forgets it,
    so this is a best-effort guard for tokens that *carry a purpose*
    (enroll/disable). The login challenge itself is not consumed here; TOTP
    code replay is prevented in the database by ``totp_secrets.last_used_code``.
    """
    jti = data.get("jti")
    if not jti:
        return False
    if jti in _used_pending_jtis:
        return False
    _used_pending_jtis.add(jti)
    if len(_used_pending_jtis) > 4096:
        # Bounded growth; tokens expire after TOTP_PENDING_EXPIRE anyway.
        _used_pending_jtis.clear()
    return True


def totp_pending_burned(data: dict) -> bool:
    """True if this purpose-bound token has already been redeemed."""
    jti = data.get("jti")
    return bool(jti) and jti in _used_pending_jtis


_used_pending_jtis: set[str] = set()
