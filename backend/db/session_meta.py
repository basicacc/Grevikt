"""Database helpers: session meta."""

import time

from ..database import get_db, new_id


# ── Session Tags ──

async def add_session_tag(session_id: str, tag: str, created_by: str = None):
    db = await get_db()
    import time
    await db.execute(
        "INSERT OR IGNORE INTO session_tags (session_id, tag, created_by, created_at) VALUES (?, ?, ?, ?)",
        (session_id, tag, created_by, int(time.time())))
    await db.commit()


async def remove_session_tag(session_id: str, tag: str):
    db = await get_db()
    await db.execute("DELETE FROM session_tags WHERE session_id = ? AND tag = ?", (session_id, tag))
    await db.commit()


async def get_session_tags(session_id: str) -> list[str]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT tag FROM session_tags WHERE session_id = ?", (session_id,))
    return [r["tag"] for r in rows]


# ── Session Notes ──

async def add_session_note(session_id: str, user_id: str, text: str) -> dict:
    db = await get_db()
    nid = new_id()
    import time
    now = int(time.time())
    await db.execute(
        "INSERT INTO session_notes (id, session_id, user_id, text, created_at) VALUES (?, ?, ?, ?, ?)",
        (nid, session_id, user_id, text, now))
    await db.commit()
    return {"id": nid, "session_id": session_id, "user_id": user_id, "text": text, "created_at": now}


async def get_session_notes(session_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT n.*, u.username FROM session_notes n "
        "JOIN users u ON n.user_id = u.id WHERE n.session_id = ? ORDER BY n.created_at", (session_id,))
    return [dict(r) for r in rows]


async def delete_session_note(note_id: str):
    db = await get_db()
    await db.execute("DELETE FROM session_notes WHERE id = ?", (note_id,))
    await db.commit()


# ── Session Locks ──

async def lock_session(session_id: str, user_id: str, duration: int = 1800) -> bool:
    db = await get_db()
    import time
    now = int(time.time())
    existing = await db.execute_fetchall(
        "SELECT * FROM session_locks WHERE session_id = ? AND expires_at > ?",
        (session_id, now))
    if existing and existing[0]["user_id"] != user_id:
        return False
    await db.execute(
        "INSERT OR REPLACE INTO session_locks (session_id, user_id, locked_at, expires_at) VALUES (?, ?, ?, ?)",
        (session_id, user_id, now, now + duration))
    await db.commit()
    return True


async def unlock_session(session_id: str, user_id: str = None):
    db = await get_db()
    if user_id:
        await db.execute(
            "DELETE FROM session_locks WHERE session_id = ? AND user_id = ?",
            (session_id, user_id))
    else:
        await db.execute("DELETE FROM session_locks WHERE session_id = ?", (session_id,))
    await db.commit()


async def get_session_lock(session_id: str) -> dict | None:
    db = await get_db()
    import time
    rows = await db.execute_fetchall(
        "SELECT sl.*, u.username FROM session_locks sl "
        "JOIN users u ON sl.user_id = u.id "
        "WHERE sl.session_id = ? AND sl.expires_at > ?",
        (session_id, int(time.time())))
    return dict(rows[0]) if rows else None



