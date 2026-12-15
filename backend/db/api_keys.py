"""Database helpers: api keys."""

import json
import time

from ..database import get_db, new_id


# ── API Keys ──

async def create_api_key(user_id: str, key_hash: str, key_prefix: str,
                          name: str, scopes: list,
                          expires_at: int = None) -> str:
    db = await get_db()
    kid = new_id()
    import json
    await db.execute(
        "INSERT INTO api_keys (id, user_id, key_hash, key_prefix, name, scopes_json, "
        "expires_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (kid, user_id, key_hash, key_prefix, name, json.dumps(scopes),
         expires_at, int(time.time())))
    await db.commit()
    return kid


async def get_api_keys(user_id: str = None) -> list[dict]:
    db = await get_db()
    if user_id:
        rows = await db.execute_fetchall(
            "SELECT * FROM api_keys WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,))
    else:
        rows = await db.execute_fetchall(
            "SELECT * FROM api_keys ORDER BY last_used_at DESC NULLS LAST, created_at DESC")
    return [dict(r) for r in rows]


async def get_api_key_by_id(key_id: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM api_keys WHERE id = ?", (key_id,))
    return dict(rows[0]) if rows else None


async def get_api_key_by_hash(key_hash: str) -> dict | None:
    """Look up one live API key by its hash. Uses idx_api_keys_hash."""
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM api_keys WHERE key_hash = ? AND revoked = 0 LIMIT 1", (key_hash,))
    return dict(rows[0]) if rows else None


async def get_all_api_key_hashes() -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM api_keys WHERE revoked = 0")
    return [dict(r) for r in rows]


async def revoke_api_key(key_id: str):
    db = await get_db()
    await db.execute("UPDATE api_keys SET revoked = 1 WHERE id = ?", (key_id,))
    await db.commit()


async def touch_api_key(key_id: str):
    db = await get_db()
    await db.execute(
        "UPDATE api_keys SET last_used_at = ?, use_count = use_count + 1 WHERE id = ?",
        (int(time.time()), key_id))
    await db.commit()


async def check_and_increment_api_daily(user_id: str, limit: int) -> bool:
    """Atomically increment daily API usage; return False if limit exceeded."""
    import datetime
    today = datetime.date.today().isoformat()
    db = await get_db()
    await db.execute(
        "INSERT INTO api_daily_usage (user_id, date, count) VALUES (?, ?, 1) "
        "ON CONFLICT(user_id, date) DO UPDATE SET count = count + 1",
        (user_id, today))
    await db.commit()
    rows = await db.execute_fetchall(
        "SELECT count FROM api_daily_usage WHERE user_id = ? AND date = ?",
        (user_id, today))
    count = rows[0]["count"] if rows else 1
    return count <= limit


async def get_api_daily_count(user_id: str) -> int:
    import datetime
    today = datetime.date.today().isoformat()
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT count FROM api_daily_usage WHERE user_id = ? AND date = ?",
        (user_id, today))
    return rows[0]["count"] if rows else 0


async def revoke_user_api_keys(user_id: str):
    db = await get_db()
    await db.execute("UPDATE api_keys SET revoked = 1 WHERE user_id = ?", (user_id,))
    await db.commit()


async def delete_api_key(key_id: str):
    db = await get_db()
    await db.execute("DELETE FROM api_keys WHERE id = ?", (key_id,))
    await db.commit()


