"""Database helpers: events."""

import time

from ..database import get_db


# ── Live Events ──

async def insert_live_event(event: dict):
    import time, json as _json
    db = await get_db()
    await db.execute(
        "INSERT INTO live_events (ts, type, session_id, tag, data_json) VALUES (?, ?, ?, ?, ?)",
        (event.get("ts") or int(time.time()), event.get("type", ""),
         event.get("session") or event.get("id"), event.get("tag"),
         _json.dumps(event)))
    await db.commit()


async def get_live_events(limit: int = 200, after: int = 0, before: int = 0,
                          session_id: str = None, event_type: str = None) -> list[dict]:
    import json as _json
    db = await get_db()
    clauses, params = [], []
    if after:
        clauses.append("ts > ?"); params.append(after)
    if before:
        clauses.append("ts < ?"); params.append(before)
    if session_id:
        clauses.append("session_id = ?"); params.append(session_id)
    if event_type:
        clauses.append("type = ?"); params.append(event_type)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    params += [limit]
    rows = await db.execute_fetchall(
        f"SELECT data_json FROM live_events {where} ORDER BY ts DESC LIMIT ?", params)
    return [_json.loads(r["data_json"]) for r in rows]


async def delete_old_live_events(before_ts: int):
    db = await get_db()
    await db.execute("DELETE FROM live_events WHERE ts < ?", (before_ts,))
    await db.commit()


