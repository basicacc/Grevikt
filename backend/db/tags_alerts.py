"""Database helpers: tags alerts."""

import time

from ..database import get_db, new_id


# ── User Tags ──

async def get_user_tags(user_id: str) -> list[str]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT tag FROM user_tags WHERE user_id = ? ORDER BY tag", (user_id,))
    return [r["tag"] for r in rows]


async def add_user_tag(user_id: str, tag: str) -> bool:
    import time as _time
    db = await get_db()
    try:
        await db.execute(
            "INSERT OR IGNORE INTO user_tags (user_id, tag, created_at) VALUES (?, ?, ?)",
            (user_id, tag, int(_time.time())))
        await db.commit()
        return True
    except Exception:
        return False


async def remove_user_tag(user_id: str, tag: str) -> bool:
    db = await get_db()
    await db.execute("DELETE FROM user_tags WHERE user_id = ? AND tag = ?", (user_id, tag))
    await db.commit()
    return True


async def get_users_by_tag(tag: str) -> list[str]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT user_id FROM user_tags WHERE tag = ?", (tag,))
    return [r["user_id"] for r in rows]


# ── Alert Rules ──

async def get_alert_rules(enabled_only: bool = False) -> list[dict]:
    db = await get_db()
    if enabled_only:
        rows = await db.execute_fetchall(
            "SELECT * FROM alert_rules WHERE enabled = 1 ORDER BY created_at DESC")
    else:
        rows = await db.execute_fetchall(
            "SELECT * FROM alert_rules ORDER BY created_at DESC")
    return [dict(r) for r in rows]


async def get_alert_rule(rule_id: str) -> dict | None:
    db = await get_db()
    row = await db.execute_fetchone("SELECT * FROM alert_rules WHERE id = ?", (rule_id,))
    return dict(row) if row else None


async def create_alert_rule(name: str, event_type: str, field: str = None,
                             operator: str = None, value: str = None,
                             webhook_id: str = None) -> dict:
    import time as _time
    db = await get_db()
    rid = new_id()
    ts = int(_time.time())
    await db.execute(
        "INSERT INTO alert_rules (id, name, event_type, field, operator, value, "
        "webhook_id, enabled, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)",
        (rid, name, event_type, field, operator, value, webhook_id, ts))
    await db.commit()
    return {"id": rid, "name": name, "event_type": event_type, "field": field,
            "operator": operator, "value": value, "webhook_id": webhook_id,
            "enabled": 1, "last_triggered": None, "created_at": ts}


async def update_alert_rule(rule_id: str, **fields) -> bool:
    db = await get_db()
    if not fields:
        return False
    sets = ", ".join(f"{k} = ?" for k in fields)
    vals = list(fields.values()) + [rule_id]
    await db.execute(f"UPDATE alert_rules SET {sets} WHERE id = ?", vals)
    await db.commit()
    return True


async def delete_alert_rule(rule_id: str) -> bool:
    db = await get_db()
    await db.execute("DELETE FROM alert_rules WHERE id = ?", (rule_id,))
    await db.commit()
    return True


# ── Alert Thresholds ──

async def get_alert_thresholds() -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM alert_thresholds ORDER BY created_at DESC")
    return [dict(r) for r in rows]

async def create_alert_threshold(label: str, metric: str, operator: str,
                                  value: float, duration_s: int = 0,
                                  webhook_id: str = None) -> dict:
    db = await get_db()
    tid = new_id()
    now = int(time.time())
    await db.execute(
        "INSERT INTO alert_thresholds (id, label, metric, operator, value, duration_s, webhook_id, enabled, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)",
        (tid, label, metric, operator, value, duration_s, webhook_id, now),
    )
    await db.commit()
    row = await db.execute_fetchone("SELECT * FROM alert_thresholds WHERE id = ?", (tid,))
    return dict(row)

async def update_alert_threshold(tid: str, **fields) -> bool:
    db = await get_db()
    allowed = {"label", "metric", "operator", "value", "duration_s", "webhook_id", "enabled"}
    sets = ", ".join(f"{k} = ?" for k in fields if k in allowed)
    vals = [v for k, v in fields.items() if k in allowed]
    if not sets:
        return False
    vals.append(tid)
    await db.execute(f"UPDATE alert_thresholds SET {sets} WHERE id = ?", vals)
    await db.commit()
    return True

async def delete_alert_threshold(tid: str) -> bool:
    db = await get_db()
    await db.execute("DELETE FROM alert_thresholds WHERE id = ?", (tid,))
    await db.commit()
    return True


