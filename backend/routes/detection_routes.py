"""AV/EDR detection rate reporting and stats."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from .. import database as db
from ..state import get_request_user_id, has_role_level

router = APIRouter(prefix="/api/detections", tags=["detections"])


class DetectionReport(BaseModel):
    build_id:    str
    edr_name:    str
    detected:    bool
    edr_version: str | None = None
    os_version:  str | None = None


@router.post("/report")
async def report_detection(body: DetectionReport, request: Request):
    if not has_role_level(request, "operator"):
        raise HTTPException(403)
    if not body.build_id or not body.edr_name:
        raise HTTPException(400, "build_id and edr_name required")
    user_id = get_request_user_id(request)
    eid = await db.insert_detection_event(
        build_id=body.build_id,
        user_id=user_id,
        edr_name=body.edr_name,
        detected=body.detected,
        edr_version=body.edr_version,
        os_version=body.os_version,
    )
    return {"ok": True, "id": eid}


@router.get("/stats")
async def detection_stats(request: Request, edr_name: str = None,
                           target_os: str = None, days: int = 90):
    if not has_role_level(request, "operator"):
        raise HTTPException(403)
    return await db.get_detection_stats(edr_name=edr_name, target_os=target_os, days=days)
