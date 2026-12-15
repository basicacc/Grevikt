"""Exfil retention: drop exfil rows and their files once they are old.

The prune endpoint in `admin/misc.py` removes rows whose file is already gone.
This module does the other half: it removes rows and files that are older than
`exfil_retention_days`, so the storage does not grow forever.

Set `exfil_retention_days` to 0 (the default) to keep everything. A spoke
event's file lives on the remote node, so only its row is dropped.
"""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path


async def cleanup_old_exfil(retention_days: int | None = None) -> dict:
    """Delete exfil rows older than the retention window, and their files.

    Returns a small report so the caller can log what happened.
    """
    from .server_config import get_config

    if retention_days is None:
        cfg = await get_config()
        retention_days = int(cfg.get("exfil_retention_days", 0) or 0)
    if retention_days <= 0:
        return {"enabled": False, "rows": 0, "files": 0}

    from . import database as db
    from .state import exfil_events, get_exfil_dir

    cutoff = int(time.time()) - retention_days * 86400
    conn = await db.get_db()
    rows = await conn.execute_fetchall(
        "SELECT id, data_json FROM live_events WHERE type = 'exfil' AND ts < ?",
        (cutoff,))
    if not rows:
        return {"enabled": True, "rows": 0, "files": 0}

    base = get_exfil_dir().resolve()
    removed_ids: list[int] = []
    removed_files = 0

    for row in rows:
        try:
            ev = json.loads(row["data_json"])
        except Exception:
            ev = {}
        rel_path = (ev.get("rel_path") or "").lstrip("/")
        if rel_path and not ev.get("spoke_id"):
            target = (base / rel_path).resolve()
            if target.is_relative_to(base) and target.is_file():
                try:
                    await asyncio.to_thread(target.unlink)
                    removed_files += 1
                except OSError:
                    pass
        removed_ids.append(row["id"])

    for i in range(0, len(removed_ids), 200):
        chunk = removed_ids[i:i + 200]
        placeholders = ",".join("?" for _ in chunk)
        await conn.execute(f"DELETE FROM live_events WHERE id IN ({placeholders})", chunk)
    await conn.commit()

    # Drop the same rows from the in-memory feed the UI reads.
    if removed_ids:
        drop = set(removed_ids)
        exfil_events[:] = [e for e in exfil_events if e.get("id") not in drop]

    return {"enabled": True, "rows": len(removed_ids), "files": removed_files,
            "cutoff": cutoff, "retention_days": retention_days}


def empty_session_dirs(base: Path) -> int:
    """Remove session folders that no longer hold any file. Returns the count."""
    removed = 0
    try:
        for d in base.iterdir():
            if not d.is_dir():
                continue
            try:
                next(d.iterdir())
            except StopIteration:
                try:
                    d.rmdir()
                    removed += 1
                except OSError:
                    pass
    except OSError:
        return removed
    return removed
