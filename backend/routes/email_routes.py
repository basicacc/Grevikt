"""
Email-related auth routes:
  POST /api/auth/password-reset/request
  POST /api/auth/password-reset/confirm
  POST /api/auth/email/set
  POST /api/auth/email/send-verify
  POST /api/auth/email/confirm
"""
import time

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from starlette.requests import Request

from .. import database as db
from ..auth import hash_password
from ..http_utils import request_json

router = APIRouter()


def _get_user(request: Request) -> dict | None:
    return getattr(request.state, "user", None)


async def _get_server_domain(request: Request) -> str:
    from ..server_config import get_config
    cfg = await get_config()
    domain = cfg.get("server_domain", "").rstrip("/")
    if not domain:
        # Fall back to request origin
        domain = str(request.base_url).rstrip("/")
    return domain


# ── Password reset ─────────────────────────────────────────────────────────────

# Rate limit: max 3 requests per email and per IP within a 10-minute window
_reset_by_email: dict[str, list[float]] = {}
_reset_by_ip: dict[str, list[float]] = {}
_RESET_WINDOW = 1800  # seconds
_RESET_MAX = 1

def _check_reset_rate(store: dict, key: str) -> bool:
    now = time.time()
    hits = [t for t in store.get(key, []) if now - t < _RESET_WINDOW]
    store[key] = hits
    if len(hits) >= _RESET_MAX:
        return False
    hits.append(now)
    store[key] = hits
    return True


@router.post("/password-reset/request")
async def request_password_reset(request: Request):
    body = await request_json(request)
    email = (body.get("email") or "").strip().lower()
    if not email:
        return JSONResponse({"error": "Email required"}, 400)

    ip = request.client.host if request.client else "unknown"
    if not _check_reset_rate(_reset_by_ip, ip) or not _check_reset_rate(_reset_by_email, email):
        # Still return generic success to avoid enumeration
        return {"ok": True, "msg": "If that email is registered and verified, a reset link has been sent."}

    # Always respond success to prevent email enumeration
    user = await db.get_user_by_email(email)
    if user and user.get("email_verified"):
        try:
            from ..server_config import get_config
            cfg = await get_config()
            if cfg.get("smtp_enabled"):
                token = await db.create_email_token(user["id"], "reset", expires_in=3600)
                domain = await _get_server_domain(request)
                link = f"{domain}/#/reset-password/{token}"
                from ..mailer import send_password_reset
                import asyncio
                asyncio.ensure_future(send_password_reset(email, user["username"], link))
        except Exception:
            pass
    return {"ok": True, "msg": "If that email is registered and verified, a reset link has been sent."}


@router.post("/password-reset/confirm")
async def confirm_password_reset(request: Request):
    body = await request_json(request)
    token_str = (body.get("token") or "").strip()
    new_password = body.get("new_password") or ""
    if not token_str or not new_password:
        return JSONResponse({"error": "Token and new_password required"}, 400)
    if len(new_password) < 8:
        return JSONResponse({"error": "Password must be at least 8 characters"}, 400)

    row = await db.get_email_token(token_str)
    if not row or row["type"] != "reset":
        return JSONResponse({"error": "Invalid or expired token"}, 400)
    if row["used"]:
        return JSONResponse({"error": "Token already used"}, 400)
    if row["expires_at"] < int(time.time()):
        return JSONResponse({"error": "Token expired"}, 400)

    await db.mark_email_token_used(row["id"])
    pw_hash = hash_password(new_password)
    await db.update_user(row["user_id"], password_hash=pw_hash, force_password_change=0)
    # Bump token_version to invalidate all existing sessions
    await db.increment_token_version(row["user_id"])
    return {"ok": True}


# ── Email set / verify ──────────────────────────────────────────────────────────

@router.post("/email/set")
async def set_email(request: Request):
    user = _get_user(request)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)
    body = await request_json(request)
    email = (body.get("email") or "").strip().lower()
    if not email or "@" not in email:
        return JSONResponse({"error": "Valid email required"}, 400)

    password = body.get("password") or ""
    if not password:
        return JSONResponse({"error": "Password required"}, 400)
    full_user = await db.get_user_by_id(user["id"])
    from ..auth import check_password
    if not full_user or not check_password(password, full_user["password_hash"]):
        return JSONResponse({"error": "Incorrect password"}, 403)

    # Check uniqueness
    existing = await db.get_user_by_email(email)
    if existing and existing["id"] != user["id"]:
        return JSONResponse({"error": "Email already in use"}, 409)

    await db.update_user(user["id"], email=email, email_verified=0)

    # Send verification email if SMTP is enabled
    try:
        from ..server_config import get_config
        cfg = await get_config()
        if cfg.get("smtp_enabled"):
            token = await db.create_email_token(user["id"], "verify", expires_in=86400)
            domain = await _get_server_domain(request)
            link = f"{domain}/#/verify-email/{token}"
            from ..mailer import send_email_verify
            import asyncio
            asyncio.ensure_future(send_email_verify(email, user["username"], link))
    except Exception:
        pass

    return {"ok": True, "email": email, "email_verified": False,
            "msg": "Email set. Check your inbox for a verification link."}


@router.post("/email/send-verify")
async def resend_verify(request: Request):
    user = _get_user(request)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)
    full_user = await db.get_user_by_id(user["id"])
    email = full_user.get("email") if full_user else None
    if not email:
        return JSONResponse({"error": "No email address set"}, 400)
    if full_user.get("email_verified"):
        return {"ok": True, "msg": "Already verified"}

    try:
        from ..server_config import get_config
        cfg = await get_config()
        if not cfg.get("smtp_enabled"):
            return JSONResponse({"error": "SMTP not configured"}, 503)
        token = await db.create_email_token(user["id"], "verify", expires_in=86400)
        domain = await _get_server_domain(request)
        link = f"{domain}/#/verify-email/{token}"
        from ..mailer import send_email_verify
        import asyncio
        asyncio.ensure_future(send_email_verify(email, full_user["username"], link))
    except Exception as e:
        return JSONResponse({"error": str(e)}, 500)

    return {"ok": True, "msg": "Verification email sent"}


@router.post("/email/confirm")
async def confirm_email(request: Request):
    body = await request_json(request)
    token_str = (body.get("token") or "").strip()
    if not token_str:
        return JSONResponse({"error": "Token required"}, 400)

    row = await db.get_email_token(token_str)
    if not row or row["type"] != "verify":
        return JSONResponse({"error": "Invalid or expired token"}, 400)
    if row["used"]:
        return JSONResponse({"error": "Token already used"}, 400)
    if row["expires_at"] < int(time.time()):
        return JSONResponse({"error": "Token expired"}, 400)

    await db.mark_email_token_used(row["id"])
    await db.update_user(row["user_id"], email_verified=1)
    return {"ok": True, "msg": "Email verified successfully"}
