"""Database helpers: tokens."""

import time

from ..database import get_db


# ── Refresh Tokens ──

async def store_refresh_token(jti: str, user_id: str, expires_at: int):
    db = await get_db()
    await db.execute(
        "INSERT INTO refresh_tokens (jti, user_id, expires_at) VALUES (?, ?, ?)",
        (jti, user_id, expires_at))
    await db.commit()


async def is_refresh_token_valid(jti: str) -> bool:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT 1 FROM refresh_tokens WHERE jti = ?", (jti,))
    return len(rows) > 0


async def revoke_refresh_token(jti: str):
    db = await get_db()
    await db.execute("DELETE FROM refresh_tokens WHERE jti = ?", (jti,))
    await db.commit()


async def revoke_all_refresh_tokens(user_id: str):
    db = await get_db()
    await db.execute("DELETE FROM refresh_tokens WHERE user_id = ?", (user_id,))
    await db.commit()


async def cleanup_expired_refresh_tokens():
    import time
    db = await get_db()
    await db.execute("DELETE FROM refresh_tokens WHERE expires_at < ?", (int(time.time()),))
    await db.commit()


async def count_active_refresh_tokens(user_id: str) -> int:
    import time
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT COUNT(*) as cnt FROM refresh_tokens WHERE user_id = ? AND expires_at > ?",
        (user_id, int(time.time())))
    return rows[0]["cnt"] if rows else 0


async def list_active_refresh_tokens(user_id: str) -> list[dict]:
    """Active refresh-token sessions for a user, newest expiry first."""
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT jti, expires_at FROM refresh_tokens WHERE user_id = ? AND expires_at > ?"
        " ORDER BY expires_at DESC",
        (user_id, int(time.time())))
    return [dict(r) for r in rows]


async def revoke_refresh_token_for_user(jti: str, user_id: str) -> bool:
    """Revoke one session, but only if it belongs to that user."""
    db = await get_db()
    cur = await db.execute(
        "DELETE FROM refresh_tokens WHERE jti = ? AND user_id = ?", (jti, user_id))
    await db.commit()
    return cur.rowcount > 0


async def expire_oldest_refresh_tokens(user_id: str, keep: int):
    import time
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT jti FROM refresh_tokens WHERE user_id = ? AND expires_at > ? ORDER BY expires_at DESC",
        (user_id, int(time.time())))
    to_delete = [r["jti"] for r in rows[keep:]]
    for jti in to_delete:
        await db.execute("DELETE FROM refresh_tokens WHERE jti = ?", (jti,))
    if to_delete:
        await db.commit()
    return len(to_delete)


