import asyncio
import json
import time as _time
from backend.database import insert_audit


async def log_action(user_id: str, action: str, detail: dict = None,
                     campaign_id: str = None, session_id: str = None, ip: str = None):
    detail_json = json.dumps(detail) if detail else None
    await insert_audit(
        user_id=user_id, action=action, detail_json=detail_json,
        campaign_id=campaign_id, session_id=session_id, ip=ip)
    try:
        from backend.state import broadcast_live
        await broadcast_live({
            "type": "activity",
            "action": action,
            "user_id": user_id,
            "detail": detail,
            "session_id": session_id,
            "ts": int(_time.time()),
        })
    except Exception:
        pass
    asyncio.ensure_future(_fire_alert_rules(action, user_id, detail or {}, ip or ""))


async def _fire_alert_rules(action: str, user_id: str, detail: dict, ip: str):
    try:
        from backend import database as db
        rules = await db.get_alert_rules(enabled_only=True)
        for rule in rules:
            if rule["event_type"] != action:
                continue
            if not _rule_matches(rule, detail, user_id, ip):
                continue
            asyncio.ensure_future(_fire_rule_webhook(rule, action, user_id, detail, ip))
            await db.update_alert_rule(rule["id"], last_triggered=int(_time.time()))
    except Exception:
        pass


def _rule_matches(rule: dict, detail: dict, user_id: str, ip: str) -> bool:
    field = rule.get("field") or ""
    operator = rule.get("operator") or ""
    value = rule.get("value") or ""
    if not field or not operator:
        return True
    ctx = {**detail, "user_id": user_id, "ip": ip}
    actual = str(ctx.get(field, ""))
    if operator == "eq":
        return actual == value
    if operator == "ne":
        return actual != value
    if operator == "contains":
        return value.lower() in actual.lower()
    if operator == "starts_with":
        return actual.lower().startswith(value.lower())
    if operator == "gt":
        try: return float(actual) > float(value)
        except ValueError: return False
    if operator == "lt":
        try: return float(actual) < float(value)
        except ValueError: return False
    return True


async def _fire_rule_webhook(rule: dict, action: str, user_id: str, detail: dict, ip: str):
    try:
        from backend import database as db
        from backend import webhooks as wh
        webhook_id = rule.get("webhook_id")
        title = f"Alert: {rule['name']}"
        desc = f"Event: `{action}`\nUser: `{user_id}`\nIP: `{ip}`"
        if detail:
            desc += f"\nDetail: {json.dumps(detail, separators=(',', ':'))[:300]}"
        if webhook_id:
            alerts = await db.get_admin_alerts(enabled_only=True)
            wh_conf = next((a for a in alerts if a["id"] == webhook_id), None)
            if wh_conf:
                conf = json.loads(wh_conf["config_json"]) if isinstance(wh_conf["config_json"], str) else wh_conf["config_json"]
                wtype = wh_conf["alert_type"]
                if wtype == "webhook_discord":
                    await wh._send_discord(conf.get("url", ""), title, desc, 0xFF4444)
                elif wtype == "webhook_telegram":
                    await wh._send_telegram(conf.get("bot_token", ""), conf.get("chat_id", ""), f"<b>{title}</b>\n{desc}")
                elif wtype == "webhook_http":
                    await wh._send_http(conf.get("url", ""),
                                        {"event": action, "rule": rule["name"], "user_id": user_id, "ip": ip, "detail": detail},
                                        conf.get("secret", ""))
                return
        await wh.notify(action, title, desc, 0xFF4444)
    except Exception:
        pass
