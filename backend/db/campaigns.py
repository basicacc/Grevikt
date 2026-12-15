"""Database helpers: campaigns."""

import time

from ..database import get_db, new_id


# ── Campaigns ──

async def create_campaign(name: str, description: str, created_by: str) -> dict:
    db = await get_db()
    cid = new_id()
    import time
    now = int(time.time())
    await db.execute(
        "INSERT INTO campaigns (id, name, description, created_by, created_at) VALUES (?, ?, ?, ?, ?)",
        (cid, name, description, created_by, now))
    await db.execute(
        "INSERT INTO campaign_members (campaign_id, user_id, role) VALUES (?, ?, 'admin')",
        (cid, created_by))
    await db.commit()
    return {"id": cid, "name": name, "description": description,
            "created_by": created_by, "created_at": now, "status": "active"}


async def get_campaign(campaign_id: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM campaigns WHERE id = ?", (campaign_id,))
    return dict(rows[0]) if rows else None


async def list_campaigns_for_user(user_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT c.* FROM campaigns c "
        "JOIN campaign_members cm ON c.id = cm.campaign_id "
        "WHERE cm.user_id = ? ORDER BY c.created_at DESC", (user_id,))
    return [dict(r) for r in rows]


async def list_all_campaigns() -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM campaigns ORDER BY created_at DESC")
    return [dict(r) for r in rows]


async def update_campaign(campaign_id: str, **fields):
    db = await get_db()
    sets = ", ".join(f"{k} = ?" for k in fields)
    vals = list(fields.values()) + [campaign_id]
    await db.execute(f"UPDATE campaigns SET {sets} WHERE id = ?", vals)
    await db.commit()


async def delete_campaign(campaign_id: str):
    db = await get_db()
    await db.execute("DELETE FROM campaigns WHERE id = ?", (campaign_id,))
    await db.commit()


async def add_campaign_member(campaign_id: str, user_id: str, role: str = "operator"):
    db = await get_db()
    await db.execute(
        "INSERT OR REPLACE INTO campaign_members (campaign_id, user_id, role) VALUES (?, ?, ?)",
        (campaign_id, user_id, role))
    await db.commit()


async def remove_campaign_member(campaign_id: str, user_id: str):
    db = await get_db()
    await db.execute(
        "DELETE FROM campaign_members WHERE campaign_id = ? AND user_id = ?",
        (campaign_id, user_id))
    await db.commit()


async def get_campaign_members(campaign_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT cm.user_id, cm.role, u.username FROM campaign_members cm "
        "JOIN users u ON cm.user_id = u.id WHERE cm.campaign_id = ?", (campaign_id,))
    return [dict(r) for r in rows]


async def is_campaign_member(campaign_id: str, user_id: str) -> bool:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT 1 FROM campaign_members WHERE campaign_id = ? AND user_id = ?",
        (campaign_id, user_id))
    return len(rows) > 0


async def get_active_campaign(user_id: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT c.* FROM campaigns c "
        "JOIN users u ON u.active_campaign_id = c.id "
        "WHERE u.id = ?", (user_id,))
    return dict(rows[0]) if rows else None


async def set_active_campaign(user_id: str, campaign_id: str | None):
    db = await get_db()
    await db.execute("UPDATE users SET active_campaign_id = ? WHERE id = ?",
                     (campaign_id, user_id))
    await db.commit()


async def get_campaign_member_role(campaign_id: str, user_id: str) -> str | None:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT role FROM campaign_members WHERE campaign_id = ? AND user_id = ?",
        (campaign_id, user_id))
    return rows[0]["role"] if rows else None


