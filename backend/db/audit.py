"""Database helpers: audit."""

import time

from ..database import get_db, new_id


# ── Audit Log ──

async def insert_audit(user_id: str, action: str, detail_json: str = None,
                       campaign_id: str = None, session_id: str = None, ip: str = None):
    db = await get_db()
    import time
    await db.execute(
        "INSERT INTO audit_log (id, user_id, campaign_id, session_id, action, detail_json, ip, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (new_id(), user_id, campaign_id, session_id, action, detail_json, ip, int(time.time())))
    await db.commit()


async def get_audit_log(limit: int = 100, offset: int = 0, user_id: str = None,
                        campaign_id: str = None, session_id: str = None,
                        action: str = None, ip: str = None,
                        since: int = None, until: int = None,
                        q: str = None) -> list[dict]:
    db = await get_db()
    clauses = []
    params = []
    if user_id:
        clauses.append("user_id = ?")
        params.append(user_id)
    if campaign_id:
        clauses.append("campaign_id = ?")
        params.append(campaign_id)
    if session_id:
        clauses.append("session_id = ?")
        params.append(session_id)
    if action:
        clauses.append("action = ?")
        params.append(action)
    if ip:
        clauses.append("ip LIKE ?")
        params.append(f"%{ip}%")
    if since:
        clauses.append("created_at >= ?")
        params.append(since)
    if until:
        clauses.append("created_at <= ?")
        params.append(until)
    if q:
        clauses.append("(action LIKE ? OR detail_json LIKE ? OR ip LIKE ? OR session_id LIKE ? OR user_id LIKE ?)")
        qp = f"%{q}%"
        params.extend([qp, qp, qp, qp, qp])
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    params += [limit, offset]
    rows = await db.execute_fetchall(
        f"SELECT * FROM audit_log {where} ORDER BY created_at DESC LIMIT ? OFFSET ?", params)
    return [dict(r) for r in rows]


