"""Admin API — invites."""

import json, time
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from ... import database as db
from ...audit import log_action
from ...codegen import get_output_dir
from ...state import (
    build_token_to_user, get_request_user_id, revoke_http_auth_token,
)
from ...http_utils import request_json
from ._common import _require_role, router


@router.get("/invites")
async def admin_list_invites(request: Request):
    await _require_role(request, "support")
    invites = await db.get_all_invites()
    user_cache = {}
    for inv in invites:
        uid = inv.get("created_by")
        if uid and uid not in user_cache:
            u = await db.get_user_by_id(uid)
            user_cache[uid] = u["username"] if u else uid
        inv["created_by_name"] = user_cache.get(uid, "")
    return invites




@router.post("/invites")
async def admin_create_invite(request: Request):
    await _require_role(request, "support")
    body = await request_json(request)
    import secrets as _sec
    code = body.get("code") or _sec.token_urlsafe(16)
    tier = body.get("tier", "basic")
    template = body.get("template", "")
    role = body.get("role", "user")
    max_uses = int(body.get("max_uses", 1))
    expires_days = body.get("expires_days")
    permissions_json = None
    if body.get("permissions"):
        permissions_json = json.dumps(body["permissions"])

    expires_at = None
    if expires_days:
        expires_at = int(time.time()) + int(expires_days) * 86400

    if max_uses < 1:
        raise HTTPException(400, "max_uses must be >= 1")

    existing = await db.get_invite_by_code(code)
    if existing:
        raise HTTPException(409, "Invite code already exists")

    admin_id = get_request_user_id(request)
    inv = await db.create_invite(
        code=code, tier=tier, template=template, role=role,
        permissions_json=permissions_json,
        max_uses=max_uses, expires_at=expires_at,
        created_by=admin_id)

    await log_action(admin_id, "admin_create_invite",
                     {"code": code, "tier": tier, "template": template, "role": role, "max_uses": max_uses})
    return inv




@router.delete("/invites/{invite_id}")
async def admin_revoke_invite(invite_id: str, request: Request):
    await _require_role(request, "support")
    await db.deactivate_invite(invite_id)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_revoke_invite", {"invite_id": invite_id})
    return {"ok": True}




@router.get("/builds")
async def admin_builds(request: Request,
                       user_id: str = None, module: str = None,
                       target_os: str = None, transport: str = None,
                       obfuscation: str = None, token_status: str = None,
                       since: int = None, until: int = None,
                       q: str = None):
    await _require_role(request, "support")
    from ...state import shell_sessions
    builds = await db.get_all_builds()
    user_cache = {}

    async def _username(uid):
        if not uid:
            return None
        if uid not in user_cache:
            u = await db.get_user_by_id(uid)
            user_cache[uid] = u["username"] if u else None
        return user_cache[uid]

    session_counts = await db.count_sessions_per_build()
    active_by_user: dict[str, int] = {}
    for s in shell_sessions.values():
        uid = getattr(s, "user_id", None)
        if uid:
            active_by_user[uid] = active_by_user.get(uid, 0) + 1
    all_build_ids = [b["id"] for b in builds]
    checkin_map = await db.get_build_checkins_bulk(all_build_ids)

    results = []
    for b in builds:
        cfg = {}
        if b.get("config_json"):
            try:
                cfg = json.loads(b["config_json"]) if isinstance(b["config_json"], str) else b["config_json"]
            except Exception:
                pass

        if user_id and b["user_id"] != user_id:
            continue
        if target_os and cfg.get("target_os", "") != target_os:
            continue
        if transport and cfg.get("transport", "") != transport:
            continue
        if since and b.get("created_at", 0) < since:
            continue
        if until and b.get("created_at", 0) > until:
            continue

        modules_list = cfg.get("modules", [])
        mod_names = [m.get("name", m) if isinstance(m, dict) else m for m in modules_list]

        if module:
            if module.lower() not in [m.lower() for m in mod_names]:
                continue

        obfusc = {
            k: cfg.get(k, False)
            for k in ("api_hashing", "pe_crypter", "ollvm", "vm_protect")
            if cfg.get(k)
        }
        if obfuscation:
            if obfuscation not in obfusc:
                continue

        btoken = b.get("build_token", "")
        revoked = not bool(btoken)
        if token_status == "active" and revoked:
            continue
        if token_status == "revoked" and not revoked:
            continue

        uname = await _username(b["user_id"])

        if q:
            ql = q.lower()
            searchable = f"{b['name']} {uname or ''} {cfg.get('target_os','')} {cfg.get('transport','')} {' '.join(mod_names)} {' '.join(obfusc.keys())} {cfg.get('c2_url','')}".lower()
            if ql not in searchable:
                continue

        binary_name = None
        build_dir = get_output_dir() / b["id"]
        if build_dir.is_dir():
            exe_files = [f for f in build_dir.iterdir()
                         if f.suffix in (".exe", ".dll", ".bin", ".apk") and f.stem not in ("raw_implant", "unsigned")]
            if exe_files:
                binary_name = sorted(exe_files, key=lambda f: f.stat().st_size, reverse=True)[0].name

        results.append({
            "id": b["id"],
            "name": b["name"],
            "user_id": b["user_id"],
            "username": uname,
            "created_at": b["created_at"],
            "transport": cfg.get("transport", ""),
            "target_os": cfg.get("target_os", ""),
            "arch": cfg.get("arch", ""),
            "format": cfg.get("format", ""),
            "modules": mod_names,
            "module_count": len(mod_names),
            "has_token": bool(btoken),
            "token_revoked": revoked,
            "token_masked": (btoken[:8] + "…") if btoken and len(btoken) > 8 else "",
            "sessions_total": session_counts.get(b["id"], 0),
            "active_sessions": active_by_user.get(b["user_id"], 0),
            "obfuscation": obfusc,
            "c2_url": cfg.get("c2_url", ""),
            "sleep": cfg.get("sleep", ""),
            "jitter": cfg.get("jitter", ""),
            "binary": binary_name,
            "checkin_last_seen": checkin_map.get(b["id"], {}).get("last_seen"),
            "checkin_count": checkin_map.get(b["id"], {}).get("checkin_count", 0),
            "checkin_first_ip": checkin_map.get(b["id"], {}).get("first_seen_ip"),
        })

    results.sort(key=lambda b: b["created_at"], reverse=True)
    return results




@router.get("/builds/{build_id}/checkins")
async def admin_build_checkins(build_id: str, request: Request):
    await _require_role(request, "support")
    row = await db.get_build_checkin(build_id)
    if not row:
        return {"build_id": build_id, "last_seen": None, "checkin_count": 0, "first_seen_ip": None}
    return {
        "build_id": build_id,
        "last_seen": row["last_seen"],
        "checkin_count": row["checkin_count"],
        "first_seen_ip": row["first_seen_ip"],
    }




@router.post("/builds/bulk")
async def admin_builds_bulk(request: Request):
    await _require_role(request, "admin")
    body = await request_json(request)
    action = body.get("action")
    ids = body.get("ids", [])
    if not isinstance(ids, list) or not ids:
        raise HTTPException(400, "ids must be a non-empty list")
    if action not in ("delete", "revoke"):
        raise HTTPException(400, "action must be 'delete' or 'revoke'")

    import shutil as _shutil
    ok = 0
    fail = 0
    for build_id in ids:
        try:
            if action == "revoke":
                build = await db.get_build_by_id(build_id)
                if build:
                    token = build.get("build_token")
                    if token:
                        revoke_http_auth_token(token)
                        build_token_to_user.pop(token, None)
                    await db.revoke_build_token(build_id)
                ok += 1
            elif action == "delete":
                _odir = get_output_dir()
                build_dir = _odir / build_id
                if build_dir.is_dir():
                    _shutil.rmtree(build_dir, ignore_errors=True)
                await db.delete_build(build_id)
                ok += 1
        except Exception:
            fail += 1

    admin_id = get_request_user_id(request)
    await log_action(admin_id, f"admin_bulk_{action}_builds", {"count": len(ids), "ok": ok})
    return {"ok": True, "succeeded": ok, "failed": fail}




@router.get("/build-rules")
async def admin_get_build_rules(request: Request):
    await _require_role(request, "support")
    rules = await db.get_build_policy_rules()
    for r in rules:
        r["tiers"] = json.loads(r.get("tiers_json") or "[]")
        r["conditions"] = json.loads(r.get("condition_json") or "[]")
    return rules




@router.post("/build-rules")
async def admin_create_build_rule(request: Request):
    await _require_role(request, "admin")
    body = await request_json(request)
    name = (body.get("name") or "").strip()
    conditions = body.get("conditions", [])
    action = body.get("action", "block")
    tiers = body.get("tiers", [])
    msg = (body.get("msg") or "").strip()
    if not name or not conditions:
        raise HTTPException(400, "name and conditions are required")
    if action not in ("block", "warn"):
        raise HTTPException(400, "action must be 'block' or 'warn'")
    rule = await db.create_build_policy_rule(
        name=name,
        condition_json=json.dumps(conditions),
        action=action,
        tiers_json=json.dumps(tiers),
        msg=msg,
    )
    rule["tiers"] = tiers
    rule["conditions"] = conditions
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_create_build_rule", {"name": name, "action": action})
    return rule




@router.patch("/build-rules/{rule_id}")
async def admin_update_build_rule(rule_id: str, request: Request):
    await _require_role(request, "admin")
    body = await request_json(request)
    fields = {}
    if "enabled" in body:
        fields["enabled"] = int(bool(body["enabled"]))
    if "name" in body:
        fields["name"] = str(body["name"]).strip()
    if "action" in body and body["action"] in ("block", "warn"):
        fields["action"] = body["action"]
    if "msg" in body:
        fields["msg"] = str(body["msg"]).strip()
    if "tiers" in body:
        fields["tiers_json"] = json.dumps(body["tiers"])
    if "conditions" in body:
        fields["condition_json"] = json.dumps(body["conditions"])
    await db.update_build_policy_rule(rule_id, **fields)
    return {"ok": True}




@router.delete("/build-rules/{rule_id}")
async def admin_delete_build_rule(rule_id: str, request: Request):
    await _require_role(request, "admin")
    await db.delete_build_policy_rule(rule_id)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_delete_build_rule", {"rule_id": rule_id})
    return {"ok": True}




@router.post("/builds/{build_id}/revoke_token")
async def admin_revoke_build_token(build_id: str, request: Request):
    await _require_role(request, "admin")
    build = await db.get_build_by_id(build_id)
    if not build:
        raise HTTPException(404, "Build not found")
    token = build.get("build_token")
    if not token:
        return {"ok": True, "build_id": build_id, "already_revoked": True}
    revoke_http_auth_token(token)
    build_token_to_user.pop(token, None)
    await db.revoke_build_token(build_id)
    admin_id = get_request_user_id(request)
    await log_action(admin_id, "admin_revoke_build_token",
                     {"build_id": build_id, "name": build.get("name")})
    return {"ok": True, "build_id": build_id}




@router.post("/impersonate/{user_id}")
async def admin_impersonate(user_id: str, request: Request):
    await _require_role(request, "admin")

    from ...auth import create_access_token

    target = await db.get_user_by_id(user_id)
    if not target:
        raise HTTPException(404, "User not found")
    requester = request.state.user
    requester_role = requester.get("role", "")
    target_role = target.get("role", "user")
    if target_role == "owner":
        raise HTTPException(400, "Cannot impersonate owner")
    if requester_role != "owner" and target_role == "admin":
        raise HTTPException(400, "Only owners can impersonate admins")

    admin_id = get_request_user_id(request)
    tv = target.get("token_version", 1) or 1
    token = create_access_token(target["id"], target["role"], impersonated_by=admin_id, token_version=tv)

    # The browser switches user through the session cookies, so swap them here.
    # The token in the body stays for callers that hold no cookie jar.
    from ...auth import create_refresh_token
    from ...server_config import get_token_expiry
    from ...session_cookie import set_session_cookies
    access_exp, refresh_exp = await get_token_expiry()
    refresh, jti = create_refresh_token(target["id"], token_version=tv, expire=refresh_exp)
    await db.store_refresh_token(jti, target["id"], int(time.time()) + refresh_exp)

    await log_action(admin_id, "admin_impersonate",
                     {"target_user_id": user_id, "target_username": target["username"]})

    resp = JSONResponse({
        "access_token": token,
        "user": {
            "id": target["id"],
            "username": target["username"],
            "role": target["role"],
        },
        "impersonated_by": admin_id,
    })
    set_session_cookies(request, resp, token, refresh,
                        access_max_age=access_exp, refresh_max_age=refresh_exp)
    return resp




@router.get("/users/{user_id}/activity")
async def admin_user_activity(user_id: str, request: Request,
                              limit: int = 100, offset: int = 0):
    await _require_role(request, "support")
    user = await db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(404, "User not found")
    return await db.get_audit_log(limit=limit, offset=offset, user_id=user_id)




@router.get("/downloads")
async def admin_downloads(request: Request):
    await _require_role(request, "support")
    limit = min(int(request.query_params.get("limit", "200") or "200"), 1000)
    filter_user = request.query_params.get("user_id")
    filter_build = request.query_params.get("build_id")

    downloads = await db.get_download_log(limit=limit, user_id=filter_user,
                                          build_id=filter_build)
    user_cache = {}
    for d in downloads:
        uid = d.get("user_id")
        if uid and uid not in user_cache:
            u = await db.get_user_by_id(uid)
            user_cache[uid] = u["username"] if u else None
        d["username"] = user_cache.get(uid)

    return downloads




@router.get("/loot")
async def admin_loot(request: Request):
    await _require_role(request, "support")
    from ...state import shell_sessions, get_exfil_dir as _ged, _tag_from_filename
    import os

    filter_user = request.query_params.get("user_id")
    filter_session = request.query_params.get("session_id")
    filter_type = request.query_params.get("type", "").upper()
    ts_from = int(request.query_params.get("from", "0") or "0")
    ts_to = int(request.query_params.get("to", "0") or "0")
    limit = min(int(request.query_params.get("limit", "500") or "500"), 2000)

    session_owners: dict[str, str] = {}
    for sid, s in shell_sessions.items():
        uid = getattr(s, "user_id", None)
        if uid:
            session_owners[sid] = uid

    user_cache = {}
    async def _username(uid):
        if not uid:
            return None
        if uid not in user_cache:
            u = await db.get_user_by_id(uid)
            user_cache[uid] = u["username"] if u else None
        return user_cache[uid]

    files = []
    summary_by_user: dict[str, dict] = {}
    summary_by_type: dict[str, dict] = {}

    _edir = _ged()
    if not _edir.exists():
        return {"files": [], "summary_by_user": {}, "summary_by_type": {}, "total_files": 0, "total_bytes": 0}

    for p in sorted(_edir.rglob("*"), key=lambda x: x.stat().st_mtime if x.is_file() else 0, reverse=True):
        if not p.is_file() or p.suffix == ".meta":
            continue
        stat = p.stat()
        rel = p.relative_to(_edir)
        session = rel.parts[0] if len(rel.parts) > 1 else ""
        tag = _tag_from_filename(p.name)
        uid = session_owners.get(session)
        ts = int(stat.st_mtime)
        sz = stat.st_size

        if filter_session and session != filter_session:
            continue
        if filter_user and uid != filter_user:
            continue
        if filter_type and tag != filter_type:
            continue
        if ts_from and ts < ts_from:
            continue
        if ts_to and ts > ts_to:
            continue

        # summaries
        u_key = uid or "unknown"
        if u_key not in summary_by_user:
            summary_by_user[u_key] = {"count": 0, "bytes": 0, "username": await _username(uid)}
        summary_by_user[u_key]["count"] += 1
        summary_by_user[u_key]["bytes"] += sz

        if tag not in summary_by_type:
            summary_by_type[tag] = {"count": 0, "bytes": 0}
        summary_by_type[tag]["count"] += 1
        summary_by_type[tag]["bytes"] += sz

        if len(files) < limit:
            orig_path = ""
            meta_p = p.parent / (p.name + ".meta")
            if meta_p.exists():
                try:
                    orig_path = json.loads(meta_p.read_text()).get("orig_path", "")
                except Exception:
                    pass

            parts = session.split("_", 2)
            hostname = parts[1] if len(parts) > 1 else ""

            files.append({
                "filename": p.name,
                "rel_path": str(rel).replace("\\", "/"),
                "session": session,
                "hostname": hostname,
                "tag": tag,
                "size": sz,
                "ts": ts,
                "orig_path": orig_path,
                "user_id": uid,
                "username": await _username(uid),
            })

    total_files = sum(s["count"] for s in summary_by_user.values())
    total_bytes = sum(s["bytes"] for s in summary_by_user.values())

    return {
        "files": files,
        "summary_by_user": summary_by_user,
        "summary_by_type": summary_by_type,
        "total_files": total_files,
        "total_bytes": total_bytes,
    }




@router.get("/dashboard")
async def admin_dashboard(request: Request):
    await _require_role(request, "support")
    from ...state import shell_sessions, get_exfil_dir as _ged, get_online_operators
    from ...geolookup import lookup as geo_lookup
    import os

    users = await db.list_users()
    all_builds = await db.get_all_builds()

    active_licenses = 0
    status_counts = {"active": 0, "suspended": 0, "disabled": 0, "expired": 0}
    for u in users:
        if await db.is_license_active(u["id"]):
            active_licenses += 1
        st = u.get("status", "active")
        if u.get("expires_at") and u["expires_at"] < time.time() and st == "active":
            st = "expired"
        status_counts[st] = status_counts.get(st, 0) + 1

    now = int(time.time())
    today_start = now - (now % 86400)
    week_start = now - 7 * 86400
    yesterday_start = today_start - 86400
    prev_week_start = week_start - 7 * 86400
    builds_today = sum(1 for b in all_builds if b.get("created_at", 0) >= today_start)
    builds_week = sum(1 for b in all_builds if b.get("created_at", 0) >= week_start)
    builds_yesterday = sum(1 for b in all_builds if yesterday_start <= b.get("created_at", 0) < today_start)
    builds_prev_week = sum(1 for b in all_builds if prev_week_start <= b.get("created_at", 0) < week_start)
    users_7d = sum(1 for u in users if u.get("created_at", 0) >= week_start)

    session_count = len(shell_sessions)
    os_counts = {}
    transport_counts = {}
    country_counts = {}
    user_session_counts: dict[str, int] = {}

    seen_ips: dict[str, str] = {}
    for sess in shell_sessions.values():
        ost = getattr(sess, "os_type", "") or "unknown"
        os_counts[ost] = os_counts.get(ost, 0) + 1
        via = getattr(sess, "via", "shell")
        transport_counts[via] = transport_counts.get(via, 0) + 1

        uid = getattr(sess, "user_id", None)
        if uid:
            user_session_counts[uid] = user_session_counts.get(uid, 0) + 1

        ip = getattr(sess, "addr", "")
        if ip and ip not in seen_ips:
            geo = await geo_lookup(ip)
            seen_ips[ip] = geo.get("country", "Unknown") if geo else "Unknown"
        country = seen_ips.get(ip, "Unknown")
        country_counts[country] = country_counts.get(country, 0) + 1

    total_exfil = 0
    user_exfil_bytes: dict[str, int] = {}
    _edir = _ged()
    if _edir.is_dir():
        for sid_dir in _edir.iterdir():
            if not sid_dir.is_dir():
                continue
            sess = shell_sessions.get(sid_dir.name)
            uid = getattr(sess, "user_id", None) if sess else None
            for root, _dirs, files in os.walk(sid_dir):
                for f in files:
                    try:
                        sz = os.path.getsize(os.path.join(root, f))
                        total_exfil += sz
                        if uid:
                            user_exfil_bytes[uid] = user_exfil_bytes.get(uid, 0) + sz
                    except OSError:
                        pass

    # Top users
    user_build_counts: dict[str, int] = {}
    module_counts: dict[str, int] = {}
    obfusc_counts: dict[str, int] = {}
    for b in all_builds:
        uid = b.get("user_id")
        if uid:
            user_build_counts[uid] = user_build_counts.get(uid, 0) + 1
        cfg = {}
        if b.get("config_json"):
            try:
                cfg = json.loads(b["config_json"]) if isinstance(b["config_json"], str) else b["config_json"]
            except Exception:
                pass
        for m in cfg.get("modules", []):
            name = m.get("name", m) if isinstance(m, dict) else m
            module_counts[name] = module_counts.get(name, 0) + 1
        for ok in ("api_hashing", "pe_crypter", "ollvm", "vm_protect"):
            if cfg.get(ok):
                obfusc_counts[ok] = obfusc_counts.get(ok, 0) + 1

    user_cache = {}
    async def _uname(uid):
        if not uid:
            return None
        if uid not in user_cache:
            u = await db.get_user_by_id(uid)
            user_cache[uid] = u["username"] if u else None
        return user_cache[uid]

    async def _top(d, n=5):
        ranked = sorted(d.items(), key=lambda x: x[1], reverse=True)[:n]
        return [{"user_id": uid, "username": await _uname(uid), "count": c} for uid, c in ranked]

    recent_audit = await db.get_audit_log(limit=10)
    recent_logins_raw = []
    for u in users[:20]:
        logins = await db.get_user_logins(u["id"], limit=3)
        for l in logins:
            l["username"] = u["username"]
            recent_logins_raw.append(l)
    recent_logins_raw.sort(key=lambda l: l.get("created_at", 0), reverse=True)

    return {
        "users": {
            "total": len(users),
            "active_licenses": active_licenses,
            "by_status": status_counts,
        },
        "builds": {
            "total": len(all_builds),
            "today": builds_today,
            "this_week": builds_week,
        },
        "sessions": {
            "active": session_count,
            "by_os": os_counts,
            "by_transport": transport_counts,
            "by_country": country_counts,
        },
        "exfil": {
            "total_bytes": total_exfil,
        },
        "top_users": {
            "by_sessions": await _top(user_session_counts),
            "by_builds": await _top(user_build_counts),
            "by_exfil": await _top(user_exfil_bytes),
        },
        "modules": {
            "most_used": sorted(module_counts.items(), key=lambda x: x[1], reverse=True)[:10],
            "obfuscation": obfusc_counts,
        },
        "online_operators": get_online_operators(),
        "recent_activity": recent_audit,
        "recent_logins": recent_logins_raw[:10],
        "delta": {
            "users_total": users_7d,
            "builds_total": builds_week - builds_prev_week,
            "builds_today": builds_today - builds_yesterday,
            "builds_week": builds_week - builds_prev_week,
        },
    }




@router.get("/activity")
async def admin_global_activity(request: Request, limit: int = 100, offset: int = 0):
    await _require_role(request, "support")
    rows = await db.get_audit_log(limit=limit, offset=offset)
    user_cache = {}

    async def _username(uid):
        if not uid:
            return None
        if uid not in user_cache:
            u = await db.get_user_by_id(uid)
            user_cache[uid] = u["username"] if u else None
        return user_cache[uid]

    for r in rows:
        r["username"] = await _username(r.get("user_id"))
    return rows




@router.get("/audit")
async def admin_audit_search(request: Request, limit: int = 100, offset: int = 0,
                             user_id: str = None, session_id: str = None,
                             action: str = None, campaign_id: str = None,
                             ip: str = None, since: int = None, until: int = None,
                             q: str = None, dow: int = None, hour: int = None):
    await _require_role(request, "support")
    fetch_limit = limit if (dow is None and hour is None) else min(limit * 20, 10000)
    rows = await db.get_audit_log(
        limit=fetch_limit, offset=offset, user_id=user_id,
        session_id=session_id, action=action, campaign_id=campaign_id,
        ip=ip, since=since, until=until, q=q)
    if dow is not None or hour is not None:
        import datetime as _dt
        def _match(r):
            try:
                d = _dt.datetime.fromtimestamp(r["created_at"])
                if dow is not None and d.weekday() != dow:
                    return False
                if hour is not None and d.hour != hour:
                    return False
                return True
            except Exception:
                return False
        rows = [r for r in rows if _match(r)][:limit]
    user_cache = {}
    for r in rows:
        uid = r.get("user_id")
        if uid and uid not in user_cache:
            u = await db.get_user_by_id(uid)
            user_cache[uid] = u["username"] if u else None
        r["username"] = user_cache.get(uid)
    return rows




@router.get("/audit/export")
async def admin_audit_export(request: Request, fmt: str = "json",
                             user_id: str = None, session_id: str = None,
                             action: str = None, campaign_id: str = None,
                             ip: str = None, since: int = None, until: int = None,
                             q: str = None):
    await _require_role(request, "support")
    rows = await db.get_audit_log(
        limit=10000, offset=0, user_id=user_id,
        session_id=session_id, action=action, campaign_id=campaign_id,
        ip=ip, since=since, until=until, q=q)
    user_cache = {}
    for r in rows:
        uid = r.get("user_id")
        if uid and uid not in user_cache:
            u = await db.get_user_by_id(uid)
            user_cache[uid] = u["username"] if u else None
        r["username"] = user_cache.get(uid)

    admin_id = get_request_user_id(request)
    await log_action(admin_id, "audit_export", {"format": fmt, "count": len(rows)})

    if fmt == "csv":
        import io, csv
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["id", "created_at", "user_id", "username", "action",
                         "session_id", "campaign_id", "ip", "detail_json"])
        for r in rows:
            writer.writerow([
                r.get("id", ""), r.get("created_at", ""),
                r.get("user_id", ""), r.get("username", ""),
                r.get("action", ""), r.get("session_id", ""),
                r.get("campaign_id", ""), r.get("ip", ""),
                r.get("detail_json", ""),
            ])
        from fastapi.responses import Response
        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=audit_log.csv"})

    return JSONResponse(rows)




@router.get("/alerts")
async def admin_list_alerts(request: Request):
    await _require_role(request, "support")
    return await db.get_admin_alerts()




@router.post("/alerts/config")
async def admin_alerts_config(request: Request):
    await _require_role(request, "admin")
    body = await request_json(request)
    alert_type = body.get("type", "")
    config = body.get("config", {})
    alert_id = body.get("id")

    admin_id = get_request_user_id(request)

    if alert_id:
        enabled = body.get("enabled")
        await db.update_admin_alert(alert_id, enabled=enabled,
                                     config_json=json.dumps(config) if config else None)
        await db.insert_audit(admin_id, "admin_alert_update", json.dumps({"id": alert_id}))
        return {"ok": True, "updated": alert_id}

    if not alert_type:
        return JSONResponse({"error": "Alert type required"}, 400)
    aid = await db.create_admin_alert(alert_type, json.dumps(config), created_by=admin_id)
    await db.insert_audit(admin_id, "admin_alert_create", json.dumps({"id": aid, "type": alert_type}))
    return {"ok": True, "id": aid}




@router.delete("/alerts/{alert_id}")
async def admin_delete_alert(alert_id: str, request: Request):
    await _require_role(request, "admin")
    await db.delete_admin_alert(alert_id)
    return {"ok": True}


# ── Alert Rules ──
