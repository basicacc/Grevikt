"""
IP allowlist / blocklist enforcement.

Rules stored in DB (ip_rules table), cached in memory and refreshed
periodically. Supports exact IPs and CIDR notation.

Rule types:
  - block: deny access from this IP/CIDR
  - allow: if any global allow rules exist, only allowed IPs can connect

Scope:
  - global: applies to all users
  - user: applies to a specific user (user_id field)
"""

import ipaddress
import time
from dataclasses import dataclass, field


@dataclass
class _RuleSet:
    global_blocks: list = field(default_factory=list)
    global_allows: list = field(default_factory=list)
    user_blocks: dict = field(default_factory=dict)
    user_allows: dict = field(default_factory=dict)
    loaded_at: float = 0


_rules = _RuleSet()
_CACHE_TTL = 30


def _parse_network(pattern: str):
    pattern = pattern.strip()
    try:
        if "/" in pattern:
            return ipaddress.ip_network(pattern, strict=False)
        return ipaddress.ip_address(pattern)
    except ValueError:
        return None


def _ip_matches(client_ip: str, pattern) -> bool:
    try:
        addr = ipaddress.ip_address(client_ip)
    except ValueError:
        return False
    if isinstance(pattern, (ipaddress.IPv4Network, ipaddress.IPv6Network)):
        return addr in pattern
    return addr == pattern


async def _refresh_rules():
    now = time.time()
    if now - _rules.loaded_at < _CACHE_TTL:
        return
    try:
        from . import database as db
        rows = await db.get_ip_rules()
        gb, ga = [], []
        ub, ua = {}, {}
        for r in rows:
            parsed = _parse_network(r["ip_pattern"])
            if not parsed:
                continue
            if r["scope"] == "global":
                if r["rule_type"] == "block":
                    gb.append(parsed)
                elif r["rule_type"] == "allow":
                    ga.append(parsed)
            elif r["scope"] == "user" and r.get("user_id"):
                uid = r["user_id"]
                if r["rule_type"] == "block":
                    ub.setdefault(uid, []).append(parsed)
                elif r["rule_type"] == "allow":
                    ua.setdefault(uid, []).append(parsed)
        _rules.global_blocks = gb
        _rules.global_allows = ga
        _rules.user_blocks = ub
        _rules.user_allows = ua
        _rules.loaded_at = now
    except Exception:
        pass


async def check_ip(client_ip: str, user_id: str = None) -> tuple[bool, str]:
    """Returns (allowed, reason). allowed=True means request can proceed."""
    if not client_ip or client_ip in ("127.0.0.1", "::1", "0.0.0.0"):
        return True, ""

    await _refresh_rules()

    for pat in _rules.global_blocks:
        if _ip_matches(client_ip, pat):
            return False, "IP blocked"

    if _rules.global_allows:
        if not any(_ip_matches(client_ip, pat) for pat in _rules.global_allows):
            return False, "IP not in allowlist"

    if user_id:
        user_blocks = _rules.user_blocks.get(user_id, [])
        for pat in user_blocks:
            if _ip_matches(client_ip, pat):
                return False, "IP blocked for this account"

        user_allows = _rules.user_allows.get(user_id, [])
        if user_allows:
            if not any(_ip_matches(client_ip, pat) for pat in user_allows):
                return False, "IP not in account allowlist"

    return True, ""


def invalidate_cache():
    _rules.loaded_at = 0
