"""Admin API — database backup, restore, schedule, retention and destination."""

import asyncio
from fastapi import Request, File
from fastapi.responses import JSONResponse

from ...audit import log_action
from ...state import (
    get_request_user_id,
)
from ._common import _require_role, router


@router.get("/backups")
async def list_backups(request: Request):
    await _require_role(request, "admin")
    from ...db_backup import list_backups as _lb
    return _lb()




@router.post("/backups")
async def create_backup(request: Request):
    await _require_role(request, "admin")
    from ...db_backup import create_backup as _cb, BACKUP_DIR
    admin_id = get_request_user_id(request)
    result = await _cb("manual")
    await log_action(admin_id, "backup_create", {"filename": result["filename"]})
    from ...webhooks import notify_backup_created
    asyncio.ensure_future(notify_backup_created(filename=result["filename"], by=admin_id))
    from ...backup_remote import push_backup
    asyncio.ensure_future(push_backup(str(BACKUP_DIR / result["filename"])))
    return result




@router.post("/backups/full")
async def create_full_backup(request: Request):
    await _require_role(request, "admin")
    from ...db_backup import create_full_backup as _cfb, BACKUP_DIR
    admin_id = get_request_user_id(request)
    result = await _cfb("manual")
    await log_action(admin_id, "backup_full_create", {"filename": result["filename"]})
    from ...backup_remote import push_backup
    asyncio.ensure_future(push_backup(str(BACKUP_DIR / result["filename"])))
    return result




@router.get("/backups/{filename}/download")
async def download_backup(filename: str, request: Request):
    await _require_role(request, "admin")
    from ...db_backup import BACKUP_DIR
    path = BACKUP_DIR / filename
    if not path.exists() or not filename.startswith("grevikt_") or not filename.endswith(".zip"):
        return JSONResponse({"error": "Backup not found"}, 404)
    from fastapi.responses import FileResponse
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "backup_download", {"filename": filename})
    return FileResponse(str(path), filename=filename, media_type="application/zip")




@router.delete("/backups/{filename}")
async def delete_backup(filename: str, request: Request):
    await _require_role(request, "admin")
    from ...db_backup import delete_backup as _db
    if not _db(filename):
        return JSONResponse({"error": "Backup not found"}, 404)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "backup_delete", {"filename": filename})
    return {"ok": True}




@router.post("/backups/{filename}/verify")
async def verify_backup(filename: str, request: Request):
    await _require_role(request, "admin")
    import sqlite3 as _sqlite3
    import tempfile
    import zipfile
    from ...db_backup import BACKUP_DIR

    path = BACKUP_DIR / filename
    if not path.exists() or not filename.startswith("grevikt_") or not filename.endswith(".zip"):
        return JSONResponse({"error": "Backup not found"}, 404)

    def _do():
        with zipfile.ZipFile(str(path), "r") as zf:
            names = zf.namelist()
            db_name = next((n for n in names if n.endswith(".db")), None)
            if not db_name:
                return {"valid": False, "tables": 0, "msg": "No .db file found in archive"}
            with tempfile.TemporaryDirectory() as tmp:
                zf.extract(db_name, tmp)
                import os
                extracted = os.path.join(tmp, db_name)
                con = _sqlite3.connect(extracted)
                try:
                    cur = con.execute("PRAGMA integrity_check")
                    rows = [r[0] for r in cur.fetchall()]
                    ok = rows == ["ok"]
                    cur2 = con.execute(
                        "SELECT count(*) FROM sqlite_master WHERE type='table'"
                    )
                    tables = cur2.fetchone()[0]
                    if ok:
                        msg = f"Integrity check passed — {tables} tables"
                    else:
                        msg = "; ".join(rows[:5])
                    return {"valid": ok, "tables": tables, "msg": msg}
                finally:
                    con.close()

    try:
        result = await asyncio.to_thread(_do)
    except zipfile.BadZipFile:
        result = {"valid": False, "tables": 0, "msg": "Bad zip file — archive is corrupt"}
    except Exception as e:
        result = {"valid": False, "tables": 0, "msg": str(e)}

    return result




@router.post("/backups/restore/{filename}")
async def restore_backup(filename: str, request: Request):
    await _require_role(request, "owner")
    from ...db_backup import restore_backup as _rb
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "backup_restore_start", {"filename": filename})
    ok = await _rb(filename)
    if not ok:
        return JSONResponse({"error": "Restore failed — invalid or missing backup"}, 400)
    from ... import database
    database._db = None
    await database.init_db()
    is_full = filename.startswith("grevikt_full_")
    await log_action(admin_id, "backup_restore_complete", {"filename": filename, "full": is_full})
    msg = "Full restore complete (database + files). Reconnect recommended." if is_full else "Database restored. Reconnect recommended."
    return {"ok": True, "message": msg}




@router.post("/backups/upload")
async def upload_backup(request: Request):
    await _require_role(request, "admin")
    body = await request.body()
    if len(body) < 22 or body[:2] != b"PK":
        return JSONResponse({"error": "Invalid zip file"}, 400)
    if len(body) > 500 * 1024 * 1024:
        return JSONResponse({"error": "File too large (max 500MB)"}, 400)
    from ...db_backup import BACKUP_DIR
    import time as _t
    fname = f"grevikt_backup_{_t.strftime('%Y%m%d_%H%M%S')}_upload.zip"
    (BACKUP_DIR / fname).write_bytes(body)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "backup_upload", {"filename": fname, "size": len(body)})
    return {"ok": True, "filename": fname, "size": len(body)}


# ── Admin Notifications ──
