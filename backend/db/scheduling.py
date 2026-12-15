"""Database helpers: scheduling."""

import time

from ..database import get_db, new_id


# ── Scheduled Commands ──

async def create_scheduled_command(session_id: str, command: str, arg: str,
                                    schedule_cron: str, next_run: int,
                                    created_by: str = None) -> str:
    db = await get_db()
    sid = new_id()
    await db.execute(
        "INSERT INTO scheduled_commands (id, session_id, command, arg, schedule_cron, next_run, enabled, created_by, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)",
        (sid, session_id, command, arg, schedule_cron, next_run, created_by, int(time.time())))
    await db.commit()
    return sid


async def get_scheduled_commands(session_id: str = None, enabled_only: bool = False) -> list[dict]:
    db = await get_db()
    clauses = []
    params = []
    if session_id:
        clauses.append("session_id = ?")
        params.append(session_id)
    if enabled_only:
        clauses.append("enabled = 1")
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    rows = await db.execute_fetchall(
        f"SELECT * FROM scheduled_commands {where} ORDER BY next_run ASC", params)
    return [dict(r) for r in rows]


async def get_due_scheduled_commands(now: int) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM scheduled_commands WHERE enabled = 1 AND next_run <= ?", (now,))
    return [dict(r) for r in rows]


async def update_scheduled_next_run(sched_id: str, next_run: int):
    db = await get_db()
    await db.execute("UPDATE scheduled_commands SET next_run = ? WHERE id = ?",
                     (next_run, sched_id))
    await db.commit()


async def toggle_scheduled_command(sched_id: str, enabled: bool):
    db = await get_db()
    await db.execute("UPDATE scheduled_commands SET enabled = ? WHERE id = ?",
                     (1 if enabled else 0, sched_id))
    await db.commit()


async def delete_scheduled_command(sched_id: str):
    db = await get_db()
    await db.execute("DELETE FROM scheduled_commands WHERE id = ?", (sched_id,))
    await db.commit()


# ── Session Command History ──

async def record_session_command(session_id: str, user_id: str, command: str,
                                  args: str = "", status: str = "sent") -> str:
    db = await get_db()
    cid = new_id()
    await db.execute(
        "INSERT INTO session_commands (id, session_id, user_id, command, args, status, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (cid, session_id, user_id, command, args, status, int(time.time())))
    await db.commit()
    return cid


async def update_session_command(cmd_id: str, status: str = None, result: str = None):
    db = await get_db()
    sets = []
    params = []
    if status is not None:
        sets.append("status = ?")
        params.append(status)
    if result is not None:
        sets.append("result = ?")
        params.append(result)
    if not sets:
        return
    params.append(cmd_id)
    await db.execute(f"UPDATE session_commands SET {', '.join(sets)} WHERE id = ?", params)
    await db.commit()


async def get_session_commands(session_id: str, limit: int = 100) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM session_commands WHERE session_id = ? ORDER BY created_at DESC LIMIT ?",
        (session_id, limit))
    return [dict(r) for r in rows]


