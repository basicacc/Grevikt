"""Admin API — 2FA / TOTP admin endpoints."""

from fastapi import HTTPException, Request

from ... import database as db
from ...audit import log_action
from ...state import (
    get_request_user_id,
)
from ...http_utils import request_json
from ._common import _require_role, router


@router.get("/users/{user_id}/2fa")
async def get_user_2fa(user_id: str, request: Request):
    await _require_role(request, "support")
    user = await db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    row = await db.get_totp_secret(user_id)
    enabled = bool(row and row.get("enabled"))
    pending = bool(row and row.get("pending") and not row.get("enabled"))
    backup_remaining = await db.count_totp_backup_codes_remaining(user_id) if enabled else 0
    return {
        "totp_enabled": enabled,
        "totp_pending": pending,
        "backup_codes_remaining": backup_remaining,
        "require_totp": bool(user.get("require_totp")),
    }




@router.delete("/users/{user_id}/2fa")
async def disable_user_2fa(user_id: str, request: Request):
    await _require_role(request, "admin")
    user = await db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    await db.delete_totp_secret(user_id)
    await db.revoke_all_refresh_tokens(user_id)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_disable_totp", {"target_user": user_id})
    return {"ok": True}




@router.post("/users/{user_id}/2fa/force")
async def force_user_2fa(user_id: str, request: Request):
    await _require_role(request, "admin")
    body = await request_json(request)
    require = body.get("require", True)
    user = await db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    await db.update_user(user_id, require_totp=1 if require else 0)
    if require:
        await db.revoke_all_refresh_tokens(user_id)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_force_totp", {"target_user": user_id, "require": require})
    return {"ok": True, "require_totp": require}


# ── User Tags ──
