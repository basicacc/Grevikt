"""Database helpers: logins."""

import time

from ..database import get_db, new_id


# ── Login Tracking ──

BRUTEFORCE_WINDOW = 300
BRUTEFORCE_THRESHOLD = 5


async def record_login(user_id: str, ip: str, user_agent: str,
                       success: bool, failure_reason: str = None,
                       country: str = None, city: str = None,
                       lat: float = None, lng: float = None):
    conn = await get_db()
    now = int(time.time())
    await conn.execute(
        "INSERT INTO user_logins (id, user_id, ip, user_agent, success, failure_reason, "
        "country, city, lat, lng, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (new_id(), user_id, ip, user_agent, int(success), failure_reason,
         country, city, lat, lng, now))
    if success:
        await conn.execute(
            "UPDATE users SET last_login_at = ?, last_login_ip = ? WHERE id = ?",
            (now, ip, user_id))
    await conn.commit()


async def get_recent_failures(user_id: str) -> int:
    conn = await get_db()
    cutoff = int(time.time()) - BRUTEFORCE_WINDOW
    rows = await conn.execute_fetchall(
        "SELECT COUNT(*) as cnt FROM user_logins "
        "WHERE user_id = ? AND success = 0 AND created_at > ?",
        (user_id, cutoff))
    return rows[0]["cnt"] if rows else 0


async def get_recent_logins_geo(limit: int = 200, since: int = None,
                                until: int = None, user_id: str = None,
                                country: str = None) -> list[dict]:
    db = await get_db()
    clauses = ["l.lat IS NOT NULL AND l.lng IS NOT NULL"]
    params: list = []
    if since:
        clauses.append("l.created_at >= ?"); params.append(since)
    if until:
        clauses.append("l.created_at <= ?"); params.append(until)
    if user_id:
        clauses.append("l.user_id = ?"); params.append(user_id)
    if country:
        clauses.append("l.country LIKE ?"); params.append(f"%{country}%")
    where = "WHERE " + " AND ".join(clauses)
    params.append(limit)
    rows = await db.execute_fetchall(
        f"SELECT l.id, l.user_id, l.ip, l.success, l.country, l.city, l.lat, l.lng, l.created_at, u.username "
        f"FROM user_logins l LEFT JOIN users u ON l.user_id = u.id "
        f"{where} ORDER BY l.created_at DESC LIMIT ?", params)
    return [dict(r) for r in rows]


async def get_user_logins(user_id: str, limit: int = 50) -> list[dict]:
    conn = await get_db()
    rows = await conn.execute_fetchall(
        "SELECT * FROM user_logins WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
        (user_id, limit))
    return [dict(r) for r in rows]


