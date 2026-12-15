"""Database helpers: users."""

import secrets
import time

from ..database import get_db, new_id


# ── Users ──

async def create_user(username: str, password_hash: str, role: str = "user",
                      discord_id: str = None, license_id: str = None) -> dict:
    db = await get_db()
    uid = new_id()
    import time
    await db.execute(
        "INSERT INTO users (id, username, password_hash, discord_id, license_id, role, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (uid, username, password_hash, discord_id, license_id, role, int(time.time()))
    )
    await db.commit()
    return {"id": uid, "username": username, "role": role}


async def get_user_by_username(username: str) -> dict | None:
    db = await get_db()
    row = await db.execute_fetchall("SELECT * FROM users WHERE username = ?", (username,))
    return dict(row[0]) if row else None


async def get_user_by_id(user_id: str) -> dict | None:
    db = await get_db()
    row = await db.execute_fetchall("SELECT * FROM users WHERE id = ?", (user_id,))
    return dict(row[0]) if row else None


async def list_users() -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT id, username, discord_id, license_id, role, created_at, expires_at, "
        "status, last_login_at, last_login_ip, email, email_verified FROM users"
    )
    return [dict(r) for r in rows]


async def get_user_by_email(email: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM users WHERE lower(email) = lower(?)", (email,)
    )
    return dict(rows[0]) if rows else None


async def create_email_token(user_id: str, token_type: str,
                             expires_in: int = 3600) -> str:
    import secrets
    import time
    db = await get_db()
    uid = new_id()
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    await db.execute(
        "INSERT INTO email_tokens (id, user_id, token, type, expires_at, used, created_at) "
        "VALUES (?, ?, ?, ?, ?, 0, ?)",
        (uid, user_id, token, token_type, now + expires_in, now)
    )
    await db.commit()
    return token


async def get_email_token(token: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM email_tokens WHERE token = ?", (token,)
    )
    return dict(rows[0]) if rows else None


async def mark_email_token_used(token_id: str) -> None:
    db = await get_db()
    await db.execute("UPDATE email_tokens SET used = 1 WHERE id = ?", (token_id,))
    await db.commit()


async def update_user(user_id: str, **fields):
    db = await get_db()
    sets = ", ".join(f"{k} = ?" for k in fields)
    vals = list(fields.values()) + [user_id]
    await db.execute(f"UPDATE users SET {sets} WHERE id = ?", vals)
    await db.commit()


async def set_onboarding_version(user_id: str, version: int):
    conn = await get_db()
    await conn.execute(
        "UPDATE users SET onboarding_version = ? WHERE id = ?", (version, user_id))
    await conn.commit()


async def increment_token_version(user_id: str) -> int:
    conn = await get_db()
    await conn.execute(
        "UPDATE users SET token_version = COALESCE(token_version, 1) + 1 WHERE id = ?",
        (user_id,))
    await conn.commit()
    row = await conn.execute_fetchall(
        "SELECT token_version FROM users WHERE id = ?", (user_id,))
    return row[0]["token_version"] if row else 1


# ── User Notes (admin) ──

async def add_user_note(user_id: str, author_id: str, text: str) -> dict:
    db = await get_db()
    nid = new_id()
    import time
    now = int(time.time())
    await db.execute(
        "INSERT INTO user_notes (id, user_id, author_id, text, created_at) VALUES (?, ?, ?, ?, ?)",
        (nid, user_id, author_id, text, now))
    await db.commit()
    return {"id": nid, "user_id": user_id, "author_id": author_id, "text": text, "created_at": now}


async def get_user_notes(user_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT n.*, u.username AS author_username FROM user_notes n "
        "JOIN users u ON n.author_id = u.id WHERE n.user_id = ? ORDER BY n.created_at DESC",
        (user_id,))
    return [dict(r) for r in rows]


async def delete_user_note(note_id: str):
    db = await get_db()
    await db.execute("DELETE FROM user_notes WHERE id = ?", (note_id,))
    await db.commit()


