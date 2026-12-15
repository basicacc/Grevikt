"""Admin API — user data export."""

import json
from fastapi import Request
from fastapi.responses import JSONResponse

from ... import database as db
from ...audit import log_action
from ...state import (
    get_request_user_id,
)
from ._common import _require_role, router


@router.get("/users/{user_id}/export")
async def export_user_data(user_id: str, request: Request):
    await _require_role(request, "admin")

    user = await db.get_user_by_id(user_id)
    if not user:
        return JSONResponse({"error": "User not found"}, 404)

    import io
    import zipfile

    profile = {k: v for k, v in user.items() if k != "password_hash"}
    perms_raw = await db.get_user_permissions_raw(user_id)
    perms_resolved = await db.get_user_permissions(user_id)
    logins = await db.get_user_logins(user_id, limit=10000)
    builds = await db.get_builds_for_user(user_id)
    audit = await db.get_audit_log(limit=10000, user_id=user_id)
    groups = await db.get_user_groups(user_id)
    api_keys = await db.get_api_keys(user_id)

    conn = await db.get_db()
    session_rows = await conn.execute_fetchall(
        "SELECT * FROM sessions WHERE user_id = ? ORDER BY connected_at DESC", (user_id,))
    sessions = [dict(r) for r in session_rows]

    session_ids = [s["id"] for s in sessions]
    loot_items = []
    commands = []
    for sid in session_ids:
        loot_rows = await conn.execute_fetchall(
            "SELECT * FROM loot WHERE session_id = ? ORDER BY created_at DESC", (sid,))
        loot_items.extend([dict(r) for r in loot_rows])
        cmd_rows = await conn.execute_fetchall(
            "SELECT * FROM session_commands WHERE session_id = ? ORDER BY created_at DESC", (sid,))
        commands.extend([dict(r) for r in cmd_rows])

    note_rows = await conn.execute_fetchall(
        "SELECT * FROM user_notes WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
    notes = [dict(r) for r in note_rows]

    lic = await db.get_license_for_user(user_id)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("profile.json", json.dumps(profile, indent=2, default=str))
        zf.writestr("permissions_raw.json", json.dumps(perms_raw, indent=2, default=str))
        zf.writestr("permissions_resolved.json", json.dumps(perms_resolved, indent=2, default=str))
        zf.writestr("license.json", json.dumps(dict(lic) if lic else None, indent=2, default=str))
        zf.writestr("logins.json", json.dumps(logins, indent=2, default=str))
        zf.writestr("builds.json", json.dumps(builds, indent=2, default=str))
        zf.writestr("sessions.json", json.dumps(sessions, indent=2, default=str))
        zf.writestr("commands.json", json.dumps(commands, indent=2, default=str))
        zf.writestr("loot.json", json.dumps(loot_items, indent=2, default=str))
        zf.writestr("audit_log.json", json.dumps(audit, indent=2, default=str))
        zf.writestr("groups.json", json.dumps(groups, indent=2, default=str))
        zf.writestr("api_keys.json", json.dumps([
            {k: v for k, v in ak.items() if k != "key_hash"} for ak in api_keys
        ], indent=2, default=str))
        zf.writestr("notes.json", json.dumps(notes, indent=2, default=str))

    buf.seek(0)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "user_data_export", {"target_user": user_id})

    from fastapi.responses import StreamingResponse
    username = user.get("username", user_id[:8])
    return StreamingResponse(
        buf, media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="export_{username}.zip"'})


# ── Server Configuration ──
