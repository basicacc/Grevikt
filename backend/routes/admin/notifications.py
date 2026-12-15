"""Admin API — admin notifications."""

from fastapi import Request

from ... import database as db
from ._common import _require_role, router


@router.get("/notifications")
async def get_notifications(request: Request):
    await _require_role(request, "operator")
    rows = await db.get_admin_notifications(limit=100)
    mapped = [
        {
            "id": r["id"],
            "ts": r.get("created_at", 0),
            "created_at": r.get("created_at", 0),
            "level": "info",
            "category": r.get("category", ""),
            "title": r.get("title", ""),
            "body": r.get("body", "") or "",
            "message": r.get("title", "") + (" — " + r["body"] if r.get("body") else ""),
            "link": r.get("link") or None,
            "read": bool(r.get("read", 0)),
        }
        for r in rows
    ]
    unread = sum(1 for r in mapped if not r["read"])
    return {"notifications": mapped, "unread": unread}




@router.get("/notifications/count")
async def get_notification_count(request: Request):
    await _require_role(request, "operator")
    count = await db.get_admin_notification_count()
    return {"unread": count}




@router.post("/notifications/{notif_id}/read")
async def mark_notification_read(notif_id: str, request: Request):
    await _require_role(request, "operator")
    await db.mark_notification_read(notif_id)
    return {"ok": True}




@router.post("/notifications/read-all")
async def mark_all_read(request: Request):
    await _require_role(request, "operator")
    await db.mark_all_notifications_read()
    return {"ok": True}


# ── Audit Retention ──
