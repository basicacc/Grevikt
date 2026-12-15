"""
Permission schema validation and query helpers.

All permission checks go through this module. The schema is defined in
database.py (DEFAULT_PERMISSIONS / TIER_DEFAULTS); this module validates
stored JSON against the schema and provides fast query methods used by
build-time and runtime enforcement.

Semantics:
  - Empty list [] or 0 means "no restriction" (unlimited / all allowed).
  - Non-empty list means "only these are allowed".
  - modules.blocked always takes precedence over modules.allowed.
  - forced_* values override user choices (cannot be turned off).
"""

import time
from . import database as db


VALID_KEYS = set(db.DEFAULT_PERMISSIONS.keys())

BOOL_KEYS = {
    "can_use_trojan", "can_use_crypter", "can_use_disguise",
    "can_use_remote_desktop", "can_use_delivery",
    "can_use_badusb", "can_use_playbooks", "can_use_scheduler",
    "can_send_commands", "can_upgrade_sessions", "can_use_bulk_commands",
    "can_create_gates", "msf_enabled",
}

INT_KEYS = {
    "max_builds", "max_sessions",
    "forced_sleep_min", "forced_jitter_min", "max_exfil_size_mb",
    "max_api_calls_per_day",
}

LIST_KEYS = {
    "forced_modules", "allowed_transports", "allowed_formats",
    "allowed_entry_points", "blocked_commands",
    "exfil_channels", "allowed_gate_transports", "allowed_gate_ports",
    "allowed_listener_ports",
}

DICT_KEYS = {
    "modules", "forced_obfuscation", "allowed_targets",
}

NULLABLE_KEYS = {
    "forced_transport", "forced_kill_date",
}


def validate_permissions(perms: dict) -> list[str]:
    errors = []
    for key in perms:
        if key not in VALID_KEYS:
            errors.append(f"Unknown permission key: {key}")

    for key in BOOL_KEYS:
        if key in perms and not isinstance(perms[key], bool):
            errors.append(f"{key} must be bool, got {type(perms[key]).__name__}")

    for key in INT_KEYS:
        if key in perms:
            if not isinstance(perms[key], int) or isinstance(perms[key], bool):
                errors.append(f"{key} must be int, got {type(perms[key]).__name__}")
            elif perms[key] < 0:
                errors.append(f"{key} must be >= 0")

    for key in LIST_KEYS:
        if key in perms and not isinstance(perms[key], list):
            errors.append(f"{key} must be list, got {type(perms[key]).__name__}")

    for key in DICT_KEYS:
        if key in perms and not isinstance(perms[key], dict):
            errors.append(f"{key} must be dict, got {type(perms[key]).__name__}")

    if "modules" in perms and isinstance(perms["modules"], dict):
        m = perms["modules"]
        if "allowed" in m and not isinstance(m["allowed"], list):
            errors.append("modules.allowed must be list")
        if "blocked" in m and not isinstance(m["blocked"], list):
            errors.append("modules.blocked must be list")

    if "allowed_targets" in perms and isinstance(perms["allowed_targets"], dict):
        t = perms["allowed_targets"]
        if "os" in t and not isinstance(t["os"], list):
            errors.append("allowed_targets.os must be list")
        if "arch" in t and not isinstance(t["arch"], list):
            errors.append("allowed_targets.arch must be list")

    if "forced_modules" in perms and isinstance(perms["forced_modules"], list):
        for i, fm in enumerate(perms["forced_modules"]):
            if not isinstance(fm, dict):
                errors.append(f"forced_modules[{i}] must be dict")
            elif "name" not in fm:
                errors.append(f"forced_modules[{i}] missing 'name'")

    if "forced_kill_date" in perms and perms["forced_kill_date"] is not None:
        if not isinstance(perms["forced_kill_date"], str):
            errors.append("forced_kill_date must be string (ISO date) or null")

    if "forced_transport" in perms and perms["forced_transport"] is not None:
        if not isinstance(perms["forced_transport"], str):
            errors.append("forced_transport must be string or null")

    return errors


def is_module_allowed(perms: dict, module_name: str) -> bool:
    modules = perms.get("modules", {})
    blocked = modules.get("blocked", [])
    if blocked and module_name in blocked:
        return False
    allowed = modules.get("allowed", [])
    if allowed and module_name not in allowed:
        return False
    return True


def get_blocked_modules(perms: dict, requested: list[str]) -> list[str]:
    return [m for m in requested if not is_module_allowed(perms, m)]


def is_command_allowed(perms: dict, command: str) -> bool:
    if not perms.get("can_send_commands", True):
        return False
    blocked = perms.get("blocked_commands", [])
    if blocked and command in blocked:
        return False
    return True


def is_target_allowed(perms: dict, os_name: str, arch: str) -> bool:
    targets = perms.get("allowed_targets", {})
    allowed_os = targets.get("os", [])
    if allowed_os and os_name not in allowed_os:
        return False
    allowed_arch = targets.get("arch", [])
    if allowed_arch and arch not in allowed_arch:
        return False
    return True


def is_transport_allowed(perms: dict, transport: str) -> bool:
    allowed = perms.get("allowed_transports", [])
    if not allowed:
        return True
    return transport in allowed


def is_format_allowed(perms: dict, fmt: str) -> bool:
    allowed = perms.get("allowed_formats", [])
    if not allowed:
        return True
    return fmt in allowed


def check_build_count(perms: dict, total_builds: int, today_builds: int = 0) -> str | None:
    max_total = perms.get("max_builds", 0)
    if max_total > 0 and total_builds >= max_total:
        return f"Build limit reached ({max_total} total)"
    return None


def check_session_count(perms: dict, total_sessions: int, build_sessions: int = 0) -> str | None:
    max_total = perms.get("max_sessions", 0)
    if max_total > 0 and total_sessions >= max_total:
        return f"Session limit reached ({max_total} total)"
    return None


def apply_forced_settings(perms: dict, config: dict) -> dict:
    forced_transport = perms.get("forced_transport")
    if forced_transport:
        config["transport"] = forced_transport

    forced_kill = perms.get("forced_kill_date")
    if forced_kill:
        config["kill_date"] = forced_kill

    forced_sleep = perms.get("forced_sleep_min", 0)
    if forced_sleep > 0:
        current = config.get("sleep_interval", 0)
        if current < forced_sleep:
            config["sleep_interval"] = forced_sleep

    forced_jitter = perms.get("forced_jitter_min", 0)
    if forced_jitter > 0:
        current = config.get("jitter_percent", 0)
        if current < forced_jitter:
            config["jitter_percent"] = forced_jitter

    return config


def apply_forced_modules(perms: dict, capabilities: list[dict]) -> list[dict]:
    forced = perms.get("forced_modules", [])
    if not forced:
        return capabilities

    existing_names = {c["name"] for c in capabilities}
    for fm in forced:
        name = fm.get("name")
        if not name:
            continue
        if name in existing_names:
            for c in capabilities:
                if c["name"] == name:
                    c.update(fm.get("config", {}))
                    c["_forced"] = True
                    break
        else:
            cap = {"name": name, "_forced": True}
            cap.update(fm.get("config", {}))
            capabilities.append(cap)

    return capabilities


def apply_forced_obfuscation(perms: dict, obfuscation: dict) -> dict:
    forced = perms.get("forced_obfuscation", {})
    for key, val in forced.items():
        obfuscation[key] = val
    return obfuscation


def check_feature_permission(perms: dict, feature: str) -> bool:
    feature_map = {
        "trojan": "can_use_trojan",
        "crypter": "can_use_crypter",
        "disguise": "can_use_disguise",
        "remote_desktop": "can_use_remote_desktop",
        "delivery": "can_use_delivery",
        "badusb": "can_use_badusb",
        "playbooks": "can_use_playbooks",
        "scheduler": "can_use_scheduler",
        "bulk_commands": "can_use_bulk_commands",
        "upgrade_sessions": "can_upgrade_sessions",
    }
    key = feature_map.get(feature, f"can_use_{feature}")
    return perms.get(key, True)


async def get_build_counts(user_id: str) -> tuple[int, int]:
    builds = await db.get_builds_for_user(user_id)
    total = len(builds)
    today_start = int(time.time()) - (int(time.time()) % 86400)
    today = sum(1 for b in builds if b.get("created_at", 0) >= today_start)
    return total, today


async def get_session_counts(user_id: str, build_id: str = None) -> tuple[int, int]:
    conn = await db.get_db()
    rows = await conn.execute_fetchall(
        "SELECT COUNT(*) as cnt FROM sessions WHERE user_id = ?", (user_id,))
    total = rows[0]["cnt"] if rows else 0
    build_count = 0
    if build_id:
        rows = await conn.execute_fetchall(
            "SELECT COUNT(*) as cnt FROM sessions WHERE build_id = ?", (build_id,))
        build_count = rows[0]["cnt"] if rows else 0
    return total, build_count
