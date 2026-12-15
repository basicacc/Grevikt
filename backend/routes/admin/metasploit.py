"""Admin API — Metasploit management (owner only)."""

import asyncio, json

from fastapi import Request

from ... import database as db
from ...http_utils import request_json
from ._common import _require_owner, router


@router.get("/msf/info")
async def msf_info(request: Request):
    await _require_owner(request)
    from ... import msf_manager as _msf
    return await _msf.get_version_info()


@router.post("/msf/start")
async def msf_start(request: Request):
    await _require_owner(request)
    from ... import msf_manager as _msf
    result = await _msf.start_msf()
    return {"ok": result}


@router.post("/msf/stop")
async def msf_stop(request: Request):
    await _require_owner(request)
    from ... import msf_manager as _msf
    await _msf.stop_msf()
    return {"ok": True}


@router.post("/msf/restart")
async def msf_restart(request: Request):
    await _require_owner(request)
    from ... import msf_manager as _msf
    result = await _msf.restart_msf()
    return {"ok": result}


@router.get("/msf/config")
async def msf_get_config(request: Request):
    """RPC credentials are per instance and generated locally — never returned.

    The panel only needs to know whether a credential exists, not what it is.
    Losing the "show password" field costs nothing: nothing outside this process
    authenticates against msfrpcd.
    """
    await _require_owner(request)
    from ...server_config import get_config
    from ... import msf_manager as _msf
    cfg = await get_config()
    return {
        "msf_path": cfg.get("msf_path", "/opt/metasploit"),
        "credentials": "per-instance",
        "admin_pass_set": bool(_msf._get_pass()),
    }


@router.post("/msf/config")
async def msf_set_config(request: Request):
    await _require_owner(request)
    body = await request_json(request)
    from ... import database as _db
    from ...server_config import invalidate_cache
    alerts = await _db.get_admin_alerts()
    cfg_alert = next((a for a in alerts if a["alert_type"] == "server_config" and a.get("enabled")), None)
    if cfg_alert:
        try:
            existing = json.loads(cfg_alert["config_json"]) if isinstance(cfg_alert["config_json"], str) else cfg_alert["config_json"]
        except Exception:
            existing = {}
    else:
        existing = {}
    # A supplied password rotates the stored credential instead of being written
    # into plaintext server config.
    supplied = (body.get("msf_pass") or "").strip()
    if supplied:
        from ... import msf_manager as _msf
        _msf.set_admin_pass(supplied)
    existing.pop("msf_pass", None)
    existing["msf_path"] = body.get("msf_path", existing.get("msf_path", "/opt/metasploit"))
    await _db.upsert_admin_alert("server_config", True, json.dumps(existing))
    invalidate_cache()
    return {"ok": True}


@router.get("/msf/check-update")
async def msf_check_update(request: Request):
    await _require_owner(request)
    from ... import msf_manager as _msf
    available = await _msf.check_for_updates()
    return {"available": available, "latest": _msf._latest_sha[:7] if _msf._latest_sha else "", "latest_date": _msf._latest_date}


@router.post("/msf/update")
async def msf_update(request: Request):
    await _require_owner(request)
    from ... import msf_manager as _msf
    asyncio.create_task(_msf.do_update())
    return {"ok": True, "msg": "Update started in background"}


@router.get("/msf/instances")
async def msf_list_instances(request: Request):
    """List all active per-user MSF instances."""
    await _require_owner(request)
    from ... import msf_manager as _msf
    instances = _msf.list_user_instances()
    for inst in instances:
        user = await db.get_user_by_id(inst["user_id"])
        inst["username"] = user["username"] if user else inst["user_id"][:8]
    return instances


@router.delete("/msf/instances/{user_id}")
async def msf_kill_instance(user_id: str, request: Request):
    """Kill a specific user's MSF instance."""
    await _require_owner(request)
    from ... import msf_manager as _msf
    await _msf.kill_user_instance(user_id)
    return {"ok": True}


@router.delete("/msf/instances")
async def msf_kill_all_instances(request: Request):
    """Kill all per-user MSF instances."""
    await _require_owner(request)
    from ... import msf_manager as _msf
    await _msf.kill_all_user_instances()
    return {"ok": True}


# ── Backup schedule ─────────────────────────────────────────────────────────
