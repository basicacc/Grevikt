"""Helpers that several database modules share.

The connection itself stays in `backend/database.py`, because tests and
startup code reach for `database._db`; this module borrows it.
"""

import asyncio
import json
import time
import uuid
from pathlib import Path

from ..database import DB_PATH, get_db, new_id  # noqa: F401


# ── Helpers ──

async def load_build_token_map() -> dict[str, str]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT build_token, user_id FROM builds WHERE build_token IS NOT NULL")
    return {r["build_token"]: r["user_id"] for r in rows}


async def load_sign_key_map() -> dict[str, str]:
    """Return {build_token: server_sign_privkey_pem} for all builds that have a sign key."""
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT build_token, server_sign_privkey_pem FROM builds "
        "WHERE build_token IS NOT NULL AND server_sign_privkey_pem IS NOT NULL AND server_sign_privkey_pem != ''"
    )
    return {r["build_token"]: r["server_sign_privkey_pem"] for r in rows}


async def is_license_active(user_id: str) -> bool:
    from .licenses import get_license_for_user
    lic = await get_license_for_user(user_id)
    if not lic:
        return False
    if lic["revoked"]:
        return False
    import time
    if lic["expires_at"] and time.time() > lic["expires_at"]:
        return False
    return True


