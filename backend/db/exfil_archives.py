"""Database helpers: exfil archives."""

import time
import uuid

from ..database import get_db, new_id


# ── Exfil Archives ──

async def create_exfil_archive(user_id: str, r2_key: str, presigned_url: str,
                                expires_at: int, size_bytes: int, file_count: int) -> dict:
    import time
    db = await get_db()
    aid = new_id()
    now = int(time.time())
    await db.execute(
        """INSERT INTO exfil_archives
           (id, user_id, r2_key, presigned_url, expires_at, size_bytes, file_count, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (aid, user_id, r2_key, presigned_url, expires_at, size_bytes, file_count, now)
    )
    await db.commit()
    return {"id": aid, "user_id": user_id, "r2_key": r2_key,
            "presigned_url": presigned_url, "expires_at": expires_at,
            "size_bytes": size_bytes, "file_count": file_count, "created_at": now}


async def get_exfil_archive_by_id(archive_id: str) -> dict | None:
    db = await get_db()
    row = await db.execute_fetchall(
        "SELECT * FROM exfil_archives WHERE id = ?", (archive_id,)
    )
    return dict(row[0]) if row else None


async def update_exfil_archive_url(archive_id: str, presigned_url: str) -> None:
    db = await get_db()
    await db.execute(
        "UPDATE exfil_archives SET presigned_url = ? WHERE id = ?",
        (presigned_url, archive_id)
    )
    await db.commit()


async def get_exfil_archives(user_id: str | None = None, limit: int = 100) -> list[dict]:
    db = await get_db()
    if user_id:
        rows = await db.execute_fetchall(
            "SELECT * FROM exfil_archives WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit)
        )
    else:
        rows = await db.execute_fetchall(
            "SELECT ea.*, u.username FROM exfil_archives ea "
            "LEFT JOIN users u ON u.id = ea.user_id "
            "ORDER BY ea.created_at DESC LIMIT ?",
            (limit,)
        )
    return [dict(r) for r in rows]


async def delete_expired_exfil_archives() -> int:
    import time
    db = await get_db()
    await db.execute("DELETE FROM exfil_archives WHERE expires_at < ?", (int(time.time()),))
    await db.commit()
    cur = await db.execute("SELECT changes() AS n")
    row = await cur.fetchone()
    return row["n"] if row else 0


# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Detection events (AV/EDR detection rate intelligence)
# ---------------------------------------------------------------------------

async def insert_detection_event(build_id: str, user_id: str, edr_name: str,
                                  detected: bool, edr_version: str | None = None,
                                  os_version: str | None = None) -> str:
    import time, uuid, json as _json
    db = await get_db()
    eid = str(uuid.uuid4())

    cur = await db.execute("SELECT config_json FROM builds WHERE id = ?", (build_id,))
    row = await cur.fetchone()
    cfg = {}
    if row and row["config_json"]:
        try:
            cfg = _json.loads(row["config_json"])
        except Exception:
            pass

    loader_type = cfg.get("loader_type", "")
    crypter     = "1" if cfg.get("crypter") else "0"
    sleep_obf   = 1 if "sleep_obf" in (cfg.get("techniques") or []) else 0
    ollvm       = 1 if cfg.get("ollvm") else 0
    techniques  = _json.dumps(cfg.get("techniques") or [])
    target_os   = cfg.get("target_os", "")

    await db.execute(
        "INSERT INTO detection_events "
        "(id,build_id,user_id,edr_name,edr_version,detected,os_version,"
        "loader_type,crypter,sleep_obf,ollvm,techniques,target_os,created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (eid, build_id, user_id, edr_name, edr_version, int(detected),
         os_version, loader_type, crypter, sleep_obf, ollvm, techniques,
         target_os, int(time.time())),
    )
    await db.commit()
    return eid


async def get_detection_stats(edr_name: str | None = None,
                               target_os: str | None = None,
                               days: int = 90) -> dict:
    import time
    db = await get_db()
    since = int(time.time()) - days * 86400
    conditions = ["created_at >= ?"]
    params: list = [since]
    if edr_name:
        conditions.append("edr_name = ?")
        params.append(edr_name)
    if target_os:
        conditions.append("target_os = ?")
        params.append(target_os)
    where = " AND ".join(conditions)

    cur = await db.execute(
        f"SELECT edr_name, COUNT(*) AS total, SUM(detected) AS caught "
        f"FROM detection_events WHERE {where} GROUP BY edr_name ORDER BY total DESC",
        params,
    )
    by_edr = []
    for r in await cur.fetchall():
        total = r["total"] or 1
        by_edr.append({
            "edr_name":       r["edr_name"],
            "total":          r["total"],
            "caught":         r["caught"] or 0,
            "detection_rate": round((r["caught"] or 0) / total, 3),
        })

    cur2 = await db.execute(
        f"SELECT loader_type, COUNT(*) AS total, SUM(detected) AS caught "
        f"FROM detection_events WHERE {where} GROUP BY loader_type ORDER BY total DESC",
        params,
    )
    by_loader = []
    for r in await cur2.fetchall():
        total = r["total"] or 1
        by_loader.append({
            "loader_type":    r["loader_type"] or "default",
            "total":          r["total"],
            "caught":         r["caught"] or 0,
            "detection_rate": round((r["caught"] or 0) / total, 3),
        })

    return {"by_edr": by_edr, "by_loader": by_loader}
