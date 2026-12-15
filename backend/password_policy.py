"""
Configurable password policy enforcement.

Policy is stored in admin_alerts table as alert_type='password_policy'.
"""

import json
import re
import time

DEFAULT_POLICY = {
    "min_length": 8,
    "require_uppercase": True,
    "require_lowercase": True,
    "require_digit": True,
    "require_special": False,
    "max_age_days": 0,
    "reuse_prevention": 0,
    "force_change_on_create": False,
}

_cached_policy: dict | None = None
_cached_at: float = 0


async def get_policy() -> dict:
    global _cached_policy, _cached_at
    now = time.time()
    if _cached_policy and now - _cached_at < 60:
        return _cached_policy

    from . import database as db
    alerts = await db.get_admin_alerts()
    for a in alerts:
        if a["alert_type"] == "password_policy" and a.get("enabled"):
            try:
                conf = json.loads(a["config_json"]) if isinstance(a["config_json"], str) else a["config_json"]
                _cached_policy = {**DEFAULT_POLICY, **conf}
                _cached_at = now
                return _cached_policy
            except Exception:
                pass
    _cached_policy = {**DEFAULT_POLICY}
    _cached_at = now
    return _cached_policy


def invalidate_cache():
    global _cached_policy, _cached_at
    _cached_policy = None
    _cached_at = 0


def validate_password(password: str, policy: dict) -> list[str]:
    errors = []
    min_len = policy.get("min_length", 8)
    if len(password) < min_len:
        errors.append(f"Must be at least {min_len} characters")
    if policy.get("require_uppercase") and not re.search(r"[A-Z]", password):
        errors.append("Must contain an uppercase letter")
    if policy.get("require_lowercase") and not re.search(r"[a-z]", password):
        errors.append("Must contain a lowercase letter")
    if policy.get("require_digit") and not re.search(r"\d", password):
        errors.append("Must contain a digit")
    if policy.get("require_special") and not re.search(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>/?~`]", password):
        errors.append("Must contain a special character")
    return errors


async def check_reuse(user_id: str, password: str, policy: dict) -> bool:
    reuse_count = policy.get("reuse_prevention", 0)
    if reuse_count <= 0:
        return True
    from . import database as db
    from .auth import check_password
    conn = await db.get_db()
    rows = await conn.execute_fetchall(
        "SELECT password_hash FROM password_history WHERE user_id = ? "
        "ORDER BY created_at DESC LIMIT ?", (user_id, reuse_count))
    for r in rows:
        if check_password(password, r["password_hash"]):
            return False
    return True


async def record_password(user_id: str, password_hash: str):
    from . import database as db
    conn = await db.get_db()
    rid = db.new_id()
    now = int(time.time())
    await conn.execute(
        "INSERT INTO password_history (id, user_id, password_hash, created_at) "
        "VALUES (?, ?, ?, ?)", (rid, user_id, password_hash, now))
    await conn.commit()


def is_password_expired(user: dict, policy: dict) -> bool:
    max_age = policy.get("max_age_days", 0)
    if max_age <= 0:
        return False
    changed_at = user.get("password_changed_at", 0) or user.get("created_at", 0)
    if not changed_at:
        return False
    age_days = (time.time() - changed_at) / 86400
    return age_days > max_age
