"""Database helpers: permissions."""

import json
import time

from ..database import get_db


# ── User Permissions ──

DEFAULT_PERMISSIONS = {
    "modules": {"allowed": [], "blocked": []},
    "forced_modules": [],
    "forced_obfuscation": {},
    "max_builds": 0,
    "max_sessions": 0,
    "allowed_targets": {"os": [], "arch": []},
    "allowed_transports": [],
    "forced_transport": None,
    "allowed_formats": [],
    "allowed_entry_points": [],
    "can_use_trojan": True,
    "can_use_crypter": True,
    "can_use_disguise": True,
    "can_use_remote_desktop": True,
    "can_use_delivery": True,
    "can_use_badusb": True,
    "can_use_playbooks": True,
    "can_use_scheduler": True,
    "forced_kill_date": None,
    "forced_sleep_min": 0,
    "forced_jitter_min": 0,
    "can_send_commands": True,
    "blocked_commands": [],
    "can_upgrade_sessions": True,
    "can_use_bulk_commands": False,
    "max_exfil_size_mb": 0,
    "exfil_archive_threshold_gb": 0,
    "max_api_calls_per_day": 0,
    "exfil_channels": [],
    "can_create_gates": True,
    "allowed_gate_transports": [],
    "allowed_gate_ports": [],
    "allowed_listener_ports": [],
    "msf_enabled": False,
}

TIER_LIMITS = {
    "starter": {
        "max_builds": 20,
        "max_sessions": 10,
        "max_exfil_size_mb": 1024,
        "exfil_archive_threshold_gb": 1,
        "max_api_calls_per_day": 1000,
    },
    "basic": {
        "max_builds": 75,
        "max_sessions": 30,
        "max_exfil_size_mb": 5120,
        "exfil_archive_threshold_gb": 2,
        "max_api_calls_per_day": 5000,
    },
    "pro": {
        "max_builds": 300,
        "max_sessions": 150,
        "max_exfil_size_mb": 20480,
        "exfil_archive_threshold_gb": 10,
        "max_api_calls_per_day": 25000,
    },
    "elite": {
        "max_builds": 2000,
        "max_sessions": 500,
        "max_exfil_size_mb": 102400,
        "exfil_archive_threshold_gb": 25,
        "max_api_calls_per_day": 100000,
    },
}
TIER_LIMITS["standard"] = TIER_LIMITS["basic"]
TIER_LIMITS["enterprise"] = TIER_LIMITS["elite"]


def _mk_tpl(os_list, formats, transports, blocked_mods, *, trojan=True, crypter=True,
             remote_desktop=True, disguise=True, delivery=True, badusb=True, android_mods=False,
             forced_obfuscation=None):
    """Build a fully-specified permission template."""
    modules_allowed = (
        ["shell", "recon", "file_exfil", "screenshot", "audio",
         "keylogger", "sms", "camera", "location", "selfdestruct"]
        if android_mods else []
    )
    return {
        "allowed_targets": {"os": os_list, "arch": ["x64", "x86"] if "android" not in os_list or len(os_list) > 1 else ["x64"]},
        "allowed_formats": formats,
        "allowed_transports": transports,
        "modules": {"allowed": modules_allowed, "blocked": blocked_mods},
        "can_use_trojan": trojan,
        "can_use_crypter": crypter,
        "can_use_disguise": disguise,
        "can_use_remote_desktop": remote_desktop,
        "can_use_delivery": delivery,
        "can_use_badusb": badusb,
        "can_use_playbooks": True,
        "can_use_scheduler": True,
        "can_send_commands": True,
        "can_upgrade_sessions": True,
        "can_use_bulk_commands": True,
        "can_create_gates": True,
        "max_builds": 0,
        "max_sessions": 0,
        "max_exfil_size_mb": 0,
        "max_api_calls_per_day": 0,
        "forced_sleep_min": 0,
        "forced_jitter_min": 0,
        "forced_transport": None,
        "forced_kill_date": None,
        "forced_modules": [],
        "forced_obfuscation": forced_obfuscation if forced_obfuscation is not None else {},
        "blocked_commands": [],
        "exfil_channels": [],
        "allowed_gate_transports": [],
        "allowed_gate_ports": [],
        "allowed_listener_ports": [],
    }


_WIN_MODS_BLOCKED  = ["sms", "camera", "location"]          # Android-only
_LIN_MODS_BLOCKED  = ["sms", "camera", "location", "webcam", "loader"]  # Android-only + Windows PE tools
_ANDR_MODS_BLOCKED = []                                      # handled via allowed list
_WLIN_MODS_BLOCKED = ["sms", "camera", "location"]
_WAND_MODS_BLOCKED = []
_LAND_MODS_BLOCKED = ["webcam", "loader"]
_ALL_MODS_BLOCKED  = []

PERM_TEMPLATES = {
    "windows_only": _mk_tpl(
        ["windows"], ["exe", "dll", "shellcode"],
        ["http", "tcp", "ws", "dns", "smb"], _WIN_MODS_BLOCKED,
        trojan=True, crypter=True, remote_desktop=True, disguise=True,
        delivery=True, badusb=True,
        forced_obfuscation={"api_hashing": True, "ollvm": True, "cfg_flatten": True, "bogus_cf": True, "substitution": True, "string_obf": True, "vm_protect": True},
    ),
    "linux_only": _mk_tpl(
        ["linux"], ["elf", "shellcode"],
        ["http", "tcp", "ws", "dns"], _LIN_MODS_BLOCKED,
        trojan=False, crypter=False, remote_desktop=False, disguise=True,
        delivery=True, badusb=True,
    ),
    "android_only": _mk_tpl(
        ["android"], ["apk"],
        ["http", "ws"], _ANDR_MODS_BLOCKED,
        trojan=False, crypter=False, remote_desktop=False, disguise=False,
        delivery=False, badusb=False, android_mods=True,
    ),
    "windows_linux": _mk_tpl(
        ["windows", "linux"], ["exe", "dll", "shellcode", "elf"],
        ["http", "tcp", "ws", "dns", "smb"], _WLIN_MODS_BLOCKED,
        trojan=True, crypter=True, remote_desktop=True, disguise=True,
        delivery=True, badusb=True,
        forced_obfuscation={"api_hashing": True, "ollvm": True, "cfg_flatten": True, "bogus_cf": True, "substitution": True, "string_obf": True, "vm_protect": True},
    ),
    "windows_android": _mk_tpl(
        ["windows", "android"], ["exe", "dll", "shellcode", "apk"],
        ["http", "tcp", "ws", "dns", "smb"], _WAND_MODS_BLOCKED,
        trojan=True, crypter=True, remote_desktop=True, disguise=True,
        delivery=True, badusb=True,
        forced_obfuscation={"api_hashing": True, "ollvm": True, "cfg_flatten": True, "bogus_cf": True, "substitution": True, "string_obf": True, "vm_protect": True},
    ),
    "linux_android": _mk_tpl(
        ["linux", "android"], ["elf", "shellcode", "apk"],
        ["http", "tcp", "ws", "dns"], _LAND_MODS_BLOCKED,
        trojan=False, crypter=False, remote_desktop=False, disguise=True,
        delivery=True, badusb=True,
    ),
    "all_platforms": _mk_tpl(
        [], [],
        [], _ALL_MODS_BLOCKED,
        trojan=True, crypter=True, remote_desktop=True, disguise=True,
        delivery=True, badusb=True,
        forced_obfuscation={"api_hashing": True, "ollvm": True, "cfg_flatten": True, "bogus_cf": True, "substitution": True, "string_obf": True, "vm_protect": True},
    ),
}


def _deep_merge(base: dict, overrides: dict) -> dict:
    result = {**base}
    for k, v in overrides.items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def get_default_permissions(tier: str = "basic", template: str = "") -> dict:
    base = {**DEFAULT_PERMISSIONS}
    if template and template in PERM_TEMPLATES:
        base = _deep_merge(base, PERM_TEMPLATES[template])
    elif tier in PERM_TEMPLATES:
        # backward compat: tier was previously used as template name
        base = _deep_merge(base, PERM_TEMPLATES[tier])
    limits = TIER_LIMITS.get(tier, TIER_LIMITS["basic"])
    return _deep_merge(base, limits)


async def get_user_permissions(user_id: str) -> dict:
    from .groups import get_user_groups
    from .licenses import get_license_for_user
    db = await get_db()
    lic = await get_license_for_user(user_id)
    tier = lic["tier"] if lic else "basic"
    template = (lic.get("template") or "") if lic else ""
    base = get_default_permissions(tier, template)

    groups = await get_user_groups(user_id)
    for g in groups:
        if g.get("permissions"):
            base = _deep_merge(base, g["permissions"])

    rows = await db.execute_fetchall(
        "SELECT permissions_json FROM user_permissions WHERE user_id = ?", (user_id,))
    if rows:
        stored = json.loads(rows[0]["permissions_json"])
        return _deep_merge(base, stored)
    return base


async def get_user_permissions_raw(user_id: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM user_permissions WHERE user_id = ?", (user_id,))
    if not rows:
        return None
    row = dict(rows[0])
    row["permissions"] = json.loads(row["permissions_json"])
    return row


async def set_user_permissions(user_id: str, permissions: dict, updated_by: str = None):
    db = await get_db()
    now = int(time.time())
    pj = json.dumps(permissions)
    await db.execute(
        "INSERT INTO user_permissions (user_id, permissions_json, updated_at, updated_by) "
        "VALUES (?, ?, ?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET permissions_json = ?, updated_at = ?, updated_by = ?",
        (user_id, pj, now, updated_by, pj, now, updated_by))
    await db.commit()


async def update_user_permissions(user_id: str, updates: dict, updated_by: str = None):
    raw = await get_user_permissions_raw(user_id)
    current = raw["permissions"] if raw else {}
    merged = _deep_merge(current, updates)
    await set_user_permissions(user_id, merged, updated_by)
    return await get_user_permissions(user_id)
    return current


async def delete_user_permissions(user_id: str):
    db = await get_db()
    await db.execute("DELETE FROM user_permissions WHERE user_id = ?", (user_id,))
    await db.commit()


async def list_user_permissions() -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT up.*, u.username FROM user_permissions up "
        "JOIN users u ON up.user_id = u.id ORDER BY up.updated_at DESC")
    result = []
    for r in rows:
        d = dict(r)
        d["permissions"] = json.loads(d["permissions_json"])
        result.append(d)
    return result


async def create_gate(gate_id: str, user_id: str, token: str,
                      name: str = "", transports_json: str = '["tcp","http"]',
                      listen_port: int = 443, host: str = "") -> None:
    db = await get_db()
    await db.execute(
        "INSERT INTO gates (id, user_id, token, name, transports_json, listen_port, host, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (gate_id, user_id, token, name, transports_json, listen_port, host, int(time.time())))
    await db.commit()


async def set_gate_host(gate_id: str, user_id: str, host: str,
                        listen_port: int | None = None) -> bool:
    """Store the address the implant dials for this gate. Owner only."""
    db = await get_db()
    if listen_port is None:
        cur = await db.execute(
            "UPDATE gates SET host = ? WHERE id = ? AND user_id = ?", (host, gate_id, user_id))
    else:
        cur = await db.execute(
            "UPDATE gates SET host = ?, listen_port = ? WHERE id = ? AND user_id = ?",
            (host, int(listen_port), gate_id, user_id))
    await db.commit()
    return bool(cur.rowcount)


async def get_gate_by_token(token: str) -> dict | None:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM gates WHERE token = ?", (token,))
    if not rows:
        return None
    gate = dict(rows[0])
    await db.execute("UPDATE gates SET last_seen = ? WHERE id = ?",
                     (int(time.time()), gate["id"]))
    await db.commit()
    return gate


async def get_gates_for_user(user_id: str) -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall(
        "SELECT * FROM gates WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
    return [dict(r) for r in rows]


async def get_all_gates() -> list[dict]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT * FROM gates ORDER BY created_at DESC")
    return [dict(r) for r in rows]


async def delete_gate(gate_id: str) -> None:
    db = await get_db()
    await db.execute("DELETE FROM gates WHERE id = ?", (gate_id,))
    await db.commit()


async def get_all_gate_tokens() -> set[str]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT token FROM gates")
    return {r["token"] for r in rows}


async def get_gate_token_to_id_map() -> dict[str, str]:
    db = await get_db()
    rows = await db.execute_fetchall("SELECT id, token FROM gates")
    return {r["token"]: r["id"] for r in rows}


