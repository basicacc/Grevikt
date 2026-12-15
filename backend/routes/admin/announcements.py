"""Admin API — announcements."""

import asyncio
from fastapi import HTTPException, Request

from ... import database as db
from ...audit import log_action
from ...state import (
    get_request_user_id,
)
from ...http_utils import request_json
from ._common import _require_role, router


@router.get("/announcements")
async def admin_list_announcements(request: Request):
    await _require_role(request, "support")
    rows = await db.get_announcements(active_only=False)
    return rows




@router.post("/announcements")
async def admin_create_announcement(request: Request):
    await _require_role(request, "admin")
    body = await request_json(request)
    message = (body.get("message") or "").strip()
    if not message:
        raise HTTPException(400, "Message required")
    ann_type = body.get("type", "info")
    if ann_type not in ("info", "warning", "critical"):
        raise HTTPException(400, "Type must be info, warning, or critical")
    target_user_ids = body.get("target_user_ids")
    if target_user_ids and isinstance(target_user_ids, list) and target_user_ids:
        target = "users:" + ",".join(str(u) for u in target_user_ids)
    else:
        target = body.get("target", "all")

    admin_id = get_request_user_id(request)
    ann = await db.create_announcement(message, ann_type, target, admin_id)

    from ...state import broadcast_live
    await broadcast_live({
        "type": "announcement",
        "id": ann["id"],
        "message": ann["message"],
        "ann_type": ann["ann_type"],
        "created_at": ann["created_at"],
    })

    await log_action(admin_id, "admin_create_announcement",
                     {"id": ann["id"], "ann_type": ann_type, "message": message[:80]})
    from ...webhooks import notify_announcement_created
    asyncio.ensure_future(notify_announcement_created(
        message=message, ann_type=ann_type, by=admin_id,
    ))
    return ann




@router.post("/announcements/{ann_id}/email")
async def email_announcement(ann_id: str, request: Request):
    await _require_role(request, "admin")
    rows = await db.get_announcements(active_only=False)
    ann = next((r for r in rows if r["id"] == ann_id), None)
    if not ann:
        raise HTTPException(404, "Announcement not found")
    users = await db.list_users()
    targets = [u for u in users if u.get("email") and u.get("email_verified") and u.get("status") != "disabled"]
    if not targets:
        return {"ok": True, "sent": 0, "msg": "No users with verified emails"}

    from ...mailer import send_announcement
    async def _blast():
        sent = 0
        for u in targets:
            try:
                await send_announcement(u["email"], u["username"], ann["ann_type"], ann["message"])
                sent += 1
            except Exception:
                pass
        return sent

    import asyncio as _aio
    sent = await _blast()
    return {"ok": True, "sent": sent}




@router.post("/smtp/test")
async def test_smtp(request: Request):
    await _require_role(request, "admin")
    body = await request_json(request)
    to = (body.get("to") or "").strip()
    if not to:
        raise HTTPException(400, "Recipient email required")
    from ...mailer import send_email
    try:
        await send_email(to, "Grevikt SMTP test", "<p>SMTP is working correctly.</p>")
    except Exception as e:
        raise HTTPException(500, str(e))
    return {"ok": True}




@router.delete("/announcements/{ann_id}")
async def admin_dismiss_announcement(ann_id: str, request: Request):
    await _require_role(request, "admin")
    await db.dismiss_announcement(ann_id)
    admin_id = get_request_user_id(request)

    from ...state import broadcast_live
    await broadcast_live({
        "type": "announcement_dismiss",
        "id": ann_id,
    })

    await log_action(admin_id, "admin_dismiss_announcement", {"id": ann_id})
    return {"ok": True}


# ── Invites ──
