"""Database helpers: loot."""

import time

from ..database import get_db, new_id


# ── Loot ──

async def insert_loot(session_id: str, loot_type: str, data_json: str,
                      source_file: str = None, campaign_id: str = None) -> str:
    db = await get_db()
    lid = new_id()
    import time
    await db.execute(
        "INSERT INTO loot (id, campaign_id, session_id, type, data_json, source_file, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (lid, campaign_id, session_id, loot_type, data_json, source_file, int(time.time())))
    await db.commit()
    return lid


async def get_loot(limit: int = 100, offset: int = 0, loot_type: str = None,
                   session_id: str = None, campaign_id: str = None,
                   user_id: str = None) -> list[dict]:
    db = await get_db()
    clauses = []
    params = []
    if loot_type:
        clauses.append("l.type = ?")
        params.append(loot_type)
    if session_id:
        clauses.append("l.session_id = ?")
        params.append(session_id)
    if campaign_id:
        clauses.append("l.campaign_id = ?")
        params.append(campaign_id)
    if user_id is not None:
        clauses.append("s.user_id = ?")
        params.append(user_id)
    if user_id is not None:
        from_clause = "FROM loot l LEFT JOIN sessions s ON l.session_id = s.id"
        select = "SELECT l.*"
    else:
        from_clause = "FROM loot l"
        select = "SELECT l.*"
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    params += [limit, offset]
    rows = await db.execute_fetchall(
        f"{select} {from_clause} {where} ORDER BY l.created_at DESC LIMIT ? OFFSET ?",
        params)
    return [dict(r) for r in rows]


async def get_loot_by_id(loot_id: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM loot WHERE id = ?", (loot_id,))
    return dict(rows[0]) if rows else None


# ── Credential Map ──

async def insert_credential(loot_id: str, username: str = None, password_or_hash: str = None,
                            domain: str = None, url: str = None, source: str = None,
                            hosts_json: str = None):
    db = await get_db()
    import time
    await db.execute(
        "INSERT INTO credential_map (id, loot_id, username, password_or_hash, domain, url, source, hosts_json, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (new_id(), loot_id, username, password_or_hash, domain, url, source, hosts_json, int(time.time())))
    await db.commit()


async def search_credentials(username: str = None, domain: str = None,
                             campaign_id: str = None, limit: int = 100,
                             user_id: str = None) -> list[dict]:
    db = await get_db()
    clauses = []
    params = []
    if username:
        clauses.append("cm.username LIKE ?")
        params.append(f"%{username}%")
    if domain:
        clauses.append("cm.domain LIKE ?")
        params.append(f"%{domain}%")
    if campaign_id:
        clauses.append("l.campaign_id = ?")
        params.append(campaign_id)
    if user_id is not None:
        clauses.append("s.user_id = ?")
        params.append(user_id)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    params.append(limit)
    if user_id is not None:
        rows = await db.execute_fetchall(
            f"SELECT cm.*, l.session_id, l.type as loot_type FROM credential_map cm "
            f"JOIN loot l ON cm.loot_id = l.id "
            f"LEFT JOIN sessions s ON l.session_id = s.id {where} "
            f"ORDER BY cm.created_at DESC LIMIT ?", params)
    else:
        rows = await db.execute_fetchall(
            f"SELECT cm.*, l.session_id, l.type as loot_type FROM credential_map cm "
            f"JOIN loot l ON cm.loot_id = l.id {where} "
            f"ORDER BY cm.created_at DESC LIMIT ?", params)
    return [dict(r) for r in rows]


