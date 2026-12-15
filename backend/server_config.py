"""
Server configuration stored in DB, editable via admin UI.
Falls back to env vars / defaults when no DB config exists.
"""

import json
import os
import time

DEFAULTS = {
    "server_domain": os.environ.get("SERVER_DOMAIN", ""),
    "decoy_url": os.environ.get("DECOY_URL", "https://www.google.com"),
    "access_token_expire_min": 15,
    "refresh_token_expire_days": 7,
    "max_upload_mb": 100,
    "exfil_dir": str(os.environ.get("EXFIL_DIR", "")),
    "payload_dir": str(os.environ.get("PAYLOAD_DIR", "")),
    "output_dir": str(os.environ.get("OUTPUT_DIR", "")),
    "dns_default_port": 5353,
    "dns_listen_port": int(os.environ.get("GREVIKT_DNS_PORT", 5353)),
    "dns_domain": os.environ.get("GREVIKT_DNS_DOMAIN", "c2.example.com"),
    "smb_default_port": 4455,
    "http_listener_port": 8443,
    "registration_enabled": False,
    "maintenance_mode": False,
    "maintenance_message": "",
    # SMTP / email
    "smtp_enabled": False,
    "smtp_host": "",
    "smtp_port": 587,
    "smtp_user": "",
    "smtp_pass": "",
    "smtp_from": "",
    "smtp_use_ssl": False,
    "require_email_verification": False,
    "audit_retention_days": 0,
    "audit_archive_before_delete": True,
    # Exfil retention: 0 keeps everything. A positive value deletes exfil rows
    # and their files once they are that many days old.
    "exfil_retention_days": 0,
    "msf_path": os.environ.get("MSF_PATH", "/opt/metasploit"),
    # Backup schedule
    "backup_schedule_enabled": False,
    "backup_schedule_cron": "0 3 * * *",
    "backup_schedule_type": "db",
    "backup_schedule_last_run": 0,
    # Backup retention
    "backup_keep_count": 30,
    "backup_max_age_days": 0,
    # Authenticode code signing (Windows PE)
    "codesign_enabled": False,
    "codesign_pfx_path": "",
    "codesign_pfx_password": "",
    "codesign_timestamp_url": "http://timestamp.digicert.com",
    # macOS Developer ID code signing (cross-platform via rcodesign)
    # Upload .p12 exported from Keychain (Developer ID Application cert).
    # Notarization still requires macOS — treat as a manual post-process step.
    "macos_sign_enabled": False,
    "macos_sign_p12_path": "",
    "macos_sign_p12_password": "",
    "macos_team_id": "",
    # Exfil archiving — storage backend ("local" or "r2")
    "archive_storage": "local",
    # Cloudflare R2 exfil archiving (only used when archive_storage == "r2")
    "r2_enabled": False,
    "r2_account_id": "",
    "r2_access_key_id": "",
    "r2_secret_access_key": "",
    "r2_bucket": "",
    "r2_archive_ttl_days": 7,
}

_cached: dict | None = None
_cached_at: float = 0


async def get_config() -> dict:
    global _cached, _cached_at
    now = time.time()
    if _cached and now - _cached_at < 60:
        return _cached

    from . import database as db
    alerts = await db.get_admin_alerts()
    for a in alerts:
        if a["alert_type"] == "server_config" and a.get("enabled"):
            try:
                conf = json.loads(a["config_json"]) if isinstance(a["config_json"], str) else a["config_json"]
                _cached = {**DEFAULTS, **conf}
                _cached_at = now
                return _cached
            except Exception:
                pass
    _cached = {**DEFAULTS}
    _cached_at = now
    return _cached


def invalidate_cache():
    global _cached, _cached_at
    _cached = None
    _cached_at = 0


def get(key: str, default=None):
    if _cached:
        return _cached.get(key, DEFAULTS.get(key, default))
    return DEFAULTS.get(key, default)


async def update_config_keys(**kwargs) -> None:
    """Merge kwargs into the stored server config and invalidate cache."""
    from . import database as db
    current = await get_config()
    merged = {**current, **kwargs}
    alerts = await db.get_admin_alerts()
    sc_id = None
    for a in alerts:
        if a["alert_type"] == "server_config" and a.get("enabled"):
            sc_id = a["id"]
            break
    conf_json = json.dumps(merged)
    if sc_id:
        await db.update_admin_alert(sc_id, config_json=conf_json)
    else:
        await db.create_admin_alert("server_config", conf_json)
    invalidate_cache()


async def get_server_domain() -> str:
    cfg = await get_config()
    return cfg.get("server_domain", "")


async def get_token_expiry() -> tuple[int, int]:
    cfg = await get_config()
    access_min = cfg.get("access_token_expire_min", 15)
    refresh_days = cfg.get("refresh_token_expire_days", 7)
    return access_min * 60, refresh_days * 24 * 3600
