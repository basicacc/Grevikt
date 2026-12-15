"""Admin API — user activity heatmap."""

import time
from fastapi import Request

from ... import database as db
from ._common import _require_role, router


@router.get("/activity-heatmap")
async def activity_heatmap(request: Request):
    await _require_role(request, "admin")
    uid = request.query_params.get("user_id")
    days = int(request.query_params.get("days", "30"))
    days = min(max(days, 7), 365)

    import datetime
    cutoff = int(time.time()) - days * 86400
    conn = await db.get_db()

    if uid:
        rows = await conn.execute_fetchall(
            "SELECT created_at FROM audit_log WHERE user_id = ? AND created_at >= ?",
            (uid, cutoff))
    else:
        rows = await conn.execute_fetchall(
            "SELECT created_at FROM audit_log WHERE created_at >= ?", (cutoff,))

    grid = [[0] * 24 for _ in range(7)]
    for r in rows:
        dt = datetime.datetime.fromtimestamp(r["created_at"])
        grid[dt.weekday()][dt.hour] += 1

    return {
        "grid": grid,
        "days": days,
        "user_id": uid,
        "labels_dow": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    }


# ── User Data Export ──
