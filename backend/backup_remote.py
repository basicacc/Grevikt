"""
Remote backup destination — S3, Backblaze B2 (S3-compat API), or SFTP.

Config is stored in admin_alerts under alert_type='backup_remote'.
Secret fields (secret_key, app_key, password) are never returned to the
frontend; the sentinel '***' is sent in their place when they are set.
If '***' is received back on save, the existing secret is preserved.
"""

import asyncio
import json
import logging
import os

log = logging.getLogger("grevikt.backup_remote")

SENTINEL = "***"

_SECRET_FIELDS: dict[str, set[str]] = {
    "s3":   {"secret_key"},
    "b2":   {"app_key"},
    "sftp": {"password"},
}

DEFAULTS: dict = {
    "type":        "none",
    "enabled":     False,
    # S3
    "bucket":      "",
    "region":      "",
    "prefix":      "",
    "access_key":  "",
    "secret_key":  "",
    # B2 (S3-compat)
    "b2_bucket":   "",
    "b2_endpoint": "",
    "key_id":      "",
    "app_key":     "",
    # SFTP
    "host":        "",
    "port":        22,
    "username":    "",
    "password":    "",
    "remote_path": "/backups",
}


async def _load_raw() -> dict:
    from . import database as db
    alerts = await db.get_admin_alerts()
    for a in alerts:
        if a["alert_type"] == "backup_remote":
            try:
                data = json.loads(a["config_json"]) if isinstance(a["config_json"], str) else (a["config_json"] or {})
                return {**DEFAULTS, **data}
            except Exception:
                pass
    return dict(DEFAULTS)


async def get_config() -> dict:
    """Return config with secret fields masked."""
    raw = await _load_raw()
    masked = dict(raw)
    for field in _SECRET_FIELDS.get(raw.get("type", "none"), set()):
        if masked.get(field):
            masked[field] = SENTINEL
    return masked


async def save_config(updates: dict) -> None:
    from . import database as db
    raw = await _load_raw()
    btype = updates.get("type", raw.get("type", "none"))
    merged = {**raw, **updates}
    merged["type"] = btype
    # Preserve real secrets when the sentinel comes back
    for field in _SECRET_FIELDS.get(btype, set()):
        if merged.get(field) == SENTINEL:
            merged[field] = raw.get(field, "")
    payload = json.dumps(merged)
    alerts = await db.get_admin_alerts()
    existing = next((a for a in alerts if a["alert_type"] == "backup_remote"), None)
    if existing:
        await db.update_admin_alert(existing["id"], config_json=payload, enabled=True)
    else:
        await db.create_admin_alert("backup_remote", payload)


# ── Push helpers ─────────────────────────────────────────────────────────────

def _key_name(prefix: str, filename: str) -> str:
    pfx = (prefix or "").strip("/")
    return (pfx + "/" + filename) if pfx else filename


def _push_s3(cfg: dict, file_path: str) -> None:
    import boto3
    s3 = boto3.client(
        "s3",
        aws_access_key_id=cfg.get("access_key") or None,
        aws_secret_access_key=cfg.get("secret_key") or None,
        region_name=cfg.get("region") or None,
    )
    key = _key_name(cfg.get("prefix", ""), os.path.basename(file_path))
    s3.upload_file(file_path, cfg["bucket"], key)


def _push_b2(cfg: dict, file_path: str) -> None:
    import boto3
    endpoint = (cfg.get("b2_endpoint") or "").strip() or "https://s3.us-west-004.backblazeb2.com"
    s3 = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=cfg.get("key_id") or None,
        aws_secret_access_key=cfg.get("app_key") or None,
    )
    key = _key_name(cfg.get("prefix", ""), os.path.basename(file_path))
    s3.upload_file(file_path, cfg["b2_bucket"] or cfg.get("bucket", ""), key)


def _push_sftp(cfg: dict, file_path: str) -> None:
    import paramiko
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    kw: dict = dict(
        hostname=cfg["host"],
        port=int(cfg.get("port") or 22),
        username=cfg.get("username") or None,
        timeout=30,
    )
    if cfg.get("password"):
        kw["password"] = cfg["password"]
    client.connect(**kw)
    sftp = client.open_sftp()
    remote_dir = (cfg.get("remote_path") or "/backups").rstrip("/")
    try:
        sftp.mkdir(remote_dir)
    except IOError:
        pass  # directory already exists
    sftp.put(file_path, remote_dir + "/" + os.path.basename(file_path))
    sftp.close()
    client.close()


async def push_backup(file_path: str) -> None:
    """Push a backup zip to the configured remote destination (no-op if disabled)."""
    raw = await _load_raw()
    if not raw.get("enabled") or raw.get("type", "none") == "none":
        return
    btype = raw["type"]

    def _do() -> None:
        if btype == "s3":
            _push_s3(raw, file_path)
        elif btype == "b2":
            _push_b2(raw, file_path)
        elif btype == "sftp":
            _push_sftp(raw, file_path)

    try:
        await asyncio.to_thread(_do)
        log.info("Remote push OK → %s (%s)", btype, os.path.basename(file_path))
    except Exception as e:
        log.error("Remote push failed (%s): %s", btype, e)
        raise


# ── Test helpers ─────────────────────────────────────────────────────────────

def _test_s3(cfg: dict) -> str:
    import boto3
    s3 = boto3.client(
        "s3",
        aws_access_key_id=cfg.get("access_key") or None,
        aws_secret_access_key=cfg.get("secret_key") or None,
        region_name=cfg.get("region") or None,
    )
    s3.head_bucket(Bucket=cfg["bucket"])
    return f"S3 bucket '{cfg['bucket']}' accessible"


def _test_b2(cfg: dict) -> str:
    import boto3
    endpoint = (cfg.get("b2_endpoint") or "").strip() or "https://s3.us-west-004.backblazeb2.com"
    s3 = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=cfg.get("key_id") or None,
        aws_secret_access_key=cfg.get("app_key") or None,
    )
    bucket = cfg.get("b2_bucket") or cfg.get("bucket", "")
    s3.head_bucket(Bucket=bucket)
    return f"B2 bucket '{bucket}' accessible"


def _test_sftp(cfg: dict) -> str:
    import paramiko
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    kw: dict = dict(
        hostname=cfg["host"],
        port=int(cfg.get("port") or 22),
        username=cfg.get("username") or None,
        timeout=10,
    )
    if cfg.get("password"):
        kw["password"] = cfg["password"]
    client.connect(**kw)
    sftp = client.open_sftp()
    sftp.close()
    client.close()
    return f"SFTP connected to {cfg['host']}:{cfg.get('port', 22)}"


async def test_connection() -> dict:
    raw = await _load_raw()
    btype = raw.get("type", "none")
    if btype == "none":
        return {"ok": False, "msg": "No remote type configured"}

    def _do() -> str:
        if btype == "s3":
            return _test_s3(raw)
        if btype == "b2":
            return _test_b2(raw)
        if btype == "sftp":
            return _test_sftp(raw)
        raise ValueError(f"Unknown type: {btype}")

    try:
        msg = await asyncio.to_thread(_do)
        return {"ok": True, "msg": msg}
    except Exception as e:
        return {"ok": False, "msg": str(e)}
