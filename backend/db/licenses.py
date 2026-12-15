"""Database helpers: licenses."""


from ..database import get_db


# ── Licenses ──

async def create_license(license_id: str, key_hash: str, org: str, tier: str,
                         seats: int, expires_at: int, raw_payload: str,
                         user_id: str = None, template: str = "") -> dict:
    db = await get_db()
    await db.execute(
        "INSERT INTO licenses (id, key_hash, org, tier, template, seats, expires_at, raw_payload, user_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (license_id, key_hash, org, tier, template, seats, expires_at, raw_payload, user_id)
    )
    await db.commit()
    return {"id": license_id, "org": org, "tier": tier, "template": template, "expires_at": expires_at}


async def update_license_tier_template(license_id: str, tier: str, template: str):
    db = await get_db()
    await db.execute(
        "UPDATE licenses SET tier = ?, template = ? WHERE id = ?",
        (tier, template, license_id)
    )
    await db.commit()


async def get_license_by_keyhash(key_hash: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM licenses WHERE key_hash = ?", (key_hash,))
    return dict(rows[0]) if rows else None


async def get_license_by_id(license_id: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM licenses WHERE id = ?", (license_id,))
    return dict(rows[0]) if rows else None


async def get_license_for_user(user_id: str) -> dict | None:
    """Return the licence the user is actually on.

    Prefer users.license_id. Ordering by expires_at alone is unstable when two
    rows share an expiry, and an old revoked row could shadow the live one.
    """
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM licenses WHERE user_id = ? ORDER BY expires_at DESC", (user_id,)
    )
    if not rows:
        return None
    cur = await db.execute_fetchall("SELECT license_id FROM users WHERE id = ?", (user_id,))
    current_id = cur[0]["license_id"] if cur else None
    if current_id:
        for r in rows:
            if r["id"] == current_id:
                return dict(r)
    for r in rows:
        if not r["revoked"]:
            return dict(r)
    return dict(rows[0])


async def revoke_license(license_id: str):
    db = await get_db()
    await db.execute("UPDATE licenses SET revoked = 1 WHERE id = ?", (license_id,))
    await db.commit()


