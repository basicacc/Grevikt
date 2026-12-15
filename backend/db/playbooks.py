"""Database helpers: playbooks."""

import time

from ..database import get_db, new_id


# ── Playbooks ──

async def create_playbook(name: str, description: str, trigger_type: str,
                           trigger_config: str, steps_json: str,
                           created_by: str = None) -> str:
    db = await get_db()
    pid = new_id()
    now = int(time.time())
    await db.execute(
        "INSERT INTO playbooks (id, name, description, trigger_type, trigger_config, steps_json, enabled, created_by, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, ?)",
        (pid, name, description, trigger_type, trigger_config, steps_json, created_by, now, now))
    await db.commit()
    return pid


async def get_playbooks(enabled_only: bool = False, user_id: str = None) -> list[dict]:
    db = await get_db()
    clauses = []
    params = []
    if enabled_only:
        clauses.append("enabled = 1")
    if user_id is not None:
        clauses.append("created_by = ?")
        params.append(user_id)
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    rows = await db.execute_fetchall(
        f"SELECT * FROM playbooks {where} ORDER BY created_at DESC", params)
    return [dict(r) for r in rows]


async def get_playbook(playbook_id: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM playbooks WHERE id = ?", (playbook_id,))
    return dict(rows[0]) if rows else None


async def update_playbook(playbook_id: str, name: str = None, description: str = None,
                           trigger_type: str = None, trigger_config: str = None,
                           steps_json: str = None, enabled: bool = None):
    db = await get_db()
    sets = ["updated_at = ?"]
    params = [int(time.time())]
    if name is not None:
        sets.append("name = ?"); params.append(name)
    if description is not None:
        sets.append("description = ?"); params.append(description)
    if trigger_type is not None:
        sets.append("trigger_type = ?"); params.append(trigger_type)
    if trigger_config is not None:
        sets.append("trigger_config = ?"); params.append(trigger_config)
    if steps_json is not None:
        sets.append("steps_json = ?"); params.append(steps_json)
    if enabled is not None:
        sets.append("enabled = ?"); params.append(1 if enabled else 0)
    params.append(playbook_id)
    await db.execute(
        f"UPDATE playbooks SET {', '.join(sets)} WHERE id = ?", params)
    await db.commit()


async def delete_playbook(playbook_id: str):
    db = await get_db()
    await db.execute("DELETE FROM playbooks WHERE id = ?", (playbook_id,))
    await db.commit()


async def get_playbooks_by_trigger(trigger_type: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM playbooks WHERE enabled = 1 AND trigger_type = ?",
        (trigger_type,))
    return [dict(r) for r in rows]


async def create_invite(code: str, tier: str = "basic", role: str = "user",
                        permissions_json: str = None, max_uses: int = 1,
                        expires_at: int = None, created_by: str = None,
                        template: str = "") -> dict:
    db = await get_db()
    iid = new_id()
    import time
    ts = int(time.time())
    await db.execute(
        "INSERT INTO invites (id, code, tier, template, role, permissions_json, max_uses, created_by, created_at, expires_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (iid, code, tier, template, role, permissions_json, max_uses, created_by, ts, expires_at))
    await db.commit()
    return {"id": iid, "code": code, "tier": tier, "template": template, "role": role,
            "max_uses": max_uses, "uses": 0, "created_at": ts,
            "expires_at": expires_at, "active": 1}


async def get_invite_by_code(code: str) -> dict | None:
    db = await get_db()
    row = await db.execute_fetchall("SELECT * FROM invites WHERE code = ?", (code,))
    return dict(row[0]) if row else None


async def get_all_invites() -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM invites ORDER BY created_at DESC")
    return [dict(r) for r in rows]


async def increment_invite_uses(invite_id: str):
    db = await get_db()
    await db.execute("UPDATE invites SET uses = uses + 1 WHERE id = ?", (invite_id,))
    await db.commit()


async def deactivate_invite(invite_id: str):
    db = await get_db()
    await db.execute("UPDATE invites SET active = 0 WHERE id = ?", (invite_id,))
    await db.commit()


async def delete_invite(invite_id: str):
    db = await get_db()
    await db.execute("DELETE FROM invites WHERE id = ?", (invite_id,))
    await db.commit()


async def create_announcement(message: str, ann_type: str = "info",
                              target: str = "all", created_by: str = None) -> dict:
    db = await get_db()
    aid = new_id()
    import time
    ts = int(time.time())
    await db.execute(
        "INSERT INTO announcements (id, message, ann_type, target, created_by, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (aid, message, ann_type, target, created_by, ts))
    await db.commit()
    return {"id": aid, "message": message, "ann_type": ann_type,
            "target": target, "created_by": created_by, "created_at": ts, "active": 1}


async def get_announcements(active_only: bool = False, exclude_user_id: str = None,
                            for_user_id: str = None) -> list[dict]:
    db = await get_db()
    if active_only:
        if exclude_user_id:
            rows = await db.execute_fetchall(
                "SELECT * FROM announcements WHERE active = 1 AND id NOT IN "
                "(SELECT ann_id FROM announcement_dismissals WHERE user_id = ?) "
                "ORDER BY created_at DESC", (exclude_user_id,))
        else:
            rows = await db.execute_fetchall(
                "SELECT * FROM announcements WHERE active = 1 ORDER BY created_at DESC")
    else:
        rows = await db.execute_fetchall(
            "SELECT * FROM announcements ORDER BY created_at DESC")
    result = [dict(r) for r in rows]
    if for_user_id:
        filtered = []
        for r in result:
            t = r.get("target", "all") or "all"
            if t.startswith("users:"):
                ids = set(t[6:].split(","))
                if for_user_id in ids:
                    filtered.append(r)
            else:
                filtered.append(r)
        return filtered
    return result


async def dismiss_announcement(ann_id: str) -> bool:
    db = await get_db()
    await db.execute("UPDATE announcements SET active = 0 WHERE id = ?", (ann_id,))
    await db.commit()
    return True


async def dismiss_announcement_for_user(user_id: str, ann_id: str):
    import time as _time
    db = await get_db()
    await db.execute(
        "INSERT OR IGNORE INTO announcement_dismissals (user_id, ann_id, dismissed_at) VALUES (?, ?, ?)",
        (user_id, ann_id, int(_time.time())))
    await db.commit()


