"""Database helpers: notifications."""

import json
import time

from ..database import get_db, new_id


# ── Admin Notifications ──

async def create_admin_notification(category: str, title: str,
                                     body: str = "", link: str = "") -> str:
    db = await get_db()
    nid = new_id()
    await db.execute(
        "INSERT INTO admin_notifications (id, category, title, body, link, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (nid, category, title, body, link, int(time.time())))
    await db.commit()
    return nid


async def get_admin_notifications(limit: int = 50, unread_only: bool = False) -> list[dict]:
    db = await get_db()
    where = "WHERE read = 0" if unread_only else ""
    rows = await db.execute_fetchall(
        f"SELECT * FROM admin_notifications {where} ORDER BY created_at DESC LIMIT ?",
        (limit,))
    return [dict(r) for r in rows]


async def get_admin_notification_count() -> int:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT COUNT(*) as cnt FROM admin_notifications WHERE read = 0")
    return rows[0]["cnt"] if rows else 0


async def mark_notification_read(notif_id: str):
    db = await get_db()
    await db.execute("UPDATE admin_notifications SET read = 1 WHERE id = ?", (notif_id,))
    await db.commit()


async def mark_all_notifications_read():
    db = await get_db()
    await db.execute("UPDATE admin_notifications SET read = 1 WHERE read = 0")
    await db.commit()


async def delete_old_notifications(days: int = 30):
    db = await get_db()
    cutoff = int(time.time()) - days * 86400
    await db.execute("DELETE FROM admin_notifications WHERE created_at < ?", (cutoff,))
    await db.commit()


# ── User Notifications ──

async def create_user_notification(user_id: str, category: str, title: str,
                                    body: str = "", link: str = "") -> str:
    db = await get_db()
    nid = new_id()
    await db.execute(
        "INSERT INTO user_notifications (id, user_id, category, title, body, link, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (nid, user_id, category, title, body, link, int(time.time())))
    await db.commit()
    return nid


async def get_user_notifications(user_id: str, limit: int = 50) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM user_notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
        (user_id, limit))
    return [dict(r) for r in rows]


async def get_user_notification_count(user_id: str) -> int:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT COUNT(*) as cnt FROM user_notifications WHERE user_id = ? AND read = 0",
        (user_id,))
    return rows[0]["cnt"] if rows else 0


async def mark_user_notification_read(user_id: str, notif_id: str):
    db = await get_db()
    await db.execute(
        "UPDATE user_notifications SET read = 1 WHERE id = ? AND user_id = ?",
        (notif_id, user_id))
    await db.commit()


async def mark_all_user_notifications_read(user_id: str):
    db = await get_db()
    await db.execute(
        "UPDATE user_notifications SET read = 1 WHERE user_id = ? AND read = 0",
        (user_id,))
    await db.commit()


# ── Notification Configs ──

async def get_notification_configs(user_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM notification_configs WHERE user_id = ? AND enabled = 1", (user_id,))
    return [dict(r) for r in rows]


async def upsert_notification_config(user_id: str, ntype: str, config_json: str):
    db = await get_db()
    existing = await db.execute_fetchall(
        "SELECT id FROM notification_configs WHERE user_id = ? AND type = ?", (user_id, ntype))
    if existing:
        await db.execute(
            "UPDATE notification_configs SET config_json = ?, enabled = 1 WHERE id = ?",
            (config_json, existing[0]["id"]))
    else:
        await db.execute(
            "INSERT INTO notification_configs (id, user_id, type, config_json, enabled) VALUES (?, ?, ?, ?, 1)",
            (new_id(), user_id, ntype, config_json))
    await db.commit()


async def delete_notification_config(user_id: str, ntype: str):
    db = await get_db()
    await db.execute("DELETE FROM notification_configs WHERE user_id = ? AND type = ?", (user_id, ntype))
    await db.commit()


async def get_all_telegram_chat_ids() -> set[str]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT config_json FROM notification_configs WHERE type = 'telegram' AND enabled = 1")
    result = set()
    for r in rows:
        try:
            conf = json.loads(r["config_json"]) if isinstance(r["config_json"], str) else r["config_json"]
            cid = conf.get("chat_id", "")
            if cid:
                result.add(str(cid))
        except Exception:
            pass
    return result


