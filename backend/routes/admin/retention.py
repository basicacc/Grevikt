"""Admin API — audit retention."""

from fastapi import Request
from fastapi.responses import JSONResponse

from ...audit import log_action
from ...state import (
    get_request_user_id,
)
from ._common import _require_role, router


@router.get("/audit-archives")
async def list_audit_archives(request: Request):
    await _require_role(request, "admin")
    from ...audit_retention import list_archives
    return list_archives()




@router.get("/audit-archives/{filename}/download")
async def download_audit_archive(filename: str, request: Request):
    await _require_role(request, "admin")
    from ...audit_retention import ARCHIVE_DIR
    path = ARCHIVE_DIR / filename
    if not path.exists() or not filename.startswith("audit_archive_") or not filename.endswith(".json"):
        return JSONResponse({"error": "Archive not found"}, 404)
    from fastapi.responses import FileResponse
    return FileResponse(str(path), filename=filename, media_type="application/json")




@router.delete("/audit-archives/{filename}")
async def delete_audit_archive(filename: str, request: Request):
    await _require_role(request, "admin")
    from ...audit_retention import delete_archive
    if not delete_archive(filename):
        return JSONResponse({"error": "Archive not found"}, 404)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "audit_archive_delete", {"filename": filename})
    return {"ok": True}




@router.post("/audit-archives/create")
async def archive_audit_now(request: Request):
    await _require_role(request, "admin")
    from ...audit_retention import create_archive_now
    result = await create_archive_now()
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "audit_archive_create", result)
    return {"ok": True, **result}




@router.post("/audit-retention/run")
async def run_audit_retention(request: Request):
    await _require_role(request, "admin")
    from ...audit_retention import cleanup_old_audit_entries
    pruned = await cleanup_old_audit_entries()
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "audit_retention_manual", {"pruned": pruned})
    return {"ok": True, "pruned": pruned}


# ── User Activity Heatmap ──
