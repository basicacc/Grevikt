"""Database helpers: chat."""

import time

from ..database import get_db


# ── Chat helpers ──────────────────────────────────────────────────────────────

async def chat_get_rooms_for_user(user_id: str, role: str) -> list[dict]:
    db = await get_db()
    if role in ('support', 'operator', 'admin', 'owner'):
        rows = await db.execute_fetchall("""
            SELECT r.*, crm.last_read_ts,
                   (SELECT COUNT(*) FROM chat_messages m
                    WHERE m.room_id = r.id AND m.ts > COALESCE(crm.last_read_ts, 0) AND m.deleted = 0) as unread,
                   (SELECT u.username FROM chat_room_members crm2
                    JOIN users u ON u.id = crm2.user_id
                    WHERE crm2.room_id = r.id AND crm2.user_id != ? AND r.type = 'dm' LIMIT 1) as other_username
            FROM chat_rooms r
            LEFT JOIN chat_room_members crm ON crm.room_id = r.id AND crm.user_id = ?
            WHERE crm.user_id = ? OR r.type = 'support'
            ORDER BY (SELECT MAX(ts) FROM chat_messages WHERE room_id = r.id) DESC
        """, (user_id, user_id, user_id))
    else:
        rows = await db.execute_fetchall("""
            SELECT r.*, crm.last_read_ts,
                   (SELECT COUNT(*) FROM chat_messages m
                    WHERE m.room_id = r.id AND m.ts > COALESCE(crm.last_read_ts, 0) AND m.deleted = 0) as unread,
                   (SELECT u.username FROM chat_room_members crm2
                    JOIN users u ON u.id = crm2.user_id
                    WHERE crm2.room_id = r.id AND crm2.user_id != ? AND r.type = 'dm' LIMIT 1) as other_username
            FROM chat_rooms r
            JOIN chat_room_members crm ON crm.room_id = r.id AND crm.user_id = ?
            ORDER BY (SELECT MAX(ts) FROM chat_messages WHERE room_id = r.id) DESC
        """, (user_id, user_id))
    return [dict(r) for r in rows]


async def chat_get_room(room_id: str) -> dict | None:
    db = await get_db()
    row = await db.execute_fetchall("SELECT * FROM chat_rooms WHERE id = ?", (room_id,))
    return dict(row[0]) if row else None


async def chat_is_member(room_id: str, user_id: str) -> bool:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT 1 FROM chat_room_members WHERE room_id = ? AND user_id = ?", (room_id, user_id))
    return bool(rows)


async def chat_get_members(room_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall("""
        SELECT crm.user_id, crm.last_read_ts, u.username, u.role
        FROM chat_room_members crm
        JOIN users u ON u.id = crm.user_id
        WHERE crm.room_id = ?
    """, (room_id,))
    return [dict(r) for r in rows]


async def chat_get_member_ids(room_id: str) -> list[str]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT user_id FROM chat_room_members WHERE room_id = ?", (room_id,))
    return [r["user_id"] for r in rows]


async def chat_create_room(room_id: str, rtype: str, name, created_by: str, member_ids: list) -> dict:
    db = await get_db()
    ts = int(time.time())
    await db.execute(
        "INSERT INTO chat_rooms (id, type, name, created_by, created_at) VALUES (?,?,?,?,?)",
        (room_id, rtype, name, created_by, ts))
    for uid in set(member_ids):
        await db.execute(
            "INSERT OR IGNORE INTO chat_room_members (room_id, user_id, last_read_ts) VALUES (?,?,0)",
            (room_id, uid))
    await db.commit()
    return {"id": room_id, "type": rtype, "name": name, "created_by": created_by, "created_at": ts}


async def chat_get_dm_room(user_a: str, user_b: str) -> dict | None:
    dm_id = "dm:" + ":".join(sorted([user_a, user_b]))
    return await chat_get_room(dm_id)


def _parse_attachments(raw) -> list:
    if not raw:
        return []
    out = []
    for part in raw.split(';;'):
        parts = part.split('|', 3)
        if len(parts) == 4:
            out.append({"id": parts[0], "filename": parts[1], "mimetype": parts[2], "size": int(parts[3] or 0)})
    return out


async def chat_get_reactions(message_id: str) -> dict:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT emoji, user_id FROM chat_reactions WHERE message_id = ?", (message_id,))
    out: dict = {}
    for r in rows:
        out.setdefault(r["emoji"], []).append(r["user_id"])
    return out


async def chat_get_messages(room_id: str, before_ts=None, limit: int = 50) -> list:
    db = await get_db()
    if before_ts:
        rows = await db.execute_fetchall("""
            SELECT m.*, GROUP_CONCAT(a.id || '|' || a.filename || '|' || COALESCE(a.mimetype,'') || '|' || COALESCE(a.size,0), ';;') as attachments_raw
            FROM chat_messages m
            LEFT JOIN chat_attachments a ON a.message_id = m.id
            WHERE m.room_id = ? AND m.ts < ?
            GROUP BY m.id ORDER BY m.ts DESC LIMIT ?
        """, (room_id, before_ts, limit))
    else:
        rows = await db.execute_fetchall("""
            SELECT m.*, GROUP_CONCAT(a.id || '|' || a.filename || '|' || COALESCE(a.mimetype,'') || '|' || COALESCE(a.size,0), ';;') as attachments_raw
            FROM chat_messages m
            LEFT JOIN chat_attachments a ON a.message_id = m.id
            WHERE m.room_id = ?
            GROUP BY m.id ORDER BY m.ts DESC LIMIT ?
        """, (room_id, limit))
    result = []
    for r in reversed(rows):
        d = dict(r)
        d['attachments'] = _parse_attachments(d.pop('attachments_raw', None))
        d['reactions'] = await chat_get_reactions(d['id'])
        d.setdefault('gif_url', None)
        result.append(d)
    return result


async def chat_insert_message(msg_id: str, room_id: str, user_id: str, username: str,
                               content: str, reply_to=None, gif_url: str = None) -> dict:
    db = await get_db()
    ts = int(time.time() * 1000)
    await db.execute(
        "INSERT INTO chat_messages (id, room_id, user_id, username, content, reply_to, ts, gif_url) VALUES (?,?,?,?,?,?,?,?)",
        (msg_id, room_id, user_id, username, content, reply_to, ts, gif_url))
    await db.commit()
    return {"id": msg_id, "room_id": room_id, "user_id": user_id, "username": username,
            "content": content, "reply_to": reply_to, "edited_at": None, "deleted": 0,
            "ts": ts, "attachments": [], "reactions": {}, "gif_url": gif_url}


async def chat_edit_message(msg_id: str, user_id: str, content: str) -> bool:
    db = await get_db()
    ts = int(time.time() * 1000)
    cur = await db.execute(
        "UPDATE chat_messages SET content=?, edited_at=? WHERE id=? AND user_id=? AND deleted=0",
        (content, ts, msg_id, user_id))
    await db.commit()
    return cur.rowcount > 0


async def chat_delete_message(msg_id: str, user_id: str, is_admin_user: bool) -> bool:
    db = await get_db()
    if is_admin_user:
        cur = await db.execute("UPDATE chat_messages SET deleted=1 WHERE id=?", (msg_id,))
    else:
        cur = await db.execute(
            "UPDATE chat_messages SET deleted=1 WHERE id=? AND user_id=?", (msg_id, user_id))
    await db.commit()
    return cur.rowcount > 0


async def chat_pin_message(msg_id: str, room_id: str) -> bool:
    """Pin a message. Returns False if it does not exist in that room."""
    db = await get_db()
    cur = await db.execute(
        "UPDATE chat_messages SET pinned_at=? WHERE id=? AND room_id=? AND deleted=0",
        (int(time.time() * 1000), msg_id, room_id))
    await db.commit()
    return cur.rowcount > 0


async def chat_unpin_message(msg_id: str, room_id: str) -> bool:
    db = await get_db()
    cur = await db.execute(
        "UPDATE chat_messages SET pinned_at=NULL WHERE id=? AND room_id=? AND pinned_at IS NOT NULL",
        (msg_id, room_id))
    await db.commit()
    return cur.rowcount > 0


async def chat_list_pinned(room_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT id, room_id, user_id, username, content, reply_to, edited_at, deleted, ts,"
        " gif_url, pinned_at FROM chat_messages"
        " WHERE room_id=? AND deleted=0 AND pinned_at IS NOT NULL ORDER BY pinned_at",
        (room_id,))
    return [dict(r) for r in rows]


async def chat_toggle_reaction(message_id: str, user_id: str, emoji: str) -> dict:
    db = await get_db()
    existing = await db.execute_fetchall(
        "SELECT 1 FROM chat_reactions WHERE message_id=? AND user_id=? AND emoji=?",
        (message_id, user_id, emoji))
    if existing:
        await db.execute(
            "DELETE FROM chat_reactions WHERE message_id=? AND user_id=? AND emoji=?",
            (message_id, user_id, emoji))
    else:
        await db.execute(
            "INSERT OR IGNORE INTO chat_reactions (message_id, user_id, emoji) VALUES (?,?,?)",
            (message_id, user_id, emoji))
    await db.commit()
    return await chat_get_reactions(message_id)


async def chat_mark_read(room_id: str, user_id: str) -> None:
    db = await get_db()
    ts = int(time.time() * 1000)
    await db.execute(
        "INSERT OR REPLACE INTO chat_room_members (room_id, user_id, last_read_ts) VALUES (?,?,?)",
        (room_id, user_id, ts))
    await db.commit()


async def chat_add_member(room_id: str, user_id: str) -> None:
    db = await get_db()
    await db.execute(
        "INSERT OR IGNORE INTO chat_room_members (room_id, user_id, last_read_ts) VALUES (?,?,0)",
        (room_id, user_id))
    await db.commit()


async def chat_insert_attachment(att_id: str, message_id: str, filename: str,
                                  mimetype: str, size: int, rel_path: str) -> dict:
    db = await get_db()
    await db.execute(
        "INSERT INTO chat_attachments (id, message_id, filename, mimetype, size, rel_path) VALUES (?,?,?,?,?,?)",
        (att_id, message_id, filename, mimetype, size, rel_path))
    await db.commit()
    return {"id": att_id, "filename": filename, "mimetype": mimetype, "size": size}


async def chat_get_attachment(att_id: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM chat_attachments WHERE id = ?", (att_id,))
    return dict(rows[0]) if rows else None


# ── Block / unblock ────────────────────────────────────────────────────────────

async def chat_block(blocker_id: str, blocked_id: str) -> None:
    db = await get_db()
    await db.execute(
        "INSERT OR IGNORE INTO chat_blocks (blocker_id, blocked_id, created_at) VALUES (?,?,?)",
        (blocker_id, blocked_id, int(time.time())))
    await db.commit()


async def chat_unblock(blocker_id: str, blocked_id: str) -> None:
    db = await get_db()
    await db.execute(
        "DELETE FROM chat_blocks WHERE blocker_id=? AND blocked_id=?",
        (blocker_id, blocked_id))
    await db.commit()


async def chat_is_blocked(user_a: str, user_b: str) -> bool:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT 1 FROM chat_blocks WHERE (blocker_id=? AND blocked_id=?) OR (blocker_id=? AND blocked_id=?)",
        (user_a, user_b, user_b, user_a))
    return bool(rows)


async def chat_get_blocked_usernames(user_id: str) -> list[str]:
    db = await get_db()
    rows = await db.execute_fetchall("""
        SELECT u.username FROM chat_blocks cb
        JOIN users u ON u.id = cb.blocked_id
        WHERE cb.blocker_id = ?
    """, (user_id,))
    return [r["username"] for r in rows]


# ── Delete / leave rooms ───────────────────────────────────────────────────────

async def chat_delete_room(room_id: str) -> list[str]:
    """Deletes a room entirely. Returns attachment rel_paths for file cleanup."""
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT rel_path FROM chat_attachments WHERE message_id IN "
        "(SELECT id FROM chat_messages WHERE room_id=?)", (room_id,))
    rel_paths = [r["rel_path"] for r in rows]
    msg_ids = await db.execute_fetchall(
        "SELECT id FROM chat_messages WHERE room_id=?", (room_id,))
    for m in msg_ids:
        await db.execute("DELETE FROM chat_reactions WHERE message_id=?", (m["id"],))
        await db.execute("DELETE FROM chat_attachments WHERE message_id=?", (m["id"],))
    await db.execute("DELETE FROM chat_messages WHERE room_id=?", (room_id,))
    await db.execute("DELETE FROM chat_room_members WHERE room_id=?", (room_id,))
    await db.execute("DELETE FROM chat_rooms WHERE id=?", (room_id,))
    await db.commit()
    return rel_paths


async def chat_leave_room(room_id: str, user_id: str) -> None:
    db = await get_db()
    await db.execute(
        "DELETE FROM chat_room_members WHERE room_id=? AND user_id=?",
        (room_id, user_id))
    await db.commit()


# ── Message expiry cleanup ─────────────────────────────────────────────────────

async def chat_purge_expired(cutoff_ms: int) -> list[str]:
    """Hard-deletes messages older than cutoff_ms. Returns attachment rel_paths."""
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT id FROM chat_messages WHERE ts < ? AND deleted = 0", (cutoff_ms,))
    if not rows:
        return []
    ids = [r["id"] for r in rows]
    placeholders = ",".join("?" * len(ids))
    att_rows = await db.execute_fetchall(
        f"SELECT rel_path FROM chat_attachments WHERE message_id IN ({placeholders})", ids)
    rel_paths = [r["rel_path"] for r in att_rows]
    await db.execute(f"DELETE FROM chat_reactions WHERE message_id IN ({placeholders})", ids)
    await db.execute(f"DELETE FROM chat_attachments WHERE message_id IN ({placeholders})", ids)
    await db.execute(f"DELETE FROM chat_messages WHERE id IN ({placeholders})", ids)
    await db.commit()
    return rel_paths


