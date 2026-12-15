"""Admin API — password policy."""

import json
from fastapi import Request
from fastapi.responses import JSONResponse

from ... import database as db
from ...audit import log_action
from ...state import (
    get_request_user_id,
)
from ...http_utils import request_json
from ._common import _require_role, router


@router.get("/password-policy")
async def get_password_policy(request: Request):
    await _require_role(request, "admin")
    from ...password_policy import get_policy
    return await get_policy()




@router.put("/password-policy")
async def set_password_policy(request: Request):
    await _require_role(request, "admin")
    body = await request_json(request)
    from ...password_policy import DEFAULT_POLICY, invalidate_cache

    valid_keys = set(DEFAULT_POLICY.keys())
    policy = {}
    for k in valid_keys:
        if k in body:
            policy[k] = body[k]

    config_str = json.dumps(policy)

    alerts = await db.get_admin_alerts()
    existing = None
    for a in alerts:
        if a["alert_type"] == "password_policy":
            existing = a
            break

    admin_id = get_request_user_id(request)
    if existing:
        await db.update_admin_alert(existing["id"], enabled=True, config_json=config_str)
    else:
        await db.create_admin_alert("password_policy", config_str, created_by=admin_id)

    invalidate_cache()
    await log_action(admin_id, "password_policy_update", policy)
    return {"ok": True, "policy": {**DEFAULT_POLICY, **policy}}




@router.post("/users/{user_id}/force_password_change")
async def force_password_change(user_id: str, request: Request):
    await _require_role(request, "admin")
    user = await db.get_user_by_id(user_id)
    if not user:
        return JSONResponse({"error": "User not found"}, 404)
    await db.update_user(user_id, force_password_change=1)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "force_password_change", {"target_user": user_id})
    return {"ok": True}


# ── 2FA / TOTP admin endpoints ──
