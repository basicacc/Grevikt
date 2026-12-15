"""Admin API — licensing."""

import asyncio, json, time
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from ... import database as db
from ...audit import log_action
from ...license import generate_license, license_key_hash, verify_license
from ...state import (
    build_token_to_user, get_request_user_id, revoke_http_auth_token,
)
_license_create_window = 60
_license_create_max = 20
_license_create_attempts: dict[str, list[float]] = {}


def _check_license_create_rate(actor_id: str) -> bool:
    now = time.time()
    recent = [t for t in _license_create_attempts.get(actor_id, [])
              if now - t < _license_create_window]
    _license_create_attempts[actor_id] = recent
    if len(recent) >= _license_create_max:
        return False
    recent.append(now)
    return True


from ...http_utils import request_json
from ._common import _require_role, router



@router.post("/users/{user_id}/extend")
async def extend_license(user_id: str, request: Request):
    await _require_role(request, "support")
    body = await request_json(request)
    days = int(body.get("days", 30))

    lic = await db.get_license_for_user(user_id)
    if not lic:
        raise HTTPException(404, "User has no license")

    current_exp = lic["expires_at"] or 0
    base = max(current_exp, int(time.time()))
    new_exp = base + days * 86400

    dbc = await db.get_db()
    await dbc.execute("UPDATE licenses SET expires_at = ?, revoked = 0 WHERE id = ?",
                      (new_exp, lic["id"]))
    await dbc.commit()

    # Auto-activate if the user was suspended (likely due to expiry)
    user_rec = await db.get_user_by_id(user_id)
    activated = False
    if user_rec and user_rec.get("status") == "suspended":
        await db.update_user(user_id, status="active")
        activated = True

    await log_action(get_request_user_id(request), "admin_extend_license",
                     {"target_user": user_id, "days": days, "activated": activated})
    return {"ok": True, "expires_at": new_exp, "activated": activated}




@router.post("/users/{user_id}/revoke")
async def revoke_user_license(user_id: str, request: Request):
    await _require_role(request, "support")
    lic = await db.get_license_for_user(user_id)
    if not lic:
        raise HTTPException(404, "User has no license")

    await db.revoke_license(lic["id"])
    await db.revoke_all_refresh_tokens(user_id)
    await db.revoke_user_api_keys(user_id)
    await db.update_user(user_id, status="suspended")

    builds = await db.get_builds_for_user(user_id)
    for b in builds:
        token = b.get("build_token")
        if token:
            revoke_http_auth_token(token)
            build_token_to_user.pop(token, None)


    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_revoke_license",
                     {"target_user": user_id, "builds_revoked": len(builds)})
    target_user = await db.get_user_by_id(user_id)
    from ...webhooks import notify_license_revoked
    asyncio.ensure_future(notify_license_revoked(
        username=target_user["username"] if target_user else user_id,
        by=admin_id,
    ))
    return {"ok": True, "revoked_builds": len(builds)}




@router.get("/licenses")
async def list_licenses(request: Request):
    """List issued licences. Only hashes are stored, so no key material is returned."""
    await _require_role(request, "support")
    _db = await db.get_db()
    rows = await _db.execute_fetchall(
        "SELECT id, org, tier, template, seats, expires_at, revoked, user_id"
        " FROM licenses ORDER BY expires_at DESC")
    now = int(time.time())
    out = []
    for r in rows:
        d = dict(r)
        exp = d.get("expires_at") or 0
        d["expired"] = bool(exp and exp < now)
        d["active"] = bool(not d.get("revoked") and not d["expired"])
        d["days_left"] = max(0, (exp - now) // 86400) if exp else None
        out.append(d)
    return {"licenses": out, "count": len(out)}


@router.post("/license/create")
async def create_license_manual(request: Request):
    await _require_role(request, "support")
    admin_id = get_request_user_id(request) or "unknown"
    if not _check_license_create_rate(admin_id):
        return JSONResponse({"error": "License creation rate limit exceeded"}, 429)
    body = await request_json(request)
    from ...license import canonical_tier
    raw_tier = (body.get("tier") or "").strip()
    if not raw_tier:
        return JSONResponse({"error": "tier is required"}, 400)
    try:
        tier = canonical_tier(raw_tier)
    except ValueError:
        return JSONResponse({"error": f"Unknown tier '{body.get('tier')}'"}, 400)
    template = (body.get("template") or "").strip()
    if template and template not in db.PERM_TEMPLATES:
        return JSONResponse({"error": f"Unknown template '{template}'"}, 400)
    days = int(body.get("days", 30))
    seats = int(body.get("seats", 1))
    username = body.get("username")
    discord_id = (body.get("discord_id") or "").strip() or None
    discord_username = (body.get("discord_username") or "").strip() or None
    org = discord_username or discord_id or body.get("org") or "license"

    user_id = body.get("user_id")
    if username and not user_id:
        user = await db.get_user_by_username(username)
        if user:
            user_id = user["id"]
    if discord_id and not user_id:
        user = await db.get_user_by_discord_id(discord_id)
        if user:
            user_id = user["id"]

    license_key = generate_license(
        org=org, tier=tier, days=days, seats=seats,
        discord_id=discord_id, discord_username=discord_username,
    )
    if not license_key:
        return JSONResponse({"error": "License signing key not found (keys/ed25519_private.pem)"}, 500)

    now = int(time.time())
    lic_id = db.new_id()
    key_hash = license_key_hash(license_key)

    payload = verify_license(license_key)

    await db.create_license(
        license_id=lic_id,
        key_hash=key_hash,
        org=org,
        tier=tier,
        template=template,
        seats=seats,
        expires_at=now + days * 86400,
        raw_payload=json.dumps(payload),
        user_id=user_id,
    )

    if user_id:
        await db.update_user(user_id, license_id=lic_id)
        user_rec = await db.get_user_by_id(user_id)
        if user_rec and user_rec.get("status") != "disabled":
            await db.update_user(user_id, status="active")

    admin_id = get_request_user_id(request)
    # Audit what was issued, never the key itself.
    await log_action(admin_id, "admin_create_license",
                     {"license_id": lic_id, "org": org, "tier": tier,
                      "days": days, "user_id": user_id})
    from ...webhooks import notify_license_created
    asyncio.ensure_future(notify_license_created(
        org=org, tier=tier, days=days,
        username=username or "",
        by=admin_id,
    ))

    return {
        "ok": True,
        "license_id": lic_id,
        "license_key": license_key,
        "expires_at": now + days * 86400,
        "payload": payload,
    }
