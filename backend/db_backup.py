"""
Database backup and restore.
Backups are SQLite .backup() copies stored as zip in data/backups/.
"""

import asyncio
import shutil
import sqlite3
import time
import zipfile

from .database import DB_PATH

BACKUP_DIR = DB_PATH.parent / "backups"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

MAX_BACKUPS = 30


def _backup_filename(tag: str = "manual") -> str:
    ts = time.strftime("%Y%m%d_%H%M%S")
    return f"grevikt_backup_{ts}_{tag}.zip"


async def create_backup(tag: str = "manual") -> dict:
    fname = _backup_filename(tag)
    zip_path = BACKUP_DIR / fname

    def _do():
        src = sqlite3.connect(str(DB_PATH))
        tmp = BACKUP_DIR / f"_tmp_{fname}.db"
        dst = sqlite3.connect(str(tmp))
        src.backup(dst)
        dst.close()
        src.close()
        with zipfile.ZipFile(str(zip_path), "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(str(tmp), "grevikt.db")
        tmp.unlink(missing_ok=True)

    await asyncio.to_thread(_do)

    stat = zip_path.stat()
    return {
        "filename": fname,
        "size": stat.st_size,
        "created_at": int(stat.st_mtime),
    }


async def restore_backup(filename: str) -> bool:
    zip_path = BACKUP_DIR / filename
    if not zip_path.exists() or not zip_path.name.endswith(".zip"):
        return False

    from .state import get_exfil_dir, get_payload_dir
    exfil_dir = get_exfil_dir()
    payload_dir = get_payload_dir()
    output_dir = DB_PATH.parent.parent / "output"

    def _do():
        with zipfile.ZipFile(str(zip_path), "r") as zf:
            names = zf.namelist()

            # Full backups store the DB at db/grevikt.db; DB-only at root level
            is_full = "db/grevikt.db" in names
            db_name = "db/grevikt.db" if is_full else next(
                (n for n in names if n.endswith(".db")), None)
            if not db_name:
                raise ValueError("No .db file in backup")

            # Restore DB
            tmp = BACKUP_DIR / "_restore_tmp.db"
            with zf.open(db_name) as src, open(str(tmp), "wb") as dst:
                shutil.copyfileobj(src, dst)
            conn = sqlite3.connect(str(tmp))
            conn.execute("SELECT count(*) FROM users")
            conn.close()
            bak = DB_PATH.with_suffix(".db.pre_restore")
            shutil.copy2(str(DB_PATH), str(bak))
            shutil.move(str(tmp), str(DB_PATH))

            if is_full:
                dir_map = {
                    "exfil/": exfil_dir,
                    "payloads/": payload_dir,
                    "output/": output_dir,
                }
                for prefix, target_dir in dir_map.items():
                    members = [n for n in names if n.startswith(prefix) and not n.endswith("/")]
                    if not members:
                        continue
                    if target_dir.exists():
                        shutil.rmtree(str(target_dir))
                    target_dir.mkdir(parents=True, exist_ok=True)
                    for member in members:
                        rel = member[len(prefix):]
                        dest = target_dir / rel
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        with zf.open(member) as src, open(str(dest), "wb") as dst:
                            shutil.copyfileobj(src, dst)

    await asyncio.to_thread(_do)
    return True


async def restore_from_bytes(data: bytes, filename: str = "upload.zip") -> bool:
    tmp_zip = BACKUP_DIR / f"_upload_{int(time.time())}.zip"
    tmp_zip.write_bytes(data)
    try:
        result = await restore_backup(tmp_zip.name)
        return result
    finally:
        tmp_zip.unlink(missing_ok=True)


async def create_full_backup(tag: str = "manual") -> dict:
    from .state import get_exfil_dir, get_payload_dir
    exfil_dir = get_exfil_dir()
    payload_dir = get_payload_dir()
    output_dir = DB_PATH.parent.parent / "output"

    ts = time.strftime("%Y%m%d_%H%M%S")
    fname = f"grevikt_full_{ts}_{tag}.zip"
    zip_path = BACKUP_DIR / fname

    def _do():
        src = sqlite3.connect(str(DB_PATH))
        tmp = BACKUP_DIR / f"_tmp_{fname}.db"
        dst = sqlite3.connect(str(tmp))
        src.backup(dst)
        dst.close()
        src.close()
        try:
            with zipfile.ZipFile(str(zip_path), "w", zipfile.ZIP_DEFLATED) as zf:
                zf.write(str(tmp), "db/grevikt.db")
                for root_dir, arc_prefix in [
                    (exfil_dir, "exfil"),
                    (payload_dir, "payloads"),
                    (output_dir, "output"),
                ]:
                    if root_dir and root_dir.exists():
                        for p in root_dir.rglob("*"):
                            if p.is_file():
                                zf.write(str(p), f"{arc_prefix}/{p.relative_to(root_dir)}")
        finally:
            tmp.unlink(missing_ok=True)

    await asyncio.to_thread(_do)
    stat = zip_path.stat()
    return {"filename": fname, "size": stat.st_size, "created_at": int(stat.st_mtime), "full": True}


def list_backups() -> list[dict]:
    backups = []
    for p in sorted(BACKUP_DIR.glob("grevikt_*.zip"), reverse=True):
        stat = p.stat()
        backups.append({
            "filename": p.name,
            "size": stat.st_size,
            "created_at": int(stat.st_mtime),
            "full": p.name.startswith("grevikt_full_"),
        })
    return backups


def delete_backup(filename: str) -> bool:
    p = BACKUP_DIR / filename
    if p.exists() and p.name.startswith("grevikt_") and p.name.endswith(".zip"):
        p.unlink()
        return True
    return False


def prune_old_backups():
    backups = sorted(BACKUP_DIR.glob("grevikt_backup_*_auto.zip"), reverse=True)
    for old in backups[MAX_BACKUPS:]:
        old.unlink(missing_ok=True)


async def apply_retention_policy(keep_count: int = 30, max_age_days: int = 0) -> dict:
    """Delete backups that exceed keep_count or are older than max_age_days. Returns pruned count."""
    now = time.time()

    def _do() -> int:
        all_backups = sorted(
            BACKUP_DIR.glob("grevikt_*.zip"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        to_delete: set = set()

        if max_age_days > 0:
            cutoff = now - max_age_days * 86400
            for p in all_backups:
                if p.stat().st_mtime < cutoff:
                    to_delete.add(p)

        if keep_count > 0 and len(all_backups) > keep_count:
            for p in all_backups[keep_count:]:
                to_delete.add(p)

        for p in to_delete:
            p.unlink(missing_ok=True)
        return len(to_delete)

    pruned = await asyncio.to_thread(_do)
    return {"pruned": pruned}


async def periodic_auto_backup():
    while True:
        try:
            await asyncio.sleep(86400)
            await create_backup("auto")
            prune_old_backups()
            print(f"[+] Auto backup created, {len(list_backups())} total")
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"[!] Auto backup failed: {e}")
            await asyncio.sleep(3600)
