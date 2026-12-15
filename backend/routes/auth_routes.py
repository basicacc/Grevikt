import asyncio
import json
import time as _time
from collections import defaultdict

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse

# Per-IP login rate limiting: max 20 attempts per 60 seconds
_LOGIN_WINDOW = 60
_LOGIN_MAX = 20
_ip_login_attempts: dict[str, list[float]] = defaultdict(list)


def _check_login_rate_limit(ip: str) -> bool:
    now = _time.time()
    attempts = _ip_login_attempts[ip]
    _ip_login_attempts[ip] = [t for t in attempts if now - t < _LOGIN_WINDOW]
    if len(_ip_login_attempts[ip]) >= _LOGIN_MAX:
        return False
    _ip_login_attempts[ip].append(now)
    return True

from ..auth import (
    hash_password, check_password,
    create_access_token, create_refresh_token,
    decode_refresh_token,
    create_totp_pending_token, decode_totp_pending_token, consume_totp_pending_token,
)
from ..totp import (
    generate_totp_secret, get_totp_qr_png_b64, get_totp_uri,
    verify_totp, totp_step, totp_now, PERIOD,
    generate_backup_codes,
    hash_backup_code, verify_backup_code,
)
from ..auth import TOTP_PURPOSE_ENROLL, totp_pending_burned
from .. import database as db
from ..audit import log_action
from ..state import ALL_ADMIN_ROLES
from ..http_utils import request_json
from .. import session_cookie


router = APIRouter(prefix="/api/auth", tags=["auth"])
settings_router = APIRouter(prefix="/api/settings", tags=["settings"])

TOTP_ROLES = {"admin", "owner"}

# A real bcrypt hash of a random throwaway password, used only to burn the same
# CPU time as a genuine comparison when the username does not exist.
_DUMMY_BCRYPT_HASH = "$2b$12$Xk0y8nZ2nqHZyLpQ6s2VQeJmXjJb1sVYc7hUv8m5tLm0nWq3Wm9eS"


def _safe_check_password(password: str, hashed: str) -> bool:
    """bcrypt.checkpw that treats a corrupt/legacy hash as a mismatch, not a 500."""
    if not hashed:
        return False
    try:
        return check_password(password, hashed)
    except (ValueError, TypeError):
        return False


# TOTP challenge brute-force protection: after this many wrong codes for the
# same account, further attempts are refused until the window rolls over.
TOTP_MAX_FAILURES = 8
TOTP_FAILURE_WINDOW = 15 * 60

# Per-IP rate limit for TOTP code submission (guards against spraying codes
# across many accounts from one source).
_totp_ip_attempts: dict[str, list[float]] = defaultdict(list)
_TOTP_IP_WINDOW = 60
_TOTP_IP_MAX = 30


def _check_totp_rate_limit(ip: str) -> bool:
    now = _time.time()
    attempts = [t for t in _totp_ip_attempts[ip] if now - t < _TOTP_IP_WINDOW]
    _totp_ip_attempts[ip] = attempts
    if len(attempts) >= _TOTP_IP_MAX:
        return False
    attempts.append(now)
    return True


async def _issue_tokens(user: dict, request: Request | None = None,
                        response: Response | None = None) -> dict:
    import time
    from ..server_config import get_token_expiry
    from ..password_policy import get_policy as _gp, is_password_expired as _ipe

    access_exp, refresh_exp = await get_token_expiry()
    tv = user.get("token_version", 1) or 1
    access = create_access_token(user["id"], user["role"], token_version=tv, expire=access_exp)
    refresh, jti = create_refresh_token(user["id"], token_version=tv, expire=refresh_exp)
    await db.store_refresh_token(jti, user["id"], int(time.time()) + refresh_exp)

    resp_user = {"id": user["id"], "username": user["username"], "role": user["role"]}
    if user.get("force_password_change"):
        resp_user["force_password_change"] = True
    else:
        _pol = await _gp()
        if _ipe(user, _pol):
            resp_user["password_expired"] = True

    # The browser never sees these tokens: they go into HttpOnly cookies. The
    # JSON body still carries them for scripts and for API clients that send
    # Authorization: Bearer.
    if request is not None and response is not None:
        session_cookie.set_session_cookies(request, response, access, refresh,
                                           access_exp, refresh_exp)

    return {"user": resp_user, "access_token": access, "refresh_token": refresh}


@router.post("/register")
async def register(request: Request):
    return JSONResponse({"error": "Registration is disabled. Contact admin."}, 403)


@router.get("/invite/{code}")
async def validate_invite(code: str):
    inv = await db.get_invite_by_code(code)
    if not inv or not inv.get("active"):
        return JSONResponse({"error": "Invalid or expired invite"}, 404)
    import time as _t
    if inv.get("expires_at") and inv["expires_at"] < _t.time():
        return JSONResponse({"error": "Invite has expired"}, 410)
    if inv["uses"] >= inv["max_uses"]:
        return JSONResponse({"error": "Invite has reached max uses"}, 410)
    return {"valid": True, "tier": inv["tier"], "role": inv["role"]}


@router.post("/invite/{code}/redeem")
async def redeem_invite(code: str, request: Request):
    inv = await db.get_invite_by_code(code)
    if not inv or not inv.get("active"):
        return JSONResponse({"error": "Invalid or expired invite"}, 404)

    import time as _t
    if inv.get("expires_at") and inv["expires_at"] < _t.time():
        return JSONResponse({"error": "Invite has expired"}, 410)
    if inv["uses"] >= inv["max_uses"]:
        return JSONResponse({"error": "Invite has reached max uses"}, 410)

    body = await request_json(request)
    username = (body.get("username") or "").strip()
    password = body.get("password") or ""
    discord_raw = (body.get("discord") or "").strip()
    email_raw = (body.get("email") or "").strip().lower()

    if not username or len(username) < 3 or len(username) > 32:
        return JSONResponse({"error": "Username must be 3-32 characters"}, 400)
    if not password or len(password) < 6:
        return JSONResponse({"error": "Password must be at least 6 characters"}, 400)

    from ..password_policy import get_policy, validate_password, record_password as _record_pw
    policy = await get_policy()
    pw_errors = validate_password(password, policy)
    if pw_errors:
        return JSONResponse({"error": "; ".join(pw_errors)}, 400)

    existing = await db.get_user_by_username(username)
    if existing:
        return JSONResponse({"error": "Username already taken"}, 409)

    if email_raw and "@" in email_raw:
        email_taken = await db.get_user_by_email(email_raw)
        if email_taken:
            return JSONResponse({"error": "Email already in use"}, 409)

    discord_id = discord_raw if (discord_raw and discord_raw.isdigit() and 15 <= len(discord_raw) <= 20) else None
    discord_username = discord_raw if (discord_raw and not discord_id) else None

    pw_hash = hash_password(password)
    role = inv.get("role", "user")
    user = await db.create_user(username, pw_hash, role=role, discord_id=discord_id)
    await _record_pw(user["id"], pw_hash)
    import time as _tp
    updates = {"password_changed_at": int(_tp.time())}
    if policy.get("force_change_on_create"):
        updates["force_password_change"] = 1
    if email_raw and "@" in email_raw:
        updates["email"] = email_raw
        updates["email_verified"] = 0
    await db.update_user(user["id"], **updates)

    _verify_token = None
    if email_raw and "@" in email_raw:
        try:
            from ..server_config import get_config as _gcfg
            _cfg = await _gcfg()
            if _cfg.get("smtp_enabled"):
                from ..database import create_email_token
                _verify_token = await create_email_token(user["id"], "verify", expires_in=86400)
                _domain = str(request.base_url).rstrip("/")
                _link = f"{_domain}/#/verify-email/{_verify_token}"
                from ..mailer import send_email_verify
                asyncio.ensure_future(send_email_verify(email_raw, username, _link))
        except Exception:
            pass

    from ..license import canonical_tier
    inv_template = inv.get("template", "") or ""
    _bad_tier = False
    try:
        tier = canonical_tier(inv.get("tier"))
    except ValueError:
        # An invite minted before validation existed carries a template name in its
        # tier column. Grant the template it clearly meant, on the base plan.
        from ..database import PERM_TEMPLATES as _TPL
        _legacy = (inv.get("tier") or "").strip()
        tier = "basic"
        if not inv_template and _legacy in _TPL:
            inv_template = _legacy
        _bad_tier = True
    from ..license import generate_license
    import json as _json
    import time as _tt
    lic_org = discord_username or discord_id or f"invite:{inv['id'][:8]}"
    lic_key = generate_license(
        org=lic_org, tier=tier, days=365, seats=1,
        discord_id=discord_id, discord_username=discord_username)
    if lic_key:
        now = int(_tt.time())
        lic_id = db.new_id()
        from ..license import license_key_hash as _lkh, verify_license as _vl
        payload = _vl(lic_key)
        await db.create_license(
            license_id=lic_id, key_hash=_lkh(lic_key),
            org=lic_org, tier=tier, template=inv_template, seats=1,
            expires_at=now + 365 * 86400,
            raw_payload=_json.dumps(payload), user_id=user["id"])
        await db.update_user(user["id"], license_id=lic_id)

    if inv.get("permissions_json"):
        try:
            perms = _json.loads(inv["permissions_json"])
            await db.set_user_permissions(user["id"], perms)
        except Exception:
            pass

    await db.increment_invite_uses(inv["id"])
    if inv["uses"] + 1 >= inv["max_uses"]:
        await db.deactivate_invite(inv["id"])

    await log_action(user["id"], "invite_redeem",
                     {"invite_code": code, "tier": tier, "template": inv_template,
                      "role": role, "tier_repaired": _bad_tier})
    from ..webhooks import notify_invite_used
    asyncio.ensure_future(notify_invite_used(
        username=user["username"], invite_code=code, tier=tier,
    ))

    from ..server_config import get_token_expiry as _gte2
    _ae2, _re2 = await _gte2()

    tv = user.get("token_version", 1) or 1
    access = create_access_token(user["id"], user["role"], token_version=tv, expire=_ae2)
    refresh, jti2 = create_refresh_token(user["id"], token_version=tv, expire=_re2)
    await db.store_refresh_token(jti2, user["id"], int(__import__('time').time()) + _re2)

    body_out = {
        "ok": True,
        "access_token": access,
        "refresh_token": refresh,
        "user": {"id": user["id"], "username": user["username"], "role": user["role"]},
    }
    if _verify_token:
        body_out["verify_token"] = _verify_token
    resp = JSONResponse(body_out)
    session_cookie.set_session_cookies(request, resp, access, refresh, _ae2, _re2)
    return resp


@router.post("/login")
async def login(request: Request, response: Response):
    body = await request_json(request)
    username = (body.get("username") or "").strip()
    password = body.get("password") or ""

    if not username or not password:
        return JSONResponse({"error": "Username and password required"}, 400)

    ip = request.client.host if request.client else ""
    ua = request.headers.get("user-agent", "")

    if not _check_login_rate_limit(ip):
        return JSONResponse({"error": "Too many login attempts. Try again later."}, 429)

    user = await db.get_user_by_username(username)
    if not user:
        # Constant-time dummy check to prevent username enumeration via timing.
        # Must be a structurally valid bcrypt hash or checkpw() raises
        # "Invalid salt" and the endpoint 500s for every unknown username.
        check_password(password, _DUMMY_BCRYPT_HASH)
    if not user or not _safe_check_password(password, user["password_hash"]):
        if user:
            await db.record_login(user["id"], ip, ua, False, "bad_password")
            await log_action(user["id"], "login_failed", {"reason": "bad_password"}, ip=ip)
            fails = await db.get_recent_failures(user["id"])
            if fails >= db.BRUTEFORCE_THRESHOLD:
                if user.get("role") in ("admin", "owner"):
                    # Don't lock admin/owner accounts — notify instead
                    await db.create_admin_notification(
                        "security", f"Brute force against admin: {user['username']}",
                        f"{fails} failures from {ip} in last 5 minutes", "#/admin")
                else:
                    await db.update_user(user["id"], status="suspended")
                    await log_action(user["id"], "auto_suspended", {"reason": "bruteforce"}, ip=ip)
                    await db.create_admin_notification(
                        "security", f"User auto-suspended: {user['username']}",
                        f"Bruteforce detected from {ip}", "#/admin")
        return JSONResponse({"error": "Invalid credentials"}, 401)

    if user.get("role") not in ALL_ADMIN_ROLES:
        import time as _t
        from ..server_config import get as _sc_get
        if _sc_get("maintenance_mode"):
            _msg = _sc_get("maintenance_message") or "Server is under maintenance. Please try again later."
            await db.record_login(user["id"], ip, ua, False, "maintenance")
            return JSONResponse({"error": _msg, "code": "maintenance"}, 503)
        status = user.get("status", "active")
        if status == "disabled":
            await db.record_login(user["id"], ip, ua, False, "account_disabled")
            return JSONResponse({"error": "Account disabled"}, 403)
        if status == "suspended":
            await db.record_login(user["id"], ip, ua, False, "account_suspended")
            return JSONResponse({"error": "Account suspended"}, 403)
        exp = user.get("expires_at")
        if exp and exp < _t.time():
            await db.record_login(user["id"], ip, ua, False, "account_expired")
            return JSONResponse({"error": "Account expired"}, 403)

    import asyncio as _aio
    from ..geolookup import lookup as _geo_lookup

    async def _record_with_geo():
        geo = await _geo_lookup(ip)
        if geo:
            await db.record_login(user["id"], ip, ua, True,
                                  country=geo.get("country"), city=geo.get("city"),
                                  lat=geo.get("lat"), lng=geo.get("lng"))
        else:
            await db.record_login(user["id"], ip, ua, True)

    _aio.create_task(_record_with_geo())
    await log_action(user["id"], "login", {"username": user["username"]}, ip=ip)

    # ── Second factor ──────────────────────────────────────────────────────
    # Any account that requires 2FA by role (admin, owner, operator, support)
    # or by admin flag MUST enrol before it can obtain tokens. Users with 2FA
    # already enabled must present a code.
    totp_row = await db.get_totp_secret(user["id"])
    totp_enabled = bool(totp_row and totp_row.get("enabled"))

    if totp_enabled:
        if await db.get_totp_failures(user["id"]) >= TOTP_MAX_FAILURES:
            await db.record_login(user["id"], ip, ua, False, "totp_locked")
            return JSONResponse(
                {"error": "Too many incorrect codes. Wait a few minutes and try again.",
                 "code": "totp_locked"}, 429)
        return {
            "requires_totp": True,
            "totp_pending_token": create_totp_pending_token(user["id"]),
        }

    role_requires = user.get("role") in ALL_ADMIN_ROLES
    if role_requires or bool(user.get("require_totp")):
        return {
            "requires_totp_setup": True,
            "totp_pending_token": create_totp_pending_token(
                user["id"], purpose=TOTP_PURPOSE_ENROLL),
        }

    return await _issue_tokens(user, request, response)




@router.post("/refresh")
async def refresh(request: Request):
    body = await request_json(request)
    # The browser sends the refresh cookie; scripts may still POST it in the body.
    token = body.get("refresh_token") or session_cookie.read_refresh_cookie(request) or ""

    data = decode_refresh_token(token)
    if not data:
        return JSONResponse({"error": "Invalid or expired refresh token"}, 401)

    jti = data.get("jti")
    if not jti or not await db.is_refresh_token_valid(jti):
        return JSONResponse({"error": "Token revoked"}, 401)

    user = await db.get_user_by_id(data["sub"])
    if not user:
        return JSONResponse({"error": "User not found"}, 401)

    token_tv = data.get("tv", 1)
    user_tv = user.get("token_version", 1) or 1
    if token_tv < user_tv:
        return JSONResponse({"error": "Token revoked"}, 401)

    if user.get("role") not in ALL_ADMIN_ROLES:
        import time as _t
        status = user.get("status", "active")
        if status in ("disabled", "suspended"):
            return JSONResponse({"error": f"Account {status}"}, 403)
        exp = user.get("expires_at")
        if exp and exp < _t.time():
            return JSONResponse({"error": "Account expired"}, 403)

    from ..server_config import get_token_expiry as _gte
    _ae, _re = await _gte()
    access = create_access_token(user["id"], user["role"], token_version=user_tv, expire=_ae)
    resp = JSONResponse({"access_token": access})
    session_cookie.set_session_cookies(request, resp, access, None, _ae, _re)
    return resp


@router.get("/me")
async def me(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)

    license_active = await db.is_license_active(user["id"])
    lic = await db.get_license_for_user(user["id"])
    notif_configs = await db.get_notification_configs(user["id"])
    notif_map = {}
    for nc in notif_configs:
        try:
            conf = json.loads(nc["config_json"]) if isinstance(nc["config_json"], str) else nc["config_json"]
        except Exception:
            conf = {}
        notif_map[nc["type"]] = conf

    full_user = await db.get_user_by_id(user["id"])
    pw_flags = {}
    if full_user and full_user.get("force_password_change"):
        pw_flags["force_password_change"] = True
    elif full_user:
        from ..password_policy import get_policy as _gp2, is_password_expired as _ipe2
        _pol2 = await _gp2()
        if _ipe2(full_user, _pol2):
            pw_flags["password_expired"] = True

    from ..permissions import get_build_counts
    from ..state import shell_sessions, get_exfil_dir
    perms = await db.get_user_permissions(user["id"])
    total_builds, today_builds = await get_build_counts(user["id"])
    active_sessions = sum(1 for s in shell_sessions.values()
                          if getattr(s, "user_id", None) == user["id"])
    disk_mb = 0.0
    exfil_base = get_exfil_dir() / user["id"]
    if exfil_base.exists():
        disk_mb = round(sum(f.stat().st_size for f in exfil_base.rglob("*") if f.is_file()) / (1024 * 1024), 2)
    created_at = None
    onboarding_version = 0
    if full_user:
        created_at = full_user.get("created_at")
        onboarding_version = full_user.get("onboarding_version") or 0

    from ..state import ALL_ADMIN_ROLES as _ADMIN_ROLES
    is_admin_role = user.get("role") in _ADMIN_ROLES
    msf_enabled = True if is_admin_role else bool((perms or {}).get("msf_enabled", False))

    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "discord_id": user.get("discord_id"),
        "telegram_chat_id": user.get("telegram_chat_id"),
        "expires_at": user.get("expires_at"),
        "created_at": created_at,
        "license_active": license_active,
        "license": {
            "org": lic["org"],
            "tier": lic["tier"],
            "expires_at": lic["expires_at"],
            # Lets the UI say REVOKED instead of EXPIRED for a revoked key.
            "revoked": bool(lic.get("revoked")),
        } if lic else None,
        "notification_configs": notif_map,
        "msf_enabled": msf_enabled,
        "quota": {
            "builds_used": total_builds,
            "builds_today": today_builds,
            "max_builds": perms.get("max_builds", 0) if perms else 0,
            "sessions_active": active_sessions,
            "max_sessions": perms.get("max_sessions", 0) if perms else 0,
            "max_api_calls_per_day": perms.get("max_api_calls_per_day", 0) if perms else 0,
            "api_calls_today": await db.get_api_daily_count(user["id"]),
        },
        "onboarding_version": onboarding_version,
        "email": full_user.get("email") if full_user else None,
        "email_verified": bool(full_user.get("email_verified")) if full_user else False,
        **pw_flags,
    }


@router.post("/onboarding/complete")
async def onboarding_complete(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(401, "Not authenticated")
    CURRENT_TOUR_VERSION = 2
    await db.set_onboarding_version(user["id"], CURRENT_TOUR_VERSION)
    return {"ok": True}


@router.post("/logout")
async def logout(request: Request):
    user = getattr(request.state, "user", None)
    body = await request_json(request)
    token = body.get("refresh_token") or session_cookie.read_refresh_cookie(request) or ""
    if token:
        data = decode_refresh_token(token)
        if data and data.get("jti"):
            await db.revoke_refresh_token(data["jti"])
    if user:
        await log_action(user["id"], "logout")
    resp = JSONResponse({"ok": True})
    session_cookie.clear_session_cookies(request, resp)
    return resp


@router.post("/password")
async def change_password(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)

    body = await request_json(request)
    current = body.get("current_password", "")
    new_pw = body.get("new_password", "")

    if not new_pw or len(new_pw) < 6:
        return JSONResponse({"error": "New password must be at least 6 characters"}, 400)

    from ..password_policy import get_policy, validate_password, check_reuse, record_password
    policy = await get_policy()
    pw_errors = validate_password(new_pw, policy)
    if pw_errors:
        return JSONResponse({"error": "; ".join(pw_errors)}, 400)

    full_user = await db.get_user_by_id(user["id"])
    if not full_user or not check_password(current, full_user["password_hash"]):
        return JSONResponse({"error": "Current password is incorrect"}, 400)

    if not await check_reuse(user["id"], new_pw, policy):
        return JSONResponse({"error": f"Cannot reuse any of last {policy.get('reuse_prevention', 0)} passwords"}, 400)

    new_hash = hash_password(new_pw)
    await db.update_user(user["id"], password_hash=new_hash,
                         password_changed_at=int(__import__('time').time()),
                         force_password_change=0)
    await record_password(user["id"], new_hash)
    await db.revoke_all_refresh_tokens(user["id"])
    await log_action(user["id"], "password_change")
    return {"ok": True}


@router.get("/sessions")
async def list_my_sessions(request: Request):
    """Active refresh-token sessions for the calling user."""
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)
    rows = await db.list_active_refresh_tokens(user["id"])
    now = int(_time.time())
    return {
        "sessions": [
            {
                "id": r["jti"],
                "expires_at": r["expires_at"],
                "expires_in": max(0, r["expires_at"] - now),
            }
            for r in rows
        ]
    }


@router.delete("/sessions/{token_id}")
async def revoke_my_session(token_id: str, request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)
    if not await db.revoke_refresh_token_for_user(token_id, user["id"]):
        return JSONResponse({"error": "Session not found"}, 404)
    await log_action(user["id"], "session_revoke", {"jti": token_id[:8]})
    return {"ok": True}


@router.delete("/sessions")
async def revoke_all_my_sessions(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)
    n = await db.count_active_refresh_tokens(user["id"])
    await db.revoke_all_refresh_tokens(user["id"])
    await log_action(user["id"], "session_revoke_all", {"count": n})
    return {"ok": True, "revoked": n}


@settings_router.get("/relay-info")
async def get_relay_info(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)

    from ..relay import _discord_relay, _telegram_relay

    tg_username = None
    if _telegram_relay and _telegram_relay.ready and _telegram_relay.bot:
        try:
            me = await _telegram_relay.bot.get_me()
            tg_username = me.username
        except Exception:
            pass

    discord_invite = None
    if _discord_relay and _discord_relay.ready and _discord_relay.bot:
        try:
            app_id = _discord_relay.bot.application_id
            if app_id:
                perms = 268553232  # manage_channels + view + send + embed + attach + read_history + manage_roles
                discord_invite = (
                    f"https://discord.com/oauth2/authorize"
                    f"?client_id={app_id}&permissions={perms}&scope=bot+applications.commands"
                )
        except Exception:
            pass

    return {"telegram_username": tg_username, "discord_invite": discord_invite}


@settings_router.post("/notifications")
async def save_notification_config(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)

    body = await request_json(request)
    ntype = body.get("type", "")
    config = body.get("config", {})

    if ntype not in ("discord", "telegram"):
        return JSONResponse({"error": "Type must be 'discord' or 'telegram'"}, 400)

    await db.upsert_notification_config(user["id"], ntype, json.dumps(config))
    await log_action(user["id"], "settings_change", {"setting": "notification", "type": ntype})
    return {"ok": True}


@settings_router.delete("/notifications/{ntype}")
async def delete_notification_config(ntype: str, request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)

    await db.delete_notification_config(user["id"], ntype)
    await log_action(user["id"], "settings_change", {"setting": "notification_delete", "type": ntype})
    return {"ok": True}


@settings_router.post("/domain")
async def set_custom_domain(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)

    body = await request_json(request)
    domain = (body.get("domain") or "").strip().lower()

    if domain:
        domain = domain.replace("https://", "").replace("http://", "").rstrip("/")
        if not all(c.isalnum() or c in ".-" for c in domain) or "." not in domain:
            return JSONResponse({"error": "Invalid domain format"}, 400)

    await db.update_user(user["id"], custom_domain=domain or None)
    await log_action(user["id"], "settings_change", {"setting": "custom_domain", "domain": domain or None})
    return {"ok": True, "domain": domain or None}


@settings_router.get("/domain")
async def get_custom_domain(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)

    full_user = await db.get_user_by_id(user["id"])
    return {"domain": full_user.get("custom_domain") if full_user else None}


@settings_router.get("/password-policy")
async def get_password_policy_public(request: Request):
    from ..password_policy import get_policy
    policy = await get_policy()
    return {
        "min_length": policy.get("min_length", 8),
        "require_uppercase": policy.get("require_uppercase", False),
        "require_lowercase": policy.get("require_lowercase", False),
        "require_digit": policy.get("require_digit", False),
        "require_special": policy.get("require_special", False),
    }


# ── API Keys ──

@settings_router.get("/api-keys")
async def list_api_keys(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)
    keys = await db.get_api_keys(user["id"])
    return [_sanitize_key(k) for k in keys]


@settings_router.post("/api-keys")
async def create_api_key(request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)

    body = await request_json(request)
    name = (body.get("name") or "").strip()
    if not name or len(name) > 64:
        return JSONResponse({"error": "Name required (max 64 chars)"}, 400)

    scopes = body.get("scopes", [])
    from ..app import API_KEY_SCOPES
    valid_scopes = set(API_KEY_SCOPES.keys())
    if scopes and not all(s in valid_scopes for s in scopes):
        return JSONResponse({"error": f"Invalid scopes. Valid: {sorted(valid_scopes)}"}, 400)

    expires_days = body.get("expires_days")
    expires_at = None
    if expires_days and isinstance(expires_days, int) and expires_days > 0:
        import time as _t
        expires_at = int(_t.time()) + expires_days * 86400

    existing = await db.get_api_keys(user["id"])
    active = [k for k in existing if not k.get("revoked")]
    if len(active) >= 10:
        return JSONResponse({"error": "Maximum 10 active API keys"}, 400)

    import secrets
    raw_key = f"gvk_{secrets.token_hex(32)}"
    from ..app import _hash_api_key
    key_hash = _hash_api_key(raw_key)
    key_prefix = raw_key[:8]

    key_id = await db.create_api_key(
        user["id"], key_hash, key_prefix, name, scopes,
        expires_at=expires_at)

    await log_action(user["id"], "api_key_create", {"key_id": key_id, "name": name})

    return {"ok": True, "key_id": key_id, "api_key": raw_key, "prefix": key_prefix}


@settings_router.delete("/api-keys/{key_id}/permanent")
async def delete_api_key_permanent(key_id: str, request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)
    key = await db.get_api_key_by_id(key_id)
    if not key or key["user_id"] != user["id"]:
        return JSONResponse({"error": "Key not found"}, 404)
    await db.delete_api_key(key_id)
    await log_action(user["id"], "api_key_delete", {"key_id": key_id})
    return {"ok": True}


@settings_router.delete("/api-keys/{key_id}")
async def revoke_api_key_route(key_id: str, request: Request):
    user = getattr(request.state, "user", None)
    if not user:
        return JSONResponse({"error": "Not authenticated"}, 401)

    key = await db.get_api_key_by_id(key_id)
    if not key or key["user_id"] != user["id"]:
        return JSONResponse({"error": "Key not found"}, 404)

    await db.revoke_api_key(key_id)
    await log_action(user["id"], "api_key_revoke", {"key_id": key_id})
    return {"ok": True}


def _sanitize_key(k: dict) -> dict:
    import json as _json
    scopes = k.get("scopes_json", "[]")
    if isinstance(scopes, str):
        try:
            scopes = _json.loads(scopes)
        except Exception:
            scopes = []
    return {
        "id": k["id"],
        "name": k["name"],
        "prefix": k.get("key_prefix", ""),
        "scopes": scopes,
        "last_used_at": k.get("last_used_at"),
        "use_count": k.get("use_count", 0) or 0,
        "expires_at": k.get("expires_at"),
        "created_at": k["created_at"],
        "revoked": bool(k.get("revoked")),
    }


@router.get("/users/search")
async def search_users(request: Request, q: str = ""):
    from ..state import get_request_user_id, is_admin
    user_id = get_request_user_id(request)
    if not user_id:
        return JSONResponse({"error": "Not authenticated"}, 401)
    q = q.strip()
    if len(q) < 1:
        return []
    all_users = await db.list_users()
    matched = [
        {"id": u["id"], "username": u["username"]}
        for u in all_users
        if q.lower() in (u.get("username") or "").lower()
           and u.get("status") != "suspended"
    ]
    if not is_admin(request):
        campaign_members = set()
        user_camps = await db.list_campaigns_for_user(user_id)
        for c in user_camps:
            members = await db.get_campaign_members(c["id"])
            for m in members:
                campaign_members.add(m["user_id"])
        campaign_members.add(user_id)
        matched = [u for u in matched if u["id"] in campaign_members]
    return matched[:20]


# ── User Notifications ──

@router.get("/notifications")
async def get_user_notifications(request: Request, limit: int = 50):
    from ..state import get_request_user_id
    user_id = get_request_user_id(request)
    if not user_id:
        return JSONResponse({"error": "Not authenticated"}, 401)
    rows = await db.get_user_notifications(user_id, limit=min(limit, 200))
    return rows


@router.get("/notifications/count")
async def get_user_notification_count(request: Request):
    from ..state import get_request_user_id
    user_id = get_request_user_id(request)
    if not user_id:
        return JSONResponse({"error": "Not authenticated"}, 401)
    count = await db.get_user_notification_count(user_id)
    return {"unread": count}


@router.post("/notifications/{notif_id}/read")
async def mark_user_notification_read(request: Request, notif_id: str):
    from ..state import get_request_user_id
    user_id = get_request_user_id(request)
    if not user_id:
        return JSONResponse({"error": "Not authenticated"}, 401)
    await db.mark_user_notification_read(user_id, notif_id)
    return {"ok": True}


@router.post("/notifications/read-all")
async def mark_all_user_notifications_read(request: Request):
    from ..state import get_request_user_id
    user_id = get_request_user_id(request)
    if not user_id:
        return JSONResponse({"error": "Not authenticated"}, 401)
    await db.mark_all_user_notifications_read(user_id)
    return {"ok": True}


# ── TOTP endpoints ──
#
# Flow summary
#   POST /api/auth/login          → {requires_totp, totp_pending_token}          (2FA already on)
#                                 → {requires_totp_setup, totp_pending_token}    (2FA mandatory, not yet on)
#   POST /api/auth/totp/verify    ← login challenge + 6-digit code or backup code
#   POST /api/auth/totp/setup     ← Bearer access token OR enrolment pending token; returns secret + QR
#   POST /api/auth/totp/enable    ← same credential as setup + code; enables 2FA, returns backup codes
#   POST /api/auth/totp/recover   ← password + backup code; resets a lost authenticator so the
#                                   operator can re-enrol (works when 2FA is mandatory)
#   POST /api/auth/totp/disable   ← logged in + TOTP code + password (non-mandatory roles only)
#   POST /api/auth/totp/backup-codes/regenerate ← logged in + TOTP code
#
# The pending token proves that the password was already correct; it is short
# lived (5 minutes) and never grants API access on its own.


def _get_auth_user_id(request: Request) -> str | None:
    from ..state import get_request_user_id
    return get_request_user_id(request)


async def _resolve_scope(body: dict, request: Request) -> tuple[str | None, dict, JSONResponse | None]:
    """Work out which account a TOTP request is about.

    Returns ``(user_id, context, error_response)``. Two credential kinds:
      * ``totp_pending_token`` — issued by /login after a password check.
        Only accepted for the challenge-based actions (verify, setup, enable,
        recover) and only when the account actually exists.
      * Bearer access token — a logged-in session (settings page).
    """
    pending_token = (body.get("totp_pending_token") or "").strip()
    if pending_token:
        data = decode_totp_pending_token(pending_token)
        if not data:
            return None, {}, JSONResponse(
                {"error": "Your login session expired. Please sign in again.",
                 "code": "totp_session_expired"}, 401)
        user = await db.get_user_by_id(data["sub"])
        if not user:
            return None, {}, JSONResponse({"error": "User not found"}, 404)
        return user["id"], {"pending": data, "user": user}, None

    user_id = _get_auth_user_id(request)
    if not user_id:
        return None, {}, JSONResponse({"error": "Not authenticated"}, 401)
    user = await db.get_user_by_id(user_id)
    if not user:
        return None, {}, JSONResponse({"error": "User not found"}, 404)
    return user_id, {"pending": None, "user": user}, None


def _start_new_enrolment(user_id: str, row: dict | None, ctx: dict) -> bool:
    """Whether /totp/setup may hand out a brand new secret.

    Re-enrolment is only allowed when the caller proved the password in this
    browser (pending token). Without that, anyone holding a stolen access token
    could silently replace the second factor.
    """
    return ctx.get("pending") is not None


@router.get("/totp/status")
async def totp_status(request: Request):
    user_id = _get_auth_user_id(request)
    if not user_id:
        return JSONResponse({"error": "Not authenticated"}, 401)
    row = await db.get_totp_secret(user_id)
    enabled = bool(row and row.get("enabled"))
    remaining = await db.count_totp_backup_codes_remaining(user_id) if enabled else 0
    user = await db.get_user_by_id(user_id)
    role = user.get("role") if user else None
    return {
        "enabled": enabled,
        "required": (role in ALL_ADMIN_ROLES) or bool(user and user.get("require_totp")),
        "pending": bool(row and not enabled),
        "backup_codes_remaining": remaining,
        "issuer": "Grevikt",
    }


@router.post("/totp/setup")
async def totp_setup(request: Request):
    """Return a fresh secret + QR for an account.

    If an enrolment is already pending (the operator opened the QR and lost it,
    or restarted), setup must stay idempotent: the same secret is returned.
    Otherwise the scan the operator just did would silently stop matching.
    """
    try:
        body = await request_json(request)
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}

    user_id, ctx, err = await _resolve_scope(body, request)
    if err:
        return err
    user = ctx["user"]

    row = await db.get_totp_secret(user_id)
    if row and row.get("enabled"):
        return JSONResponse(
            {"error": "2FA is already enabled. Disable it first, or use the recovery page.", "code": "totp_already_enabled"}, 409)

    secret = row["secret"] if (row and row.get("pending") and row.get("secret")) else None
    if not secret:
        secret = generate_totp_secret()
        await db.upsert_totp_secret(user_id, secret, enabled=False, pending=True)

    return {
        "secret": secret,
        "uri": get_totp_uri(secret, user["username"]),
        "qr_png": get_totp_qr_png_b64(secret, user["username"]),
        "issuer": "Grevikt",
        "account": user["username"],
    }


@router.delete("/totp/pending")
async def totp_discard_pending(request: Request):
    """Throw away an unconfirmed enrolment so a fresh secret can be issued.

    Only touches rows with enabled=0 — an active second factor can never be
    removed here (that needs a code + password via /totp/disable or /totp/recover).
    """
    user_id = _get_auth_user_id(request)
    if not user_id:
        return JSONResponse({"error": "Not authenticated"}, 401)
    row = await db.get_totp_secret(user_id)
    if not row:
        return {"ok": True}
    if row.get("enabled"):
        return JSONResponse({"error": "2FA is enabled — use disable or recovery instead",
                             "code": "totp_already_enabled"}, 409)
    db_conn = await db.get_db()
    await db_conn.execute("DELETE FROM totp_secrets WHERE user_id = ? AND enabled = 0", (user_id,))
    await db_conn.commit()
    await log_action(user_id, "totp_pending_discarded", {})
    return {"ok": True}


@router.post("/totp/enable")
async def totp_enable(request: Request, response: Response):
    """Confirm a code for the pending secret and switch 2FA on."""
    try:
        body = await request_json(request)
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    code = (body.get("code") or "").strip()

    user_id, ctx, err = await _resolve_scope(body, request)
    if err:
        return err
    pending = ctx.get("pending")

    # A purpose-bound enrolment token may be redeemed exactly once.
    if pending and pending.get("purpose") == TOTP_PURPOSE_ENROLL and totp_pending_burned(pending):
        return JSONResponse({"error": "Setup session already used. Sign in again.", "code": "totp_session_expired"}, 401)

    ip = request.client.host if request.client else ""
    if not _check_totp_rate_limit(ip):
        return JSONResponse({"error": "Too many attempts. Slow down.", "code": "totp_rate_limited"}, 429)

    row = await db.get_totp_secret(user_id)
    if not row or not row.get("secret"):
        return JSONResponse({"error": "No pending 2FA setup. Start the QR step first.", "code": "totp_no_pending"}, 409)
    if row.get("enabled"):
        return JSONResponse({"error": "2FA is already enabled", "code": "totp_already_enabled"}, 409)

    if await db.get_totp_failures(user_id) >= TOTP_MAX_FAILURES:
        return JSONResponse({"error": "Too many incorrect codes. Wait a few minutes and try again.", "code": "totp_locked"}, 429)

    if not verify_totp(row["secret"], code):
        fails = await db.record_totp_failure(user_id)
        await log_action(user_id, "totp_enable_failed", {"failures": fails}, ip=ip)
        return JSONResponse({"error": "That code is not valid. Make sure your phone's clock is set to automatic and enter the newest code.",
                             "code": "totp_invalid"}, 400)

    # NOTE: do NOT record this code as "used". It proves possession of the device
    # during setup; the operator's very next action is signing in with the same
    # 30-second code, which must not be rejected as a replay.
    await db.upsert_totp_secret(user_id, row["secret"], enabled=True, pending=False)
    await db.reset_totp_failures(user_id)

    plain_codes = generate_backup_codes()
    await db.store_totp_backup_codes(user_id, [hash_backup_code(c) for c in plain_codes])
    await log_action(user_id, "totp_enabled", {}, ip=ip)

    # Burn the purpose-bound token so the same challenge cannot be re-used.
    if pending and pending.get("purpose") == TOTP_PURPOSE_ENROLL:
        consume_totp_pending_token(pending)

    result: dict = {"ok": True, "backup_codes": plain_codes}

    # Login-time enrolment: the password was already proven, so complete the login.
    if pending is not None:
        user = await db.get_user_by_id(user_id)
        if user:
            result.update(await _issue_tokens(user, request, response))
    return result


@router.post("/totp/verify")
async def totp_verify(request: Request, response: Response):
    """Complete a login by verifying a TOTP code or a backup code."""
    try:
        body = await request_json(request)
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    pending_token = (body.get("totp_pending_token") or "").strip()
    code = (body.get("code") or "").strip().replace(" ", "")
    ip = request.client.host if request.client else ""

    if not _check_totp_rate_limit(ip):
        return JSONResponse({"error": "Too many attempts. Slow down.", "code": "totp_rate_limited"}, 429)

    data = decode_totp_pending_token(pending_token)
    if not data:
        return JSONResponse({"error": "Your login session expired. Please sign in again.",
                             "code": "totp_session_expired"}, 401)

    user_id = data["sub"]
    row = await db.get_totp_secret(user_id)
    if not row or not row.get("enabled"):
        return JSONResponse({"error": "2FA is not enabled for this account. Sign in again.", "code": "totp_not_enabled"}, 409)

    if await db.get_totp_failures(user_id) >= TOTP_MAX_FAILURES:
        return JSONResponse({"error": "Too many incorrect codes. Wait a few minutes and try again.",
                             "code": "totp_locked"}, 429)

    # 1) TOTP code — verified against the current step ±1, single use per step
    if len(code) == 6 and code.isdigit():
        if verify_totp(row["secret"], code):
            step = totp_step(row["secret"], code)
            if step is None:
                step = int(_time.time()) // PERIOD
            if await db.is_totp_replay(user_id, step):
                return JSONResponse({"error": "That code was already used. Wait for the next one.",
                                     "code": "totp_replay"}, 400)
            await db.record_totp_use(user_id, step)
            await db.reset_totp_failures(user_id)
            user = await db.get_user_by_id(user_id)
            if not user:
                return JSONResponse({"error": "User not found"}, 404)
            await log_action(user_id, "login_totp", {}, ip=ip)
            return await _issue_tokens(user, request, response)
        await db.record_totp_failure(user_id)
        return JSONResponse({"error": "Invalid code", "code": "totp_invalid"}, 400)

    # 2) Backup code (XXXXXXXX-XXXXXXXX-XXXXXXXX-XXXXXXXX)
    norm = code.upper().replace("-", "")
    valid_shape = len(norm) >= 32 and norm.replace("-", "").isalnum()
    if not valid_shape:
        await db.record_totp_failure(user_id)
        return JSONResponse({"error": "Enter a 6-digit code or one of your backup codes.",
                             "code": "totp_invalid"}, 400)

    backup_codes = await db.get_totp_backup_codes(user_id)
    for bc in backup_codes:
        if bc["used"]:
            continue
        if verify_backup_code(code, bc["code_hash"]):
            await db.use_totp_backup_code(bc["id"])
            await db.reset_totp_failures(user_id)
            user = await db.get_user_by_id(user_id)
            if not user:
                return JSONResponse({"error": "User not found"}, 404)
            remaining = await db.count_totp_backup_codes_remaining(user_id)
            await log_action(user_id, "login_backup_code", {"code_id": bc["id"], "remaining": remaining}, ip=ip)
            if remaining <= 2:
                await db.create_user_notification(
                    user_id, "security", "Backup codes running low",
                    f"{remaining} backup code(s) left. Generate new ones in Settings → Security.")
            out = await _issue_tokens(user, request, response)
            out["backup_codes_remaining"] = remaining
            return out

    await db.record_totp_failure(user_id)
    return JSONResponse({"error": "Invalid code", "code": "totp_invalid"}, 400)


@router.post("/totp/recover")
async def totp_recover(request: Request):
    """Password + unused backup code → clear 2FA so the operator can re-enrol.

    Needed because 2FA is mandatory for admin/owner: without this, a lost or
    replaced phone locks the owner out of the panel permanently.
    """
    try:
        body = await request_json(request)
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    username = (body.get("username") or "").strip()
    password = body.get("password") or ""
    code = (body.get("code") or "").strip()
    ip = request.client.host if request.client else ""

    if not _check_login_rate_limit(ip):
        return JSONResponse({"error": "Too many attempts. Try again later."}, 429)

    if not username or not password or not code:
        return JSONResponse({"error": "Username, password and backup code are required"}, 400)

    user = await db.get_user_by_username(username)
    if not user:
        check_password(password, _DUMMY_BCRYPT_HASH)
        return JSONResponse({"error": "Invalid username, password or backup code"}, 401)
    if not _safe_check_password(password, user["password_hash"]):
        return JSONResponse({"error": "Invalid username, password or backup code"}, 401)

    row = await db.get_totp_secret(user["id"])
    if not row or not row.get("enabled"):
        return JSONResponse({"error": "2FA is not enabled on this account"}, 409)

    matched_id = None
    for bc in await db.get_totp_backup_codes(user["id"]):
        if not bc["used"] and verify_backup_code(code, bc["code_hash"]):
            matched_id = bc["id"]
            break
    if not matched_id:
        await log_action(user["id"], "totp_recover_failed", {}, ip=ip)
        return JSONResponse({"error": "Invalid username, password or backup code"}, 401)

    await db.use_totp_backup_code(matched_id)
    await db.delete_totp_secret(user["id"])
    await db.increment_token_version(user["id"])
    await log_action(user["id"], "totp_recovered", {"backup_code_id": matched_id}, ip=ip)
    await db.create_admin_notification(
        "security", f"2FA reset via recovery: {user['username']}",
        f"Backup code used from {ip}. The account must re-enrol its authenticator.", "#/admin")
    return {"ok": True, "message": "2FA cleared. Sign in to set up your authenticator again."}


@router.post("/totp/disable")
async def totp_disable(request: Request):
    """Disable TOTP (requires current TOTP code + password). Non-mandatory roles only."""
    try:
        body = await request_json(request)
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    code = (body.get("code") or "").strip()
    password = body.get("password") or ""

    user_id = _get_auth_user_id(request)
    if not user_id:
        return JSONResponse({"error": "Not authenticated"}, 401)

    user = await db.get_user_by_id(user_id)
    if not user:
        return JSONResponse({"error": "User not found"}, 404)

    if user.get("role") in ALL_ADMIN_ROLES or user.get("require_totp"):
        return JSONResponse({"error": "2FA is mandatory for this account and cannot be disabled"}, 403)

    ip = request.client.host if request.client else ""
    if not _check_totp_rate_limit(ip):
        return JSONResponse({"error": "Too many attempts. Slow down."}, 429)

    if not _safe_check_password(password, user["password_hash"]):
        return JSONResponse({"error": "Invalid password"}, 403)

    row = await db.get_totp_secret(user_id)
    if not row or not row.get("enabled"):
        return JSONResponse({"error": "TOTP is not enabled"}, 400)

    if not verify_totp(row["secret"], code):
        used_backup = False
        for bc in await db.get_totp_backup_codes(user_id):
            if not bc["used"] and verify_backup_code(code, bc["code_hash"]):
                await db.use_totp_backup_code(bc["id"])
                used_backup = True
                break
        if not used_backup:
            await db.record_totp_failure(user_id)
            return JSONResponse({"error": "Invalid TOTP code"}, 400)

    await db.delete_totp_secret(user_id)
    await log_action(user_id, "totp_disabled", {}, ip=ip)
    return {"ok": True}


@router.post("/totp/backup-codes/regenerate")
async def totp_regenerate_backup_codes(request: Request):
    """Regenerate backup codes (requires a current TOTP code)."""
    try:
        body = await request_json(request)
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    code = (body.get("code") or "").strip()

    user_id = _get_auth_user_id(request)
    if not user_id:
        return JSONResponse({"error": "Not authenticated"}, 401)

    ip = request.client.host if request.client else ""
    if not _check_totp_rate_limit(ip):
        return JSONResponse({"error": "Too many attempts. Slow down."}, 429)

    row = await db.get_totp_secret(user_id)
    if not row or not row.get("enabled"):
        return JSONResponse({"error": "TOTP is not enabled"}, 400)

    if not verify_totp(row["secret"], code):
        return JSONResponse({"error": "Invalid TOTP code"}, 400)

    plain_codes = generate_backup_codes()
    await db.store_totp_backup_codes(user_id, [hash_backup_code(c) for c in plain_codes])
    await log_action(user_id, "totp_backup_regenerated", {}, ip=ip)
    return {"ok": True, "backup_codes": plain_codes}
