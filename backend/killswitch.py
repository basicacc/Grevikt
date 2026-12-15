"""Stop switch for the whole platform, or for one campaign.

When the switch is on, the server sends nothing to the implants that the switch
covers: single commands, bulk commands, scheduled cleanup, deploys and loader
jobs are all refused. The sockets stay open, so a switch can be turned off again
without losing the sessions.

The switch does not stop code that already runs on a target. It stops new
instructions, which is what the server can actually control.
"""

from __future__ import annotations

import time

_state: dict = {
    "global": {"on": False, "reason": "", "by": "", "at": 0},
    "campaigns": {},
}


class SwitchOn(Exception):
    """Raised when a request is refused because a switch is on."""

    def __init__(self, scope: str, reason: str = ""):
        self.scope = scope
        self.reason = reason
        super().__init__(f"Stop switch is on for {scope}" + (f": {reason}" if reason else ""))


def _entry(on: bool, reason: str, by: str) -> dict:
    return {"on": bool(on), "reason": (reason or "").strip()[:200],
            "by": by or "", "at": int(time.time())}


def set_global(on: bool, reason: str = "", by: str = "") -> dict:
    _state["global"] = _entry(on, reason, by)
    return dict(_state["global"])


def set_campaign(campaign_id: str, on: bool, reason: str = "", by: str = "") -> dict:
    if not campaign_id:
        raise ValueError("campaign_id is required")
    _state["campaigns"][campaign_id] = _entry(on, reason, by)
    return {"campaign_id": campaign_id, **_state["campaigns"][campaign_id]}


def clear_campaign(campaign_id: str) -> None:
    _state["campaigns"].pop(campaign_id, None)


def status() -> dict:
    return {
        "global": dict(_state["global"]),
        "campaigns": {k: dict(v) for k, v in _state["campaigns"].items()},
        "active": is_blocked(None),
    }


def _campaign_entry(campaign_id: str | None) -> dict | None:
    if not campaign_id:
        return None
    return _state["campaigns"].get(campaign_id)


def is_blocked(campaign_id: str | None) -> bool:
    """True when the given campaign (or everything) is stopped."""
    if _state["global"]["on"]:
        return True
    e = _campaign_entry(campaign_id)
    return bool(e and e["on"])


def scope_for(campaign_id: str | None) -> str:
    if _state["global"]["on"]:
        return "all campaigns"
    e = _campaign_entry(campaign_id)
    if e and e["on"]:
        return f"campaign {campaign_id}"
    return ""


def guard(campaign_id: str | None) -> None:
    """Raise SwitchOn when this campaign may not receive commands."""
    if _state["global"]["on"]:
        raise SwitchOn("all campaigns", _state["global"]["reason"])
    e = _campaign_entry(campaign_id)
    if e and e["on"]:
        raise SwitchOn(f"campaign {campaign_id}", e["reason"])


def reset() -> None:
    """Drop all state. Tests use this."""
    _state["global"] = _entry(False, "", "")
    _state["campaigns"].clear()
