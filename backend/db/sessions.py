"""Database helpers: sessions."""

import json
import time

from ..database import get_db


# ── Sessions ──

async def upsert_session(session_id: str, user_id: str, build_id: str = None,
                         build_token: str = None, implant_id: str = None,
                         addr: str = None, transport_via: str = None,
                         os_type: str = None, gate_id: str = None):
    db = await get_db()
    import time
    now = int(time.time())
    # Inherit campaign_id from the build that generated this session
    campaign_id = None
    if build_id:
        brows = await db.execute_fetchall(
            "SELECT campaign_id FROM builds WHERE id = ?", (build_id,))
        if brows and brows[0]["campaign_id"]:
            campaign_id = brows[0]["campaign_id"]
    await db.execute(
        "INSERT INTO sessions (id, user_id, build_id, build_token, implant_id, addr, transport_via, gate_id, os_type, connected_at, last_seen, disconnected_at, campaign_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?) "
        "ON CONFLICT(id) DO UPDATE SET last_seen = ?, addr = COALESCE(?, addr), "
        "gate_id = COALESCE(?, gate_id), os_type = COALESCE(?, os_type), "
        "transport_via = COALESCE(?, transport_via), disconnected_at = NULL",
        (session_id, user_id, build_id, build_token, implant_id, addr, transport_via, gate_id, os_type, now, now, campaign_id,
         now, addr, gate_id, os_type, transport_via)
    )
    await db.commit()


async def delete_session(session_id: str):
    db = await get_db()
    await db.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    await db.commit()


async def mark_session_disconnected(session_id: str):
    db = await get_db()
    import time
    now = int(time.time())
    await db.execute(
        "UPDATE sessions SET disconnected_at = ?, last_seen = ? WHERE id = ?",
        (now, now, session_id)
    )
    await db.commit()


async def update_session_parent(session_id: str, parent_session_id: str):
    db = await get_db()
    await db.execute(
        "UPDATE sessions SET parent_session_id = ? WHERE id = ?",
        (parent_session_id, session_id)
    )
    await db.commit()


async def disconnect_orphaned_tcp_sessions():
    """Mark all non-HTTP, non-spoke sessions with no disconnected_at as disconnected.

    Called on server startup: TCP sockets die when the process exits, so any
    session without disconnected_at that isn't HTTP (which can survive restarts)
    or spoke-routed is an orphan.
    """
    db = await get_db()
    import time
    now = int(time.time())
    await db.execute(
        "UPDATE sessions SET disconnected_at = ? "
        "WHERE disconnected_at IS NULL "
        "AND (transport_via IS NULL OR transport_via != 'http') "
        "AND (spoke_id IS NULL OR spoke_id = '')",
        (now,),
    )
    await db.commit()


async def touch_session_last_seen(session_id: str, ts: int):
    db = await get_db()
    await db.execute(
        "UPDATE sessions SET last_seen = ?, disconnected_at = NULL WHERE id = ?",
        (ts, session_id)
    )
    await db.commit()


async def get_stale_http_sessions(cutoff: int) -> list[dict]:
    """Return HTTP-transport sessions whose last_seen is older than cutoff and have no disconnected_at."""
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT id FROM sessions WHERE transport_via = 'http' AND last_seen < ? AND disconnected_at IS NULL",
        (cutoff,)
    )
    return [dict(r) for r in rows]


async def get_session_by_id(session_id: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM sessions WHERE id = ? LIMIT 1", (session_id,))
    return dict(rows[0]) if rows else None


async def get_db_sessions(user_id: str = None, admin: bool = False) -> list[dict]:
    db = await get_db()
    if admin:
        rows = await db.execute_fetchall(
            "SELECT * FROM sessions ORDER BY last_seen DESC LIMIT 500")
    else:
        rows = await db.execute_fetchall(
            "SELECT * FROM sessions WHERE user_id = ? ORDER BY last_seen DESC LIMIT 500",
            (user_id,))
    return [dict(r) for r in rows]


async def get_user_id_for_transport_key(fingerprint_hex: str) -> str | None:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT user_id FROM builds WHERE transport_key_hex LIKE ? LIMIT 1",
        (fingerprint_hex + "%",))
    return rows[0]["user_id"] if rows else None


async def count_sessions_per_build() -> dict[str, int]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT build_id, COUNT(*) as cnt FROM sessions WHERE build_id IS NOT NULL GROUP BY build_id")
    return {r["build_id"]: r["cnt"] for r in rows}


async def get_user_bandwidth_mb(user_id: str) -> float:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT detail_json FROM audit_log WHERE user_id = ? AND action = 'exfil_received'",
        (user_id,))
    total = 0
    for r in rows:
        try:
            d = json.loads(r["detail_json"]) if r["detail_json"] else {}
            total += d.get("size", 0)
        except Exception:
            pass
    return total / (1024 * 1024)


# ── Live HTTP Sessions (persist across restarts) ──

async def save_live_session(sid: str, folder: str, addr: str,
                            user_id: str = "", os_type: str = "",
                            seal_key: bytes | None = None):
    db = await get_db()
    seal_hex = seal_key.hex() if seal_key else ""
    await db.execute("""
        INSERT INTO live_http_sessions (sid, folder, addr, user_id, os_type, seal_key_hex, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(sid) DO UPDATE SET
            folder=excluded.folder, addr=excluded.addr, user_id=excluded.user_id,
            os_type=excluded.os_type, seal_key_hex=excluded.seal_key_hex,
            updated_at=excluded.updated_at
    """, (sid, folder, addr, user_id or "", os_type, seal_hex, int(time.time())))
    await db.commit()


async def update_live_session_seal_key(sid: str, seal_key: bytes):
    db = await get_db()
    await db.execute(
        "UPDATE live_http_sessions SET seal_key_hex = ?, updated_at = ? WHERE sid = ?",
        (seal_key.hex(), int(time.time()), sid))
    await db.commit()


async def load_live_sessions() -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM live_http_sessions")
    return [dict(r) for r in rows]


async def delete_live_session(sid: str):
    db = await get_db()
    await db.execute("DELETE FROM live_http_sessions WHERE sid = ?", (sid,))
    await db.commit()


