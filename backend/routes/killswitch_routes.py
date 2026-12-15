"""Stop switch: refuse all commands, or the commands of one campaign."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from .. import killswitch
from ..audit import log_action
from ..state import get_request_user, has_role_level

router = APIRouter(prefix="/api/killswitch", tags=["killswitch"])


class SwitchBody(BaseModel):
    on: bool
    reason: str = ""


def _operator(request: Request) -> str:
    user = get_request_user(request) or {}
    return user.get("username") or user.get("email") or "unknown"


@router.get("")
async def get_switch(request: Request):
    if not has_role_level(request, "operator"):
        raise HTTPException(403)
    return killswitch.status()


@router.post("")
async def set_switch(body: SwitchBody, request: Request):
    """Turn the platform-wide switch on or off. Owner and admin only."""
    if not has_role_level(request, "admin"):
        raise HTTPException(403, "Only an admin or the owner can change the stop switch")
    state = killswitch.set_global(body.on, body.reason, _operator(request))
    await log_action(_operator(request), "killswitch_global",
                     {"on": body.on, "reason": body.reason})
    return state


@router.post("/campaign/{campaign_id}")
async def set_campaign_switch(campaign_id: str, body: SwitchBody, request: Request):
    if not has_role_level(request, "admin"):
        raise HTTPException(403, "Only an admin or the owner can change the stop switch")
    try:
        state = killswitch.set_campaign(campaign_id, body.on, body.reason, _operator(request))
    except ValueError as e:
        raise HTTPException(400, str(e))
    await log_action(_operator(request), "killswitch_campaign",
                     {"campaign_id": campaign_id, "on": body.on, "reason": body.reason})
    return state
