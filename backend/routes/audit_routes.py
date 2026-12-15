import json

from fastapi import APIRouter, HTTPException, Request

from ..state import is_admin, get_exfil_dir, shell_sessions
from .. import database as db

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("")
async def get_audit_log(request: Request, limit: int = 100, offset: int = 0,
                        user_id: str = None, campaign_id: str = None,
                        session_id: str = None, action: str = None):
    if not is_admin(request):
        raise HTTPException(403, "Admin only")
    return await db.get_audit_log(limit=limit, offset=offset, user_id=user_id,
                                  campaign_id=campaign_id, session_id=session_id,
                                  action=action)


@router.get("/timeline")
async def get_timeline(request: Request, limit: int = 500,
                       session_id: str = None, action: str = None):
    if not is_admin(request):
        raise HTTPException(403, "Admin only")
    events = []

    audit_rows = await db.get_audit_log(limit=limit, session_id=session_id,
                                         action=action)
    for row in audit_rows:
        detail = row.get("detail_json") or row.get("detail") or ""
        if isinstance(detail, str):
            try:
                detail = json.loads(detail)
            except Exception:
                detail = {"raw": detail}
        events.append({
            "ts": row.get("created_at", 0),
            "type": "audit",
            "action": row.get("action", ""),
            "user": row.get("user_id", ""),
            "session": row.get("session_id", ""),
            "detail": detail,
            "ip": row.get("ip", ""),
        })

    _edir = get_exfil_dir()
    if _edir.exists():
        for p in sorted(_edir.rglob("*"), key=lambda x: x.stat().st_mtime if x.is_file() else 0, reverse=True):
            if not p.is_file() or p.suffix == ".meta":
                continue
            if len(events) >= limit:
                break
            stat = p.stat()
            rel = p.relative_to(_edir)
            sess = rel.parts[0] if len(rel.parts) > 1 else ""
            if session_id and sess != session_id:
                continue
            tag = p.name.split("_")[0].upper() if "_" in p.name else "FILE"
            events.append({
                "ts": int(stat.st_mtime),
                "type": "exfil",
                "action": f"exfil:{tag}",
                "session": sess,
                "detail": {"filename": p.name, "size": stat.st_size, "tag": tag},
                "user": "",
                "ip": "",
            })

    for sid, sess in shell_sessions.items():
        ts = getattr(sess, "connected_at", 0)
        if session_id and sid != session_id:
            continue
        events.append({
            "ts": ts,
            "type": "session",
            "action": "session_new",
            "session": sid,
            "detail": {
                "addr": getattr(sess, "addr", ""),
                "via": getattr(sess, "via", ""),
                "os": getattr(sess, "os_type", ""),
            },
            "user": getattr(sess, "user_id", "") or "",
            "ip": getattr(sess, "addr", ""),
        })

    events.sort(key=lambda e: e["ts"], reverse=True)
    return events[:limit]


