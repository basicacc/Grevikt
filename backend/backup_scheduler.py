"""
Cron-based backup scheduler.

Reads backup_schedule_* fields from server_config every 60 seconds.
When enabled, computes the next cron fire time and sleeps until then,
then runs a db or full backup and updates backup_schedule_last_run.
"""

import asyncio
import datetime
import logging
import time

log = logging.getLogger("grevikt.backup_scheduler")


def _matches(field: str, value: int) -> bool:
    if field == "*":
        return True
    if field.startswith("*/"):
        step = int(field[2:])
        return value % step == 0
    if "," in field:
        return value in {int(x) for x in field.split(",")}
    if "-" in field:
        a, b = field.split("-", 1)
        return int(a) <= value <= int(b)
    return int(field) == value


def next_cron_ts(cron: str, after: float | None = None) -> float:
    """Return next UTC Unix timestamp when `cron` fires, strictly after `after`."""
    parts = cron.strip().split()
    if len(parts) != 5:
        raise ValueError(f"Invalid cron: {cron!r}")
    f_min, f_hour, f_dom, f_mon, f_dow = parts

    base = after if after is not None else time.time()
    # Advance to the next whole minute
    dt = datetime.datetime.utcfromtimestamp(base).replace(second=0, microsecond=0)
    dt += datetime.timedelta(minutes=1)

    for _ in range(527_040):  # max 366 days * 1440 min
        # cron dow: 0=Sunday..6=Saturday; Python isoweekday: Mon=1..Sun=7
        dow = dt.isoweekday() % 7  # 0=Sunday, 1=Monday, ..., 6=Saturday
        if (
            _matches(f_mon, dt.month)
            and _matches(f_dom, dt.day)
            and _matches(f_dow, dow)
            and _matches(f_hour, dt.hour)
            and _matches(f_min, dt.minute)
        ):
            return dt.timestamp()
        dt += datetime.timedelta(minutes=1)

    raise RuntimeError("No cron match found in 366 days")


async def run_scheduler() -> None:
    """Asyncio task — runs for the lifetime of the server."""
    while True:
        try:
            from .server_config import get_config
            cfg = await get_config()

            if not cfg.get("backup_schedule_enabled"):
                await asyncio.sleep(60)
                continue

            cron = cfg.get("backup_schedule_cron", "0 3 * * *")
            backup_type = cfg.get("backup_schedule_type", "db")
            last_run = float(cfg.get("backup_schedule_last_run") or 0)

            try:
                next_ts = next_cron_ts(cron, after=max(last_run, time.time() - 1))
            except Exception as e:
                log.warning("bad cron expression %r: %s", cron, e)
                await asyncio.sleep(60)
                continue

            delay = next_ts - time.time()
            if delay > 60:
                # Sleep at most 60s so we re-check config changes
                await asyncio.sleep(60)
                continue

            if delay > 0:
                await asyncio.sleep(delay)

            # Double-check still enabled after waking
            from .server_config import get_config as _gc, invalidate_cache
            invalidate_cache()
            cfg2 = await _gc()
            if not cfg2.get("backup_schedule_enabled"):
                continue

            log.info("Scheduled backup starting (cron=%s type=%s)", cron, backup_type)
            try:
                from .db_backup import create_backup, create_full_backup, prune_old_backups
                if backup_type == "full":
                    result = await create_full_backup("scheduled")
                else:
                    result = await create_backup("scheduled")
                prune_old_backups()
                log.info("Scheduled backup done: %s", result.get("filename"))
                from .server_config import update_config_keys
                await update_config_keys(backup_schedule_last_run=int(time.time()))
            except Exception as e:
                log.error("Scheduled backup failed: %s", e)

        except asyncio.CancelledError:
            break
        except Exception as e:
            log.error("backup_scheduler error: %s", e)
            await asyncio.sleep(60)
