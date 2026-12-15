"""
Admin webhook notifications — Discord and Telegram.

Events: new_user, license_expiring, new_country_session, session_connect,
        user_suspended, emergency_kill.

Webhook configs are stored in admin_alerts with alert_type
'webhook_discord' or 'webhook_telegram'. config_json holds the URL/token
and a list of subscribed events.
"""

import asyncio
import collections
import hashlib
import hmac
import json
import logging
import time

import httpx

from . import database as db

# ── In-memory delivery log ───────────────────────────────────────────────────
# webhook_id → deque of delivery records (newest appended last)
_delivery_log: dict[str, collections.deque] = collections.defaultdict(
    lambda: collections.deque(maxlen=100)
)


def _record_delivery(webhook_id: str, event_type: str,
                     status_code: int | None, response_ms: int,
                     error: str | None) -> None:
    _delivery_log[webhook_id].append({
        "ts":          int(time.time()),
        "event_type":  event_type,
        "status_code": status_code,
        "response_ms": response_ms,
        "error":       error,
    })


def get_delivery_log(webhook_id: str, limit: int = 20) -> list[dict]:
    entries = list(_delivery_log.get(webhook_id, []))
    entries.reverse()          # newest first
    return entries[:limit]

log = logging.getLogger("grevikt.webhooks")

ALL_EVENTS = {
    "new_user",
    "license_expiring",
    "new_country_session",
    "session_connect",
    "user_suspended",
    "emergency_kill",
    "new_build",
    "build_deleted",
    "gate_revoked",
    "session_killed",
    "session_takeover",
    "session_released",
    "backup_created",
    "server_config_changed",
    "user_deleted",
    "role_changed",
    "license_created",
    "license_revoked",
    "announcement_created",
    "invite_used",
    "threshold_fire",
    "threshold_clear",
}

_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=10)
    return _client


_WEBHOOK_TYPES = ("webhook_discord", "webhook_telegram", "webhook_http")


async def _get_webhook_configs() -> list[dict]:
    alerts = await db.get_admin_alerts(enabled_only=True)
    out = []
    for a in alerts:
        if a["alert_type"] not in _WEBHOOK_TYPES:
            continue
        try:
            conf = json.loads(a["config_json"]) if isinstance(a["config_json"], str) else a["config_json"]
        except Exception:
            continue
        conf["_type"] = a["alert_type"]
        conf["_id"] = a["id"]
        out.append(conf)
    return out


async def _send_discord(url: str, title: str, description: str,
                        color: int = 0x5865F2) -> tuple[int | None, str | None]:
    t0 = time.monotonic()
    try:
        client = _get_client()
        payload = {
            "embeds": [{
                "title": title,
                "description": description,
                "color": color,
                "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
                "footer": {"text": "Grevikt"},
            }]
        }
        r = await client.post(url, json=payload)
        ms = int((time.monotonic() - t0) * 1000)
        if r.status_code >= 400:
            log.warning("Discord webhook %s returned %d", url[:40], r.status_code)
        return r.status_code, None
    except Exception as e:
        ms = int((time.monotonic() - t0) * 1000)
        log.warning("Discord webhook failed: %s", e)
        return None, str(e)


async def _send_telegram(bot_token: str, chat_id: str,
                         text: str) -> tuple[int | None, str | None]:
    t0 = time.monotonic()
    try:
        client = _get_client()
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        r = await client.post(url, json={
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        })
        ms = int((time.monotonic() - t0) * 1000)
        if r.status_code >= 400:
            log.warning("Telegram webhook returned %d", r.status_code)
        return r.status_code, None
    except Exception as e:
        ms = int((time.monotonic() - t0) * 1000)
        log.warning("Telegram webhook failed: %s", e)
        return None, str(e)


async def _send_http(url: str, payload: dict, secret: str = "",
                     extra_headers: dict | None = None) -> tuple[int | None, str | None]:
    t0 = time.monotonic()
    try:
        client = _get_client()
        body = json.dumps(payload, separators=(",", ":")).encode()
        headers = {"Content-Type": "application/json", "User-Agent": "Grevikt-Webhook/1.0"}
        if extra_headers:
            headers.update(extra_headers)
        if secret:
            sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
            headers["X-Grevikt-Signature"] = f"sha256={sig}"
        r = await client.post(url, content=body, headers=headers)
        ms = int((time.monotonic() - t0) * 1000)
        if r.status_code >= 400:
            log.warning("HTTP webhook %s returned %d", url[:60], r.status_code)
        return r.status_code, None
    except Exception as e:
        ms = int((time.monotonic() - t0) * 1000)
        log.warning("HTTP webhook failed: %s", e)
        return None, str(e)


async def notify(event: str, title: str, description: str, color: int = 0x5865F2,
                 webhook_id: str | None = None):
    configs = await _get_webhook_configs()
    tasks: list[tuple[str, asyncio.coroutine]] = []
    for conf in configs:
        if webhook_id and conf.get("_id") != webhook_id:
            continue
        events = conf.get("events", [])
        if not webhook_id and events and event not in events:
            continue
        wh_id = conf["_id"]
        if conf["_type"] == "webhook_discord":
            url = conf.get("url", "")
            if url:
                tasks.append((wh_id, _send_discord(url, title, description, color)))
        elif conf["_type"] == "webhook_telegram":
            token = conf.get("bot_token", "")
            chat_id = conf.get("chat_id", "")
            if token and chat_id:
                text = f"<b>{title}</b>\n{description}"
                tasks.append((wh_id, _send_telegram(token, chat_id, text)))
        elif conf["_type"] == "webhook_http":
            url = conf.get("url", "")
            if url:
                payload = {
                    "event": event,
                    "title": title,
                    "description": description,
                    "timestamp": int(time.time()),
                    "source": "grevikt",
                }
                secret = conf.get("secret", "")
                raw_headers = conf.get("headers", {})
                tasks.append((wh_id, _send_http(url, payload, secret, raw_headers or None)))

    if not tasks:
        return

    t0 = time.monotonic()
    results = await asyncio.gather(*[coro for _, coro in tasks], return_exceptions=True)
    for (wh_id, _), result in zip(tasks, results):
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        if isinstance(result, Exception):
            _record_delivery(wh_id, event, None, elapsed_ms, str(result))
        else:
            status_code, error = result
            _record_delivery(wh_id, event, status_code, elapsed_ms, error)


async def notify_new_user(username: str, role: str = "user", created_by: str = ""):
    desc = f"Username: <code>{username}</code>\nRole: {role}"
    if created_by:
        desc += f"\nCreated by: {created_by}"
    await notify("new_user", "New User Created", desc, color=0x4ADE80)


async def notify_license_expiring(username: str, days_left: int):
    desc = f"User: <code>{username}</code>\nExpires in: {days_left} day{'s' if days_left != 1 else ''}"
    color = 0xFBBF24 if days_left > 1 else 0xEF4444
    await notify("license_expiring", "License Expiring", desc, color=color)


async def notify_new_country_session(session_id: str, hostname: str,
                                      country: str, username: str):
    desc = (f"Session: <code>{session_id[:16]}</code>\n"
            f"Host: {hostname}\nCountry: {country}\nOwner: {username}")
    await notify("new_country_session", "Session from New Country", desc, color=0xF97316)


async def notify_session_connect(session_id: str, hostname: str,
                                  os: str, username: str):
    desc = (f"Session: <code>{session_id[:16]}</code>\n"
            f"Host: {hostname}\nOS: {os}\nOwner: {username}")
    await notify("session_connect", "New Session", desc, color=0x60A5FA)


async def notify_user_suspended(username: str, by: str = ""):
    desc = f"User: <code>{username}</code>"
    if by:
        desc += f"\nBy: {by}"
    await notify("user_suspended", "User Suspended", desc, color=0xEF4444)


async def notify_emergency_kill(by: str = "", mode: str = ""):
    desc = f"Initiated by: {by}\nMode: {mode}"
    await notify("emergency_kill", "EMERGENCY KILL ACTIVATED", desc, color=0xDC2626)


async def notify_new_build(username: str, build_name: str, target_os: str = "",
                            transport: str = ""):
    desc = f"User: <code>{username}</code>\nBuild: {build_name}"
    if target_os:
        desc += f"\nOS: {target_os}"
    if transport:
        desc += f" | Transport: {transport}"
    await notify("new_build", "New Build Created", desc, color=0x22D3EE)


async def notify_build_deleted(username: str, build_id: str):
    desc = f"User: <code>{username}</code>\nBuild: <code>{build_id[:16]}</code>"
    await notify("build_deleted", "Build Deleted", desc, color=0x94A3B8)


async def notify_gate_revoked(gate_id: str, gate_name: str = "", owner: str = ""):
    desc = f"Gate: <code>{gate_id[:16]}</code>"
    if gate_name:
        desc += f"\nName: {gate_name}"
    if owner:
        desc += f"\nOwner: {owner}"
    await notify("gate_revoked", "Gate Revoked", desc, color=0xF97316)


async def notify_session_killed(session_id: str, hostname: str = "",
                                 mode: str = "", owner: str = ""):
    desc = f"Session: <code>{session_id[:16]}</code>"
    if hostname:
        desc += f"\nHost: {hostname}"
    if mode:
        desc += f"\nMode: {mode}"
    if owner:
        desc += f"\nOwner: {owner}"
    await notify("session_killed", "Session Killed", desc, color=0xEF4444)


async def notify_session_takeover(session_id: str, admin: str,
                                   hostname: str = "", prev_owner: str = ""):
    desc = f"Session: <code>{session_id[:16]}</code>\nAdmin: {admin}"
    if hostname:
        desc += f"\nHost: {hostname}"
    if prev_owner:
        desc += f"\nPrev owner: {prev_owner}"
    await notify("session_takeover", "Session Taken Over", desc, color=0xF59E0B)


async def notify_session_released(session_id: str, admin: str, restored_to: str = ""):
    desc = f"Session: <code>{session_id[:16]}</code>\nReleased by: {admin}"
    if restored_to:
        desc += f"\nRestored to: {restored_to}"
    await notify("session_released", "Session Released", desc, color=0x4ADE80)


async def notify_backup_created(filename: str, by: str = ""):
    desc = f"File: <code>{filename}</code>"
    if by:
        desc += f"\nBy: {by}"
    await notify("backup_created", "Backup Created", desc, color=0x60A5FA)


async def notify_server_config_changed(changed_keys: list[str], by: str = ""):
    desc = f"Changed: {', '.join(changed_keys) if changed_keys else 'unknown'}"
    if by:
        desc += f"\nBy: {by}"
    await notify("server_config_changed", "Server Config Changed", desc, color=0xA78BFA)


async def notify_user_deleted(username: str, by: str = ""):
    desc = f"Username: <code>{username}</code>"
    if by:
        desc += f"\nDeleted by: {by}"
    await notify("user_deleted", "User Deleted", desc, color=0xEF4444)


async def notify_role_changed(username: str, new_role: str, by: str = ""):
    desc = f"User: <code>{username}</code>\nNew role: {new_role}"
    if by:
        desc += f"\nChanged by: {by}"
    await notify("role_changed", "User Role Changed", desc, color=0xFBBF24)


async def notify_license_created(org: str, tier: str, days: int,
                                  username: str = "", by: str = ""):
    desc = f"Org: {org}\nTier: {tier}\nDays: {days}"
    if username:
        desc += f"\nAssigned to: {username}"
    if by:
        desc += f"\nBy: {by}"
    await notify("license_created", "License Created", desc, color=0x4ADE80)


async def notify_license_revoked(username: str, by: str = ""):
    desc = f"User: <code>{username}</code>"
    if by:
        desc += f"\nRevoked by: {by}"
    await notify("license_revoked", "License Revoked", desc, color=0xEF4444)


async def notify_announcement_created(message: str, ann_type: str, by: str = ""):
    desc = f"Type: {ann_type}\nMessage: {message[:120]}"
    if by:
        desc += f"\nBy: {by}"
    await notify("announcement_created", "Announcement Created", desc, color=0x60A5FA)


async def notify_invite_used(username: str, invite_code: str, tier: str):
    desc = (f"Username: <code>{username}</code>\nTier: {tier}\n"
            f"Code: <code>{invite_code[:8]}…</code>")
    await notify("invite_used", "Invite Redeemed", desc, color=0x4ADE80)
