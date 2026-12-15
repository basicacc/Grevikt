"""Database helpers: totp."""

import time

from ..database import _db, get_db, new_id


# ── TOTP ──

async def _migrate_totp_replay_columns():
    db = await get_db()
    cols = [r["name"] for r in await db.execute_fetchall("PRAGMA table_info(totp_secrets)")]
    if "last_used_code" not in cols:
        await db.execute("ALTER TABLE totp_secrets ADD COLUMN last_used_code TEXT")
    if "last_used_at" not in cols:
        await db.execute("ALTER TABLE totp_secrets ADD COLUMN last_used_at INTEGER")
    if "failed_attempts" not in cols:
        await db.execute("ALTER TABLE totp_secrets ADD COLUMN failed_attempts INTEGER NOT NULL DEFAULT 0")
    if "last_failed_at" not in cols:
        await db.execute("ALTER TABLE totp_secrets ADD COLUMN last_failed_at INTEGER")
    # Older rows stored a raw unix timestamp in last_used_at (seconds), while the
    # replay guard compares time-steps (unix // 30). A timestamp is always larger
    # than any step, so such a row blocked every correct code forever. Zero them
    # once; the next successful login writes a proper step.
    await db.execute("UPDATE totp_secrets SET last_used_at = 0 WHERE last_used_at > 100000000")
    await db.commit()


async def is_totp_replay(user_id: str, step: int) -> bool:
    """True if the given 30s time-step was already redeemed for this user.

    ``totp_secrets.last_used_at`` stores the highest absolute time-step
    (unix // 30) that has been redeemed. Only the current and previous steps
    are acceptable (matching the ±1 valid window); anything older can never be
    correct again, and a step <= the high-water mark has already been used.
    """
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT last_used_at FROM totp_secrets WHERE user_id = ?", (user_id,))
    if not rows:
        return False
    used_step = int(rows[0]["last_used_at"] or 0)
    # Defensive: a unix timestamp from an old row is not a step. Extra safety on
    # top of the one-time cleanup in _migrate_totp_replay_columns.
    if used_step > 100_000_000:
        used_step = 0
    if step < (int(time.time()) // 30) - 1:
        return True  # expired step — can never authenticate
    return used_step >= int(step)


async def record_totp_use(user_id: str, step: int):
    db = await get_db()
    await db.execute(
        "UPDATE totp_secrets SET last_used_at=?, failed_attempts=0 WHERE user_id=? "
        "AND (last_used_at IS NULL OR last_used_at < ?)",
        (int(step), user_id, int(step)))
    await db.commit()


async def record_totp_failure(user_id: str) -> int:
    """Increment the failed-code counter for a user. Returns the new value."""
    db = await get_db()
    await db.execute(
        "UPDATE totp_secrets SET failed_attempts = COALESCE(failed_attempts, 0) + 1 "
        "WHERE user_id = ?", (user_id,))
    await db.commit()
    rows = await db.execute_fetchall(
        "SELECT failed_attempts FROM totp_secrets WHERE user_id = ?", (user_id,))
    return int(rows[0]["failed_attempts"] or 0) if rows else 0


async def reset_totp_failures(user_id: str):
    db = await get_db()
    await db.execute(
        "UPDATE totp_secrets SET failed_attempts = 0 WHERE user_id = ?", (user_id,))
    await db.commit()


async def get_totp_failures(user_id: str) -> int:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT failed_attempts FROM totp_secrets WHERE user_id = ?", (user_id,))
    return int(rows[0]["failed_attempts"] or 0) if rows else 0


async def upsert_totp_secret(user_id: str, secret: str, enabled: bool = False,
                              pending: bool = True):
    db = await get_db()
    now = int(time.time())
    await db.execute(
        "INSERT INTO totp_secrets (user_id, secret, enabled, pending, created_at) "
        "VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET secret=?, enabled=?, pending=?, created_at=?",
        (user_id, secret, int(enabled), int(pending), now,
         secret, int(enabled), int(pending), now))
    await db.commit()


async def get_totp_secret(user_id: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM totp_secrets WHERE user_id = ?", (user_id,))
    return dict(rows[0]) if rows else None


async def delete_totp_secret(user_id: str):
    db = await get_db()
    await db.execute("DELETE FROM totp_secrets WHERE user_id = ?", (user_id,))
    await db.execute("DELETE FROM totp_backup_codes WHERE user_id = ?", (user_id,))
    await db.commit()


async def store_totp_backup_codes(user_id: str, code_hashes: list[str]):
    db = await get_db()
    await db.execute("DELETE FROM totp_backup_codes WHERE user_id = ?", (user_id,))
    now = int(time.time())
    for h in code_hashes:
        await db.execute(
            "INSERT INTO totp_backup_codes (id, user_id, code_hash, used, created_at) "
            "VALUES (?, ?, ?, 0, ?)",
            (new_id(), user_id, h, now))
    await db.commit()


async def get_totp_backup_codes(user_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM totp_backup_codes WHERE user_id = ? ORDER BY created_at ASC",
        (user_id,))
    return [dict(r) for r in rows]


async def use_totp_backup_code(code_id: str):
    db = await get_db()
    now = int(time.time())
    await db.execute(
        "UPDATE totp_backup_codes SET used = 1, used_at = ? WHERE id = ?",
        (now, code_id))
    await db.commit()


async def count_totp_backup_codes_remaining(user_id: str) -> int:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT COUNT(*) AS n FROM totp_backup_codes WHERE user_id = ? AND used = 0",
        (user_id,))
    return rows[0]["n"] if rows else 0


async def get_build_presets(user_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT id, name, config_json, created_at FROM build_presets WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,))
    return [dict(r) for r in rows]


async def save_build_preset(preset_id: str, user_id: str, name: str, config_json: str) -> None:
    import time as _time
    db = await get_db()
    await db.execute(
        "INSERT INTO build_presets (id, user_id, name, config_json, created_at) VALUES (?, ?, ?, ?, ?)",
        (preset_id, user_id, name, config_json, int(_time.time())))
    await db.commit()


async def delete_build_preset(preset_id: str, user_id: str) -> bool:
    db = await get_db()
    cur = await db.execute(
        "DELETE FROM build_presets WHERE id = ? AND user_id = ?",
        (preset_id, user_id))
    await db.commit()
    return cur.rowcount > 0


async def close_db():
    global _db
    if _db:
        await _db.close()
        _db = None


