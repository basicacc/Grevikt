"""Database helpers: misc."""

import time

from ..database import get_db, new_id


# ── Download Log ──

async def record_download(user_id: str, build_id: str, filename: str,
                          ip: str = "", user_agent: str = ""):
    db = await get_db()
    await db.execute(
        "INSERT INTO download_log (id, user_id, build_id, filename, ip, user_agent, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (new_id(), user_id, build_id, filename, ip, user_agent, int(time.time())))
    await db.commit()


async def get_download_log(limit: int = 200, user_id: str = None,
                           build_id: str = None) -> list[dict]:
    db = await get_db()
    where = []
    params = []
    if user_id:
        where.append("user_id = ?")
        params.append(user_id)
    if build_id:
        where.append("build_id = ?")
        params.append(build_id)
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    params.append(limit)
    rows = await db.execute_fetchall(
        f"SELECT * FROM download_log{clause} ORDER BY created_at DESC LIMIT ?", params)
    return [dict(r) for r in rows]


# ── Admin Alerts ──

async def create_admin_alert(alert_type: str, config_json: str,
                              created_by: str = None) -> str:
    db = await get_db()
    aid = new_id()
    await db.execute(
        "INSERT INTO admin_alerts (id, alert_type, config_json, enabled, created_by, created_at) "
        "VALUES (?, ?, ?, 1, ?, ?)",
        (aid, alert_type, config_json, created_by, int(time.time())))
    await db.commit()
    return aid


async def get_admin_alerts(enabled_only: bool = False) -> list[dict]:
    db = await get_db()
    where = "WHERE enabled = 1" if enabled_only else ""
    rows = await db.execute_fetchall(
        f"SELECT * FROM admin_alerts {where} ORDER BY created_at DESC")
    return [dict(r) for r in rows]


async def update_admin_alert(alert_id: str, enabled: bool = None, config_json: str = None):
    db = await get_db()
    sets = []
    params = []
    if enabled is not None:
        sets.append("enabled = ?")
        params.append(1 if enabled else 0)
    if config_json is not None:
        sets.append("config_json = ?")
        params.append(config_json)
    if not sets:
        return
    params.append(alert_id)
    await db.execute(f"UPDATE admin_alerts SET {', '.join(sets)} WHERE id = ?", params)
    await db.commit()


async def delete_admin_alert(alert_id: str):
    db = await get_db()
    await db.execute("DELETE FROM admin_alerts WHERE id = ?", (alert_id,))
    await db.commit()


# ── Admin notifications (duplicate block removed — functions live above at line ~843) ──


