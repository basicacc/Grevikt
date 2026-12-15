from fastapi import APIRouter, HTTPException, Request

from ..state import get_request_user_id, is_admin
from .. import database as db
router = APIRouter(prefix="/api/loot", tags=["loot"])


@router.get("")
async def list_loot(request: Request, type: str = None, session_id: str = None,
                    campaign_id: str = None, limit: int = 100, offset: int = 0):
    user_id = get_request_user_id(request)
    filter_uid = None if is_admin(request) else user_id
    return await db.get_loot(limit=limit, offset=offset, loot_type=type,
                             session_id=session_id, campaign_id=campaign_id,
                             user_id=filter_uid)


@router.get("/credentials/search")
async def search_creds(request: Request, username: str = None, domain: str = None,
                       campaign_id: str = None, limit: int = 100):
    user_id = get_request_user_id(request)
    filter_uid = None if is_admin(request) else user_id
    return await db.search_credentials(username=username, domain=domain,
                                       campaign_id=campaign_id, limit=limit,
                                       user_id=filter_uid)


@router.get("/{loot_id}")
async def get_loot_item(loot_id: str, request: Request):
    item = await db.get_loot_by_id(loot_id)
    if not item:
        raise HTTPException(404, "Loot not found")
    if not is_admin(request):
        uid = get_request_user_id(request)
        if item.get("user_id") != uid:
            raise HTTPException(404, "Loot not found")
    return item
