from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from typing import Optional

from ..state import get_request_user_id, is_admin
from .. import database as db
from ..campaign import require_role, assign_session_campaign, assign_build_campaign
from ..audit import log_action

router = APIRouter(prefix="/api/campaigns", tags=["campaigns"])


class CampaignCreate(BaseModel):
    name: str
    description: str = ""


class MemberUpdate(BaseModel):
    user_id: str
    role: str = "operator"


@router.get("")
async def list_campaigns(request: Request):
    user_id = get_request_user_id(request)
    if is_admin(request):
        return await db.list_all_campaigns()
    return await db.list_campaigns_for_user(user_id)


@router.post("")
async def create_campaign(body: CampaignCreate, request: Request):
    user_id = get_request_user_id(request)
    campaign = await db.create_campaign(body.name, body.description, user_id)
    await log_action(user_id, "campaign_create", {"campaign_id": campaign["id"], "name": body.name})
    return campaign


# ── Active campaign — must be before /{campaign_id} to avoid route shadowing ──

class SetActiveCampaign(BaseModel):
    campaign_id: Optional[str] = None


@router.get("/active")
async def get_active_campaign(request: Request):
    user_id = get_request_user_id(request)
    campaign = await db.get_active_campaign(user_id)
    if not campaign:
        return {"campaign": None}
    my_role = await db.get_campaign_member_role(campaign["id"], user_id)
    return {"campaign": {**campaign, "my_role": my_role}}


@router.put("/active")
async def set_active_campaign(body: SetActiveCampaign, request: Request):
    user_id = get_request_user_id(request)
    if body.campaign_id:
        campaign = await db.get_campaign(body.campaign_id)
        if not campaign:
            raise HTTPException(404, "Campaign not found")
        if not is_admin(request) and not await db.is_campaign_member(body.campaign_id, user_id):
            raise HTTPException(403, "Not a member of this campaign")
    await db.set_active_campaign(user_id, body.campaign_id)
    return {"ok": True, "campaign_id": body.campaign_id}


@router.get("/{campaign_id}")
async def get_campaign(campaign_id: str, request: Request):
    user_id = get_request_user_id(request)
    campaign = await db.get_campaign(campaign_id)
    if not campaign:
        raise HTTPException(404, "Campaign not found")
    if not is_admin(request) and not await db.is_campaign_member(campaign_id, user_id):
        raise HTTPException(404, "Campaign not found")
    return campaign


@router.put("/{campaign_id}")
async def update_campaign(campaign_id: str, body: CampaignCreate, request: Request):
    user_id = get_request_user_id(request)
    if not is_admin(request) and not await require_role(campaign_id, user_id, "admin"):
        raise HTTPException(403, "Insufficient permissions")
    await db.update_campaign(campaign_id, name=body.name, description=body.description)
    await log_action(user_id, "campaign_update", {"campaign_id": campaign_id})
    return {"ok": True}


@router.delete("/{campaign_id}")
async def delete_campaign(campaign_id: str, request: Request):
    user_id = get_request_user_id(request)
    if not is_admin(request) and not await require_role(campaign_id, user_id, "admin"):
        raise HTTPException(403, "Insufficient permissions")
    await db.delete_campaign(campaign_id)
    await log_action(user_id, "campaign_delete", {"campaign_id": campaign_id})
    return {"ok": True}


@router.get("/{campaign_id}/members")
async def list_members(campaign_id: str, request: Request):
    user_id = get_request_user_id(request)
    if not is_admin(request) and not await db.is_campaign_member(campaign_id, user_id):
        raise HTTPException(404, "Campaign not found")
    return await db.get_campaign_members(campaign_id)


@router.post("/{campaign_id}/members")
async def add_member(campaign_id: str, body: MemberUpdate, request: Request):
    user_id = get_request_user_id(request)
    if not is_admin(request) and not await require_role(campaign_id, user_id, "admin"):
        raise HTTPException(403, "Insufficient permissions")
    await db.add_campaign_member(campaign_id, body.user_id, body.role)
    await log_action(user_id, "campaign_member_add",
                     {"campaign_id": campaign_id, "target_user": body.user_id, "role": body.role})
    return {"ok": True}


@router.delete("/{campaign_id}/members/{target_user_id}")
async def remove_member(campaign_id: str, target_user_id: str, request: Request):
    user_id = get_request_user_id(request)
    if not is_admin(request) and not await require_role(campaign_id, user_id, "admin"):
        raise HTTPException(403, "Insufficient permissions")
    await db.remove_campaign_member(campaign_id, target_user_id)
    await log_action(user_id, "campaign_member_remove",
                     {"campaign_id": campaign_id, "target_user": target_user_id})
    return {"ok": True}


@router.post("/{campaign_id}/assign_session/{session_id}")
async def assign_session(campaign_id: str, session_id: str, request: Request):
    user_id = get_request_user_id(request)
    if not is_admin(request) and not await require_role(campaign_id, user_id, "operator"):
        raise HTTPException(403, "Insufficient permissions")
    await assign_session_campaign(session_id, campaign_id)
    await log_action(user_id, "session_assign_campaign",
                     {"campaign_id": campaign_id, "session_id": session_id})
    return {"ok": True}


@router.post("/{campaign_id}/assign_build/{build_id}")
async def assign_build(campaign_id: str, build_id: str, request: Request):
    user_id = get_request_user_id(request)
    if not is_admin(request) and not await require_role(campaign_id, user_id, "operator"):
        raise HTTPException(403, "Insufficient permissions")
    await assign_build_campaign(build_id, campaign_id)
    await log_action(user_id, "build_assign_campaign",
                     {"campaign_id": campaign_id, "build_id": build_id})
    return {"ok": True}


@router.get("/{campaign_id}/my_role")
async def get_my_role(campaign_id: str, request: Request):
    user_id = get_request_user_id(request)
    if is_admin(request):
        return {"role": "admin", "is_admin": True}
    role = await db.get_campaign_member_role(campaign_id, user_id)
    if role is None:
        raise HTTPException(404, "Not a member")
    return {"role": role, "is_admin": False}


@router.get("/{campaign_id}/stats")
async def get_campaign_stats(campaign_id: str, request: Request):
    user_id = get_request_user_id(request)
    if not is_admin(request) and not await db.is_campaign_member(campaign_id, user_id):
        raise HTTPException(404, "Campaign not found")
    conn = await db.get_db()
    sessions_row = await conn.execute_fetchall(
        "SELECT COUNT(*) as cnt FROM sessions WHERE campaign_id = ?", (campaign_id,))
    builds_row = await conn.execute_fetchall(
        "SELECT COUNT(*) as cnt FROM builds WHERE campaign_id = ?", (campaign_id,))
    members_row = await conn.execute_fetchall(
        "SELECT COUNT(*) as cnt FROM campaign_members WHERE campaign_id = ?", (campaign_id,))
    loot_row = await conn.execute_fetchall(
        "SELECT COUNT(*) as cnt FROM loot WHERE campaign_id = ?", (campaign_id,))
    return {
        "sessions": sessions_row[0]["cnt"] if sessions_row else 0,
        "builds":   builds_row[0]["cnt"]   if builds_row   else 0,
        "members":  members_row[0]["cnt"]  if members_row  else 0,
        "loot":     loot_row[0]["cnt"]     if loot_row     else 0,
    }
