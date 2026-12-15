from fastapi import APIRouter, Request
from .. import database as db
from ..state import has_role_level

router = APIRouter(prefix="/api/events", tags=["events"])


@router.get("")
async def list_live_events(
    request: Request,
    limit: int = 200,
    after: int = 0,
    before: int = 0,
    session: str = None,
    type: str = None,
):
    if not has_role_level(request, "operator"):
        from fastapi import HTTPException
        raise HTTPException(status_code=403)
    limit = min(limit, 1000)
    events = await db.get_live_events(
        limit=limit, after=after, before=before,
        session_id=session, event_type=type,
    )
    return list(reversed(events))


@router.delete("")
async def purge_live_events(request: Request, before: int = 0):
    if not has_role_level(request, "admin"):
        from fastapi import HTTPException
        raise HTTPException(status_code=403)
    if before > 0:
        await db.delete_old_live_events(before)
    return {"ok": True}
