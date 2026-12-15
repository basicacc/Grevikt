"""Database helpers: spokes."""

import time

from ..database import get_db, new_id


# ── Spokes ──

async def upsert_spoke(spoke_id: str, status: str = None, last_seen: int = None,
                       session_count: int = None, public_url: str = None):
    db = await get_db()
    now = int(time.time())
    await db.execute(
        "INSERT INTO spokes (id, status, last_seen, session_count, connected_at) "
        "VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(id) DO UPDATE SET "
        "status       = COALESCE(?, status), "
        "last_seen    = COALESCE(?, last_seen), "
        "session_count= COALESCE(?, session_count), "
        "public_url   = COALESCE(?, public_url)",
        (spoke_id, status or "offline", last_seen or now, session_count or 0, now,
         status, last_seen, session_count, public_url),
    )
    await db.commit()


async def get_spokes() -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM spokes ORDER BY id")
    return [dict(r) for r in rows]


async def upsert_remote_session(session_id: str, user_id: str, spoke_id: str,
                                addr: str = "", os_type: str = "", hostname: str = "",
                                connected_at: int = None):
    db = await get_db()
    now = connected_at or int(time.time())
    await db.execute(
        "INSERT INTO sessions (id, user_id, addr, transport_via, os_type, hostname, spoke_id, connected_at, last_seen) "
        "VALUES (?, ?, ?, 'remote', ?, ?, ?, ?, ?) "
        "ON CONFLICT(id) DO UPDATE SET last_seen = ?, disconnected_at = NULL",
        (session_id, user_id, addr, os_type, hostname, spoke_id, now, now, now),
    )
    await db.commit()


async def update_spoke_session(session_id: str, data: dict):
    db = await get_db()
    allowed = {"hostname", "os_type", "last_seen"}
    sets, vals = [], []
    for k, v in data.items():
        if k in allowed:
            sets.append(f"{k} = ?")
            vals.append(v)
    if not sets:
        return
    vals.append(session_id)
    await db.execute(f"UPDATE sessions SET {', '.join(sets)} WHERE id = ?", vals)
    await db.commit()


async def mark_spoke_sessions_offline(spoke_id: str):
    db = await get_db()
    now = int(time.time())
    await db.execute(
        "UPDATE sessions SET disconnected_at = ?, last_seen = ? "
        "WHERE spoke_id = ? AND disconnected_at IS NULL",
        (now, now, spoke_id),
    )
    await db.commit()


async def insert_remote_exfil(spoke_id: str, data: dict):
    db = await get_db()
    eid = new_id()
    await db.execute(
        "INSERT INTO remote_exfil (id, spoke_id, session_id, filename, tag, size, ts, rel_path) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (eid, spoke_id,
         data.get("session", "") or data.get("session_id", ""),
         data.get("filename", ""),
         data.get("tag", ""),
         data.get("size", 0),
         data.get("ts", int(time.time())),
         data.get("rel_path", "")),
    )
    await db.commit()


async def get_remote_exfil(session_ids: list[str] = None, spoke_id: str = None,
                           limit: int = 500) -> list[dict]:
    db = await get_db()
    where, params = [], []
    if spoke_id:
        where.append("spoke_id = ?")
        params.append(spoke_id)
    if session_ids is not None:
        placeholders = ",".join("?" * len(session_ids))
        where.append(f"session_id IN ({placeholders})")
        params.extend(session_ids)
    clause = f"WHERE {' AND '.join(where)}" if where else ""
    params.append(limit)
    rows = await db.execute_fetchall(
        f"SELECT * FROM remote_exfil {clause} ORDER BY ts DESC LIMIT ?", params)
    return [dict(r) for r in rows]


