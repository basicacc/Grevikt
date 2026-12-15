"""
Audit log retention: archive old entries to JSON files, then delete.
"""

import asyncio
import json
import time

from .database import DB_PATH

ARCHIVE_DIR = DB_PATH.parent / "audit_archives"
ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)


async def cleanup_old_audit_entries():
    from .server_config import get_config
    cfg = await get_config()

    retention_days = cfg.get("audit_retention_days", 0)
    if retention_days <= 0:
        return 0

    archive_first = cfg.get("audit_archive_before_delete", True)
    cutoff = int(time.time()) - retention_days * 86400

    from . import database as db
    conn = await db.get_db()

    rows = await conn.execute_fetchall(
        "SELECT * FROM audit_log WHERE created_at < ? ORDER BY created_at ASC",
        (cutoff,))
    if not rows:
        return 0

    entries = [dict(r) for r in rows]

    if archive_first:
        ts = time.strftime("%Y%m%d_%H%M%S")
        archive_path = ARCHIVE_DIR / f"audit_archive_{ts}_{len(entries)}.json"

        def _write():
            archive_path.write_text(json.dumps(entries, indent=1, default=str))

        await asyncio.to_thread(_write)

    await conn.execute("DELETE FROM audit_log WHERE created_at < ?", (cutoff,))
    await conn.commit()
    return len(entries)


async def create_archive_now() -> dict:
    """Snapshot all current audit entries to an archive file without deleting anything."""
    from . import database as db
    conn = await db.get_db()
    rows = await conn.execute_fetchall(
        "SELECT * FROM audit_log ORDER BY created_at ASC")
    if not rows:
        return {"filename": None, "count": 0}
    entries = [dict(r) for r in rows]
    ts = time.strftime("%Y%m%d_%H%M%S")
    archive_path = ARCHIVE_DIR / f"audit_archive_{ts}_{len(entries)}.json"

    def _write():
        archive_path.write_text(json.dumps(entries, indent=1, default=str))

    await asyncio.to_thread(_write)
    return {"filename": archive_path.name, "count": len(entries)}


def list_archives() -> list[dict]:
    archives = []
    for p in sorted(ARCHIVE_DIR.glob("audit_archive_*.json"), reverse=True):
        stat = p.stat()
        archives.append({
            "filename": p.name,
            "size": stat.st_size,
            "created_at": int(stat.st_mtime),
        })
    return archives


def delete_archive(filename: str) -> bool:
    p = ARCHIVE_DIR / filename
    if p.exists() and p.name.startswith("audit_archive_") and p.name.endswith(".json"):
        p.unlink()
        return True
    return False
