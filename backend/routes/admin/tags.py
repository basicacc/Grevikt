"""Admin API — user tags."""

import time
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from ... import database as db
from ...audit import log_action
from ...auth import hash_password
from ...state import (
    get_request_user_id,
)
from ...http_utils import request_json
from ._common import _require_role, router


@router.get("/users/{user_id}/tags")
async def get_user_tags(user_id: str, request: Request):
    await _require_role(request, "support")
    user = await db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    tags = await db.get_user_tags(user_id)
    return {"tags": tags}




@router.post("/users/{user_id}/tags")
async def add_user_tag(user_id: str, request: Request):
    await _require_role(request, "support")
    user = await db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    body = await request_json(request)
    tag = (body.get("tag") or "").strip()[:64]
    if not tag:
        raise HTTPException(400, "tag required")
    await db.add_user_tag(user_id, tag)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_add_user_tag", {"target_user": user_id, "tag": tag})
    tags = await db.get_user_tags(user_id)
    return {"tags": tags}




@router.delete("/users/{user_id}/tags/{tag}")
async def remove_user_tag(user_id: str, tag: str, request: Request):
    await _require_role(request, "support")
    user = await db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    await db.remove_user_tag(user_id, tag)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_remove_user_tag", {"target_user": user_id, "tag": tag})
    tags = await db.get_user_tags(user_id)
    return {"tags": tags}




@router.post("/users/{user_id}/set_password")
async def admin_set_password(user_id: str, request: Request):
    await _require_role(request, "admin")
    body = await request_json(request)
    new_password = body.get("password", "")

    user = await db.get_user_by_id(user_id)
    if not user:
        return JSONResponse({"error": "User not found"}, 404)

    from ...password_policy import get_policy, validate_password
    policy = await get_policy()
    errs = validate_password(new_password, policy)
    if errs:
        return JSONResponse({"error": "; ".join(errs)}, 400)

    from ...auth import hash_password
    import time
    new_hash = hash_password(new_password)

    dbc = await db.get_db()
    await dbc.execute(
        "INSERT INTO password_history (id, user_id, password_hash, created_at) VALUES (?, ?, ?, ?)",
        (db.new_id(), user_id, new_hash, int(time.time()))
    )
    await dbc.commit()

    await db.update_user(user_id, password_hash=new_hash,
                         force_password_change=1,
                         password_changed_at=int(time.time()))
    await db.revoke_all_refresh_tokens(user_id)

    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_set_password", {"target_user": user_id})
    return {"ok": True}


# ── Database Backup & Restore ──
