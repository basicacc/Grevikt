"""Database helpers: groups."""

import json
import time

from ..database import get_db, new_id


# ── User Groups ──

async def create_group(name: str, description: str = "",
                       permissions: dict = None, created_by: str = None) -> dict:
    db = await get_db()
    gid = new_id()
    now = int(time.time())
    pj = json.dumps(permissions or {})
    await db.execute(
        "INSERT INTO user_groups (id, name, description, permissions_json, created_by, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (gid, name, description, pj, created_by, now))
    await db.commit()
    return {"id": gid, "name": name, "description": description,
            "permissions": permissions or {}, "created_at": now}


async def get_groups() -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM user_groups ORDER BY name")
    result = []
    for r in rows:
        g = dict(r)
        g["permissions"] = json.loads(g["permissions_json"]) if g.get("permissions_json") else {}
        members = await db.execute_fetchall(
            "SELECT m.user_id, u.username FROM user_group_members m "
            "JOIN users u ON m.user_id = u.id WHERE m.group_id = ?", (g["id"],))
        g["members"] = [dict(m) for m in members]
        result.append(g)
    return result


async def get_group(group_id: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM user_groups WHERE id = ?", (group_id,))
    if not rows:
        return None
    g = dict(rows[0])
    g["permissions"] = json.loads(g["permissions_json"]) if g.get("permissions_json") else {}
    members = await db.execute_fetchall(
        "SELECT m.user_id, u.username FROM user_group_members m "
        "JOIN users u ON m.user_id = u.id WHERE m.group_id = ?", (group_id,))
    g["members"] = [dict(m) for m in members]
    return g


async def update_group(group_id: str, name: str = None,
                       description: str = None, permissions: dict = None):
    db = await get_db()
    sets, vals = [], []
    if name is not None:
        sets.append("name = ?"); vals.append(name)
    if description is not None:
        sets.append("description = ?"); vals.append(description)
    if permissions is not None:
        sets.append("permissions_json = ?"); vals.append(json.dumps(permissions))
    if not sets:
        return
    vals.append(group_id)
    await db.execute(f"UPDATE user_groups SET {', '.join(sets)} WHERE id = ?", vals)
    await db.commit()


async def delete_group(group_id: str):
    db = await get_db()
    await db.execute("DELETE FROM user_group_members WHERE group_id = ?", (group_id,))
    await db.execute("DELETE FROM user_groups WHERE id = ?", (group_id,))
    await db.commit()


async def add_group_member(group_id: str, user_id: str, added_by: str = None):
    db = await get_db()
    now = int(time.time())
    await db.execute(
        "INSERT OR IGNORE INTO user_group_members (group_id, user_id, added_by, added_at) "
        "VALUES (?, ?, ?, ?)", (group_id, user_id, added_by, now))
    await db.commit()


async def remove_group_member(group_id: str, user_id: str):
    db = await get_db()
    await db.execute(
        "DELETE FROM user_group_members WHERE group_id = ? AND user_id = ?",
        (group_id, user_id))
    await db.commit()


async def get_user_groups(user_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT g.* FROM user_groups g "
        "JOIN user_group_members m ON g.id = m.group_id "
        "WHERE m.user_id = ?", (user_id,))
    result = []
    for r in rows:
        g = dict(r)
        g["permissions"] = json.loads(g["permissions_json"]) if g.get("permissions_json") else {}
        result.append(g)
    return result


# ── IP Rules ──

async def get_ip_rules() -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM ip_rules ORDER BY created_at DESC")
    return [dict(r) for r in rows]


async def get_ip_rules_by_type(rule_type: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM ip_rules WHERE rule_type = ?", (rule_type,))
    return [dict(r) for r in rows]


async def create_ip_rule(rule_type: str, scope: str, ip_pattern: str,
                          user_id: str = None, note: str = "",
                          created_by: str = None) -> str:
    db = await get_db()
    rid = new_id()
    now = int(time.time())
    await db.execute(
        "INSERT INTO ip_rules (id, rule_type, scope, ip_pattern, user_id, note, created_by, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (rid, rule_type, scope, ip_pattern, user_id, note, created_by, now))
    await db.commit()
    return rid


async def delete_ip_rule(rule_id: str):
    db = await get_db()
    await db.execute("DELETE FROM ip_rules WHERE id = ?", (rule_id,))
    await db.commit()


async def get_user_ip_rules(user_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM ip_rules WHERE (scope = 'global') OR (scope = 'user' AND user_id = ?)",
        (user_id,))
    return [dict(r) for r in rows]


