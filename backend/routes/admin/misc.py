"""Admin API — uncategorised admin endpoints."""

import json, secrets, time
from fastapi import HTTPException, Request

from ... import database as db
from ...audit import log_action
from ...server_config import get_config, update_config_keys
from ...state import (
    get_request_user_id,
)
from ...http_utils import request_json
from ._common import _require_admin, router



# ── Backup schedule ─────────────────────────────────────────────────────────



@router.get("/backup-schedule")
async def get_backup_schedule(request: Request):
    await _require_admin(request)
    from ...server_config import get_config
    from ...backup_scheduler import next_cron_ts
    cfg = await get_config()
    cron = cfg.get("backup_schedule_cron", "0 3 * * *")
    next_run = None
    if cfg.get("backup_schedule_enabled"):
        try:
            next_run = next_cron_ts(cron)
        except Exception:
            pass
    return {
        "enabled":   cfg.get("backup_schedule_enabled", False),
        "cron":      cron,
        "type":      cfg.get("backup_schedule_type", "db"),
        "last_run":  cfg.get("backup_schedule_last_run", 0) or 0,
        "next_run":  next_run,
    }




@router.post("/backup-schedule")
async def set_backup_schedule(request: Request):
    await _require_admin(request)
    body = await request_json(request)
    from ...server_config import update_config_keys
    from ...backup_scheduler import next_cron_ts
    updates = {}
    if "enabled" in body:
        updates["backup_schedule_enabled"] = bool(body["enabled"])
    if "cron" in body:
        cron = str(body["cron"]).strip()
        # validate by computing next run
        try:
            next_cron_ts(cron)
        except Exception:
            raise HTTPException(400, "Invalid cron expression")
        updates["backup_schedule_cron"] = cron
    if "type" in body:
        btype = str(body["type"])
        if btype not in ("db", "full"):
            raise HTTPException(400, "type must be 'db' or 'full'")
        updates["backup_schedule_type"] = btype
    if not updates:
        raise HTTPException(400, "No fields to update")
    await update_config_keys(**updates)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "backup_schedule_update", updates)
    return {"ok": True, **updates}


# ── Backup retention ─────────────────────────────────────────────────────────



@router.get("/backup-retention")
async def get_backup_retention(request: Request):
    await _require_admin(request)
    cfg = await get_config()
    return {
        "keep_count":    int(cfg.get("backup_keep_count", 30)),
        "max_age_days":  int(cfg.get("backup_max_age_days", 0)),
    }




@router.post("/backup-retention")
async def set_backup_retention(request: Request):
    await _require_admin(request)
    body = await request_json(request)
    updates = {}
    if "keep_count" in body:
        v = int(body["keep_count"])
        if v < 1:
            raise HTTPException(400, "keep_count must be >= 1")
        updates["backup_keep_count"] = v
    if "max_age_days" in body:
        v = int(body["max_age_days"])
        if v < 0:
            raise HTTPException(400, "max_age_days must be >= 0")
        updates["backup_max_age_days"] = v
    await update_config_keys(**updates)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "backup_retention_update", updates)
    return {"ok": True, **updates}




@router.post("/backup-retention/run")
async def run_backup_retention(request: Request):
    await _require_admin(request)
    cfg = await get_config()
    keep_count   = int(cfg.get("backup_keep_count", 30))
    max_age_days = int(cfg.get("backup_max_age_days", 0))
    from ...db_backup import apply_retention_policy
    result = await apply_retention_policy(keep_count, max_age_days)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "backup_retention_run", result)
    return {"ok": True, **result}


# ── Remote backup destination ────────────────────────────────────────────────



@router.get("/backup-remote")
async def get_backup_remote(request: Request):
    await _require_admin(request)
    from ...backup_remote import get_config
    return await get_config()




@router.post("/backup-remote")
async def set_backup_remote(request: Request):
    await _require_admin(request)
    body = await request_json(request)
    from ...backup_remote import save_config
    # Validate type
    btype = body.get("type", "none")
    if btype not in ("none", "s3", "b2", "sftp"):
        raise HTTPException(400, "type must be none, s3, b2, or sftp")
    await save_config(body)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "backup_remote_update", {"type": btype})
    from ...backup_remote import get_config
    return {"ok": True, **(await get_config())}




@router.post("/backup-remote/test")
async def test_backup_remote(request: Request):
    await _require_admin(request)
    from ...backup_remote import test_connection
    result = await test_connection()
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "backup_remote_test", {"ok": result["ok"]})
    return result


# ── Alert thresholds ────────────────────────────────────────────────────────



@router.get("/alert-thresholds")
async def get_alert_thresholds(request: Request):
    await _require_admin(request)
    rows = await db.get_alert_thresholds()
    from ...threshold_evaluator import get_runtime_states
    rt = get_runtime_states()
    for r in rows:
        state = rt.get(r["id"], {})
        r["state"] = state.get("state", "ok")
        r["firing_since"] = state.get("firing_since")
    return rows




@router.post("/alert-thresholds")
async def create_alert_threshold(request: Request):
    await _require_admin(request)
    body = await request_json(request)
    label = (body.get("label") or "").strip()
    metric = body.get("metric", "cpu")
    operator = body.get("operator", "gt")
    value = float(body.get("value", 80))
    duration_s = int(body.get("duration_s", 0))
    webhook_id = body.get("webhook_id") or None
    if not label:
        raise HTTPException(400, "label required")
    if metric not in {"cpu", "mem_pct", "disk_r", "disk_w", "net_r", "net_s", "db_size_mb", "req_rate"}:
        raise HTTPException(400, "unknown metric")
    if operator not in ("gt", "lt"):
        raise HTTPException(400, "operator must be gt or lt")
    row = await db.create_alert_threshold(label, metric, operator, value, duration_s, webhook_id)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "alert_threshold_create", {"label": label, "metric": metric})
    return row




@router.patch("/alert-thresholds/{tid}")
async def update_alert_threshold(tid: str, request: Request):
    await _require_admin(request)
    body = await request_json(request)
    fields = {k: v for k, v in body.items()
              if k in {"label", "metric", "operator", "value", "duration_s", "webhook_id", "enabled"}}
    await db.update_alert_threshold(tid, **fields)
    from ...threshold_evaluator import clear_runtime
    if "enabled" in fields and not fields["enabled"]:
        clear_runtime(tid)
    return {"ok": True}




@router.delete("/alert-thresholds/{tid}")
async def delete_alert_threshold(tid: str, request: Request):
    await _require_admin(request)
    from ...threshold_evaluator import clear_runtime
    clear_runtime(tid)
    await db.delete_alert_threshold(tid)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "alert_threshold_delete", {"id": tid})
    return {"ok": True}


# ── Server log capture ──────────────────────────────────────────────────────



@router.get("/logs")
async def admin_get_logs(request: Request, limit: int = 100, level: str = "warning"):
    await _require_admin(request)
    from ... import log_capture
    return log_capture.get_logs(limit=min(limit, 500), level=level)




@router.post("/logs/clear")
async def admin_clear_logs(request: Request):
    await _require_admin(request)
    from ... import log_capture
    n = log_capture.clear_logs()
    admin_id = getattr(request.state, "user_id", None)
    await log_action(admin_id, "admin_logs_clear", {"cleared": n})
    return {"cleared": n}


# Admin notification routes live in the block above (search "Admin Notifications").
# They were defined twice with the same paths; the later copy was shadowed by the
# earlier one and never ran, so it was removed to keep one behaviour.




# ── Exfil Archives ─────────────────────────────────────────────────────────────



@router.get("/exfil/archives")
async def admin_list_exfil_archives(request: Request, limit: int = 200):
    await _require_admin(request)
    archives = await db.get_exfil_archives(user_id=None, limit=limit)
    return archives




@router.post("/exfil/archive-user/{user_id}")
async def admin_archive_user_exfil(user_id: str, request: Request):
    await _require_admin(request)
    from ...exfil_archiver import archive_user_exfil
    import asyncio
    admin_id = getattr(request.state, "user_id", None)
    await log_action(admin_id, "exfil_archive_triggered", {"target_user": user_id})
    asyncio.create_task(archive_user_exfil(user_id, triggered_by=f"admin:{admin_id}"))
    return {"ok": True, "message": "Archive started"}


_archive_tickets: dict[str, tuple[str, float]] = {}




@router.get("/archive/ticket/{archive_id}")
async def admin_archive_ticket(archive_id: str, request: Request):
    """Issue a short-lived one-time download ticket so the browser can stream directly."""
    await _require_admin(request)
    archive = await db.get_exfil_archive_by_id(archive_id)
    if not archive:
        raise HTTPException(404, "Archive not found")
    # Prune expired tickets
    now = time.time()
    expired = [k for k, v in _archive_tickets.items() if v[1] < now]
    for k in expired:
        _archive_tickets.pop(k, None)
    ticket = secrets.token_hex(24)
    _archive_tickets[ticket] = (archive_id, now + 300)
    return {"ticket": ticket}




@router.get("/archive/dl/{ticket}")
async def admin_archive_dl(ticket: str):
    """Redeem a one-time archive download ticket — no JWT needed, ticket IS the credential."""
    now = time.time()
    entry = _archive_tickets.pop(ticket, None)
    if not entry:
        raise HTTPException(404, "Invalid or expired download link")
    archive_id, expiry = entry
    if now > expiry:
        raise HTTPException(410, "Download link expired")
    archive = await db.get_exfil_archive_by_id(archive_id)
    if not archive:
        raise HTTPException(404, "Archive not found")
    from pathlib import Path as _Path
    from fastapi.responses import FileResponse as _FR
    local_path = _Path(archive["r2_key"])
    if not local_path.exists() or not local_path.is_file():
        raise HTTPException(404, "Archive file not found on disk")
    username = archive.get("username", archive["user_id"][:8])
    filename = f"exfil_{username}_{archive['created_at']}.zip"
    return _FR(local_path, filename=filename,
               headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/exfil-retention")
async def get_exfil_retention(request: Request):
    """How long exfil rows and files are kept. 0 keeps everything."""
    await _require_admin(request)
    from ...server_config import get_config
    cfg = await get_config()
    return {"retention_days": int(cfg.get("exfil_retention_days", 0) or 0)}


@router.put("/exfil-retention")
async def set_exfil_retention(request: Request):
    await _require_admin(request)
    body = await request_json(request)
    try:
        days = int(body.get("retention_days", 0))
    except (TypeError, ValueError):
        raise HTTPException(400, "retention_days must be a whole number")
    if days < 0:
        raise HTTPException(400, "retention_days must be 0 or more")
    from ...server_config import update_config_keys
    await update_config_keys(exfil_retention_days=days)
    await log_action(get_request_user_id(request), "admin_exfil_retention_set",
                     {"retention_days": days})
    return {"ok": True, "retention_days": days}


@router.post("/exfil-retention/run")
async def run_exfil_retention(request: Request):
    """Run the retention job now with the stored setting."""
    await _require_admin(request)
    from ...exfil_retention import cleanup_old_exfil, empty_session_dirs
    from ...state import get_exfil_dir
    report = await cleanup_old_exfil()
    if report.get("enabled"):
        report["empty_dirs"] = empty_session_dirs(get_exfil_dir())
    await log_action(get_request_user_id(request), "admin_exfil_retention_run", report)
    return {"ok": True, **report}


@router.post("/exfil/prune")
async def admin_prune_missing_exfil(request: Request):
    """Remove exfil events whose file is gone from disk (DB rows and memory).

    Only rows this panel stored are considered: a spoke event's file lives on the
    remote node, so its absence here says nothing about it. The exfil table can
    hold tens of thousands of rows, so the check is a cached stat() per distinct
    path and the deletes go out as one batch after the cursor is closed.
    """
    await _require_admin(request)
    from ...state import exfil_events, get_exfil_dir
    base = get_exfil_dir().resolve()

    cache: dict[str, bool] = {}

    def is_missing(rel_path: str) -> bool:
        if not rel_path:
            return False
        if rel_path in cache:
            return cache[rel_path]
        missing = False
        try:
            path = (base / rel_path).resolve()
            path.relative_to(base)          # never check outside the exfil dir
            missing = not path.is_file()
        except (OSError, RuntimeError, ValueError):
            missing = False
        cache[rel_path] = missing
        return missing

    conn = await db.get_db()
    rows = await conn.execute_fetchall(
        "SELECT id, data_json FROM live_events WHERE type = 'exfil'"
    )
    doomed = []
    for r in rows:
        try:
            payload = json.loads(r["data_json"] or "{}")
        except Exception:
            payload = {}
        if payload.get("spoke_id"):
            continue
        if is_missing(payload.get("rel_path", "")):
            doomed.append(r["id"])

    if doomed:
        await conn.executemany(
            "DELETE FROM live_events WHERE id = ?", [(i,) for i in doomed]
        )
        await conn.commit()

    kept = [ev for ev in exfil_events
            if ev.get("spoke_id") or not is_missing(ev.get("rel_path", ""))]
    removed_mem = len(exfil_events) - len(kept)
    exfil_events[:] = kept
    return {"ok": True, "removed_db": len(doomed), "removed_mem": removed_mem}
