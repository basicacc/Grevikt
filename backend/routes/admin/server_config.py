"""Admin API — server configuration."""

import asyncio, json
from fastapi import Request

from ... import database as db
from ...audit import log_action
from ...server_config import get_config
from ...state import (
    get_request_user_id,
)
from ...http_utils import request_json
from ._common import _require_role, router


@router.get("/server-config")
async def get_server_config(request: Request):
    await _require_role(request, "admin")
    from ...server_config import get_config
    from ...database import DB_PATH as _db_path
    cfg = dict(await get_config())
    if cfg.get("smtp_pass"):
        cfg["smtp_pass"] = "***"
    cfg["_db_path"] = str(_db_path)
    return cfg




@router.put("/server-config")
async def set_server_config(request: Request):
    await _require_role(request, "admin")
    body = await request_json(request)
    from ...server_config import DEFAULTS, invalidate_cache

    valid_keys = set(DEFAULTS.keys())
    # Fetch current config to preserve secrets when sentinel is returned
    from ...server_config import get_config as _get_cfg
    current_cfg = await _get_cfg()
    config = {}
    for k in valid_keys:
        if k in body:
            if k == "smtp_pass" and body[k] == "***":
                config[k] = current_cfg.get("smtp_pass", "")
            else:
                config[k] = body[k]

    config_str = json.dumps(config)

    alerts = await db.get_admin_alerts()
    existing = None
    for a in alerts:
        if a["alert_type"] == "server_config":
            existing = a
            break

    admin_id = get_request_user_id(request)
    if existing:
        await db.update_admin_alert(existing["id"], enabled=True, config_json=config_str)
    else:
        await db.create_admin_alert("server_config", config_str, created_by=admin_id)

    invalidate_cache()
    from ...server_config import get_config as _reload_cfg
    await _reload_cfg()  # re-populate sync cache immediately so get() works without async

    if "server_domain" in config:
        from ... import state
        state.SERVER_DOMAIN = config["server_domain"]
    if "decoy_url" in config:
        from ... import state
        state.DECOY_URL = config["decoy_url"]
    await log_action(admin_id, "server_config_update", config)
    from ...webhooks import notify_server_config_changed
    asyncio.ensure_future(notify_server_config_changed(
        changed_keys=list(config.keys()),
        by=admin_id,
    ))
    resp_cfg = {**DEFAULTS, **config}
    if resp_cfg.get("smtp_pass"):
        resp_cfg["smtp_pass"] = "***"
    return {"ok": True, "config": resp_cfg}


# ── API Keys (admin) ──
