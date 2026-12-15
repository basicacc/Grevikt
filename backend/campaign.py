from backend.database import get_campaign_members


async def get_user_role(campaign_id: str, user_id: str) -> str | None:
    members = await get_campaign_members(campaign_id)
    for m in members:
        if m["user_id"] == user_id:
            return m["role"]
    return None


async def require_role(campaign_id: str, user_id: str, min_role: str = "operator") -> bool:
    role = await get_user_role(campaign_id, user_id)
    if role is None:
        return False
    hierarchy = {"readonly": 0, "operator": 1, "admin": 2}
    return hierarchy.get(role, -1) >= hierarchy.get(min_role, 99)


async def assign_session_campaign(session_id: str, campaign_id: str):
    from backend.database import get_db
    db = await get_db()
    await db.execute("UPDATE sessions SET campaign_id = ? WHERE session_id = ?",
                     (campaign_id, session_id))
    await db.commit()


async def assign_build_campaign(build_id: str, campaign_id: str):
    from backend.database import get_db
    db = await get_db()
    await db.execute("UPDATE builds SET campaign_id = ? WHERE id = ?",
                     (campaign_id, build_id))
    await db.commit()
