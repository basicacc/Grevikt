"""Database helpers: builds."""

import time

from ..database import get_db, new_id


# ── Builds ──

async def create_build(build_id: str, user_id: str, name: str,
                       config_json: str, build_token: str, transport_key_hex: str,
                       saas_privkey_pem: str = "",
                       server_sign_privkey_pem: str = "") -> dict:
    db = await get_db()
    import time
    # Auto-inherit the creator's active campaign
    user_rows = await db.execute_fetchall(
        "SELECT active_campaign_id FROM users WHERE id = ?", (user_id,))
    campaign_id = user_rows[0]["active_campaign_id"] if user_rows else None
    await db.execute(
        "INSERT OR REPLACE INTO builds (id, user_id, name, config_json, build_token, transport_key_hex, saas_privkey_pem, server_sign_privkey_pem, created_at, campaign_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (build_id, user_id, name, config_json, build_token, transport_key_hex, saas_privkey_pem, server_sign_privkey_pem, int(time.time()), campaign_id)
    )
    await db.commit()
    return {"id": build_id, "user_id": user_id, "name": name, "campaign_id": campaign_id}


async def get_builds_for_user(user_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM builds WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
    return [dict(r) for r in rows]


async def get_all_builds() -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM builds ORDER BY created_at DESC")
    return [dict(r) for r in rows]


async def get_builds_for_campaign(campaign_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM builds WHERE campaign_id = ? ORDER BY created_at DESC", (campaign_id,))
    return [dict(r) for r in rows]


async def get_build_by_id(build_id: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM builds WHERE id = ?", (build_id,))
    return dict(rows[0]) if rows else None


async def get_build_by_token(token: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM builds WHERE build_token = ?", (token,))
    return dict(rows[0]) if rows else None


async def upsert_build_checkin(build_id: str, ip: str) -> None:
    db = await get_db()
    now = int(__import__("time").time())
    await db.execute(
        """INSERT INTO build_checkins (build_id, last_seen, checkin_count, first_seen_ip)
           VALUES (?, ?, 1, ?)
           ON CONFLICT(build_id) DO UPDATE SET
             last_seen = excluded.last_seen,
             checkin_count = checkin_count + 1""",
        (build_id, now, ip),
    )
    await db.commit()


async def get_build_checkin(build_id: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM build_checkins WHERE build_id = ?", (build_id,))
    return dict(rows[0]) if rows else None


async def get_build_checkins_bulk(build_ids: list[str]) -> dict[str, dict]:
    if not build_ids:
        return {}
    db = await get_db()
    placeholders = ",".join("?" * len(build_ids))
    rows = await db.execute_fetchall(
        f"SELECT * FROM build_checkins WHERE build_id IN ({placeholders})", build_ids)
    return {r["build_id"]: dict(r) for r in rows}


async def get_build_policy_rules(enabled_only: bool = False) -> list[dict]:
    db = await get_db()
    q = "SELECT * FROM build_policy_rules"
    if enabled_only:
        q += " WHERE enabled = 1"
    q += " ORDER BY created_at ASC"
    rows = await db.execute_fetchall(q)
    return [dict(r) for r in rows]


async def create_build_policy_rule(name: str, condition_json: str, action: str,
                                    tiers_json: str, msg: str) -> dict:
    db = await get_db()
    rid = new_id()
    now = int(__import__("time").time())
    await db.execute(
        "INSERT INTO build_policy_rules (id, name, condition_json, action, tiers_json, msg, enabled, created_at) VALUES (?,?,?,?,?,?,1,?)",
        (rid, name, condition_json, action, tiers_json, msg, now))
    await db.commit()
    rows = await db.execute_fetchall("SELECT * FROM build_policy_rules WHERE id = ?", (rid,))
    return dict(rows[0])


async def update_build_policy_rule(rule_id: str, **fields) -> None:
    db = await get_db()
    allowed = {"name", "condition_json", "action", "tiers_json", "msg", "enabled"}
    pairs = [(k, v) for k, v in fields.items() if k in allowed]
    if not pairs:
        return
    set_clause = ", ".join(f"{k} = ?" for k, _ in pairs)
    values = [v for _, v in pairs] + [rule_id]
    await db.execute(f"UPDATE build_policy_rules SET {set_clause} WHERE id = ?", values)
    await db.commit()


async def delete_build_policy_rule(rule_id: str) -> None:
    db = await get_db()
    await db.execute("DELETE FROM build_policy_rules WHERE id = ?", (rule_id,))
    await db.commit()


async def delete_build(build_id: str):
    db = await get_db()
    await db.execute("UPDATE sessions SET build_id = NULL WHERE build_id = ?", (build_id,))
    await db.execute("DELETE FROM builds WHERE id = ?", (build_id,))
    await db.commit()


async def revoke_build_token(build_id: str) -> str | None:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT build_token FROM builds WHERE id = ?", (build_id,))
    if not rows:
        return None
    token = rows[0]["build_token"]
    await db.execute("UPDATE builds SET build_token = NULL WHERE id = ?", (build_id,))
    await db.commit()
    return token


async def get_user_for_build_token(token: str) -> str | None:
    build = await get_build_by_token(token)
    return build["user_id"] if build else None


