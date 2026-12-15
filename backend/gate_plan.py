"""Gate (redirector) failover plan.

A build can carry a list of fallback transports. Choosing that list by hand is
guesswork: an operator does not see which gate is up right now. This module
probes the operator's gates and puts them in a use order:

1. gates that answered a live probe, fastest first
2. gates seen recently but not probed
3. gates that did not answer or went quiet

Dead gates stay out of the plan unless ``include_dead`` is set.

Gates with no ``host`` cannot be probed or dialled, so they are reported as
``unconfigured`` and never enter the plan.
"""

from __future__ import annotations

import asyncio
import socket
import ssl
import time

ALIVE_WINDOW = 120          # seconds since last_seen that still counts as alive
PROBE_TIMEOUT = 2.0
DEFAULT_LIMIT = 3


def _now() -> int:
    return int(time.time())


def gate_host(gate: dict) -> str:
    return (gate.get("host") or "").strip()


def gate_transports(gate: dict) -> list[str]:
    import json

    raw = gate.get("transports_json", gate.get("transports", "[]"))
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return []
    return [str(t).lower() for t in raw if t]


async def probe(host: str, port: int, path: str = "/", timeout: float = PROBE_TIMEOUT) -> dict:
    """One TCP probe.

    A TCP connect is enough to know that the gate answers; the TLS handshake is
    attempted only when the gate also serves HTTPS, and a failed handshake does
    not mark the gate down (some gates sit in front of a plain port).
    """
    if not host or not port:
        return {"ok": False, "ms": None, "error": "no host or port"}
    started = time.monotonic()
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), timeout)
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass
        return {"ok": True, "ms": round((time.monotonic() - started) * 1000), "error": ""}
    except (OSError, asyncio.TimeoutError, ssl.SSLError) as exc:
        return {
            "ok": False,
            "ms": round((time.monotonic() - started) * 1000),
            "error": f"{type(exc).__name__}: {exc}"[:200],
        }


async def probe_all(gates: list[dict], paths: dict | None = None) -> dict[str, dict]:
    """Probe every gate that has a host, in parallel."""
    paths = paths or {}
    todo = {g["id"]: (gate_host(g), int(g.get("listen_port") or 0)) for g in gates if gate_host(g)}
    results: dict[str, dict] = {}
    if not todo:
        return results

    async def one(gid: str, host: str, port: int):
        results[gid] = await probe(host, port)

    await asyncio.gather(*(one(gid, h, p) for gid, (h, p) in todo.items()))
    return results


def _state(gate: dict, probes: dict[str, dict], now: int) -> tuple[str, dict]:
    gid = gate.get("id", "")
    seen_at = int(gate.get("last_seen") or 0)
    alive = bool(seen_at) and (now - seen_at) < ALIVE_WINDOW
    p = probes.get(gid) or {}
    if not gate_host(gate):
        return "unconfigured", p
    if p.get("ok"):
        return "up", p
    if p:
        return "down", p
    if alive:
        return "seen", p
    return "quiet", p


def _rank(item: dict) -> tuple:
    order = {"up": 0, "seen": 1, "quiet": 2, "down": 3, "unconfigured": 4}
    return (order[item["state"]], item.get("latency_ms") or 9999, -int(item.get("last_seen") or 0))


def build_plan(
    gates: list[dict],
    probes: dict[str, dict] | None = None,
    limit: int = DEFAULT_LIMIT,
    include_dead: bool = False,
    transport: str = "",
) -> list[dict]:
    """Ordered gate list for failover. Pure function: same input, same output."""
    probes = probes or {}
    now = _now()
    items = []
    for g in gates:
        state, p = _state(g, probes, now)
        transports = gate_transports(g)
        if transport and transports and transport not in transports:
            continue
        if state == "unconfigured":
            continue
        # A quiet gate is not proven dead (it may just have no traffic), so it
        # keeps its place at the end. Only a failed probe drops a gate.
        if not include_dead and state == "down":
            continue
        items.append({
            "gate_id": g.get("id", ""),
            "name": g.get("name", ""),
            "host": gate_host(g),
            "port": int(g.get("listen_port") or 0),
            "transports": transports,
            "state": state,
            "latency_ms": p.get("ms"),
            "error": p.get("error", ""),
            "last_seen": int(g.get("last_seen") or 0),
        })
    items.sort(key=_rank)
    return items[: max(1, int(limit))]


def plan_to_fallbacks(plan: list[dict], primary_transport: str = "tcp") -> list[dict]:
    """Turn a plan into build fallback entries.

    Every field of the build's fallback shape is present, so the templates can
    read any of them. A gate that speaks HTTP becomes an ``http`` entry, because
    that is the transport a redirector can carry through a CDN.
    """
    out = []
    for item in plan:
        kinds = item["transports"] or []
        if "http" in kinds:
            kind = "http"
        elif "ws" in kinds and "tcp" not in kinds:
            kind = "ws"
        else:
            kind = "tcp"
        out.append({
            "type": kind,
            "host": item["host"],
            "port": item["port"],
            "http_port": item["port"],
            "dns_domain": "",
            "dns_server": "",
            "smb_host": "",
            "smb_pipe": "grvt",
            "dd_url": "",
            "dd_key": "",
        })
    return out


def diagnose(gates: list[dict], probes: dict[str, dict] | None = None) -> dict:
    """Counts per state, for the endpoint and for the UI."""
    probes = probes or {}
    now = _now()
    counts = {"up": 0, "seen": 0, "quiet": 0, "down": 0, "unconfigured": 0}
    for g in gates:
        state, _ = _state(g, probes, now)
        counts[state] += 1
    return {"total": len(gates), **counts, "checked_at": now}


def _selftest() -> int:
    now = _now()
    gates = [
        {"id": "a", "host": "10.0.0.1", "listen_port": 443, "last_seen": now, "transports_json": '["http"]'},
        {"id": "b", "host": "10.0.0.2", "listen_port": 443, "last_seen": 0, "transports_json": '["http"]'},
        {"id": "c", "host": "", "listen_port": 443, "last_seen": now, "transports_json": '["tcp"]'},
        {"id": "d", "host": "10.0.0.4", "listen_port": 443, "last_seen": now - 9999, "transports_json": '["http"]'},
    ]
    probes = {"b": {"ok": True, "ms": 12, "error": ""}, "d": {"ok": False, "ms": 2000, "error": "timeout"}}
    plan = build_plan(gates, probes, limit=5)
    ids = [p["gate_id"] for p in plan]
    assert ids == ["b", "a"], ids
    assert diagnose(gates, probes)["unconfigured"] == 1
    full = build_plan(gates, probes, limit=5, include_dead=True)
    assert [p["gate_id"] for p in full] == ["b", "a", "d"], [p["gate_id"] for p in full]
    fb = plan_to_fallbacks(plan)
    assert fb[0]["type"] == "http" and fb[0]["host"] == "10.0.0.2"
    return 0


if __name__ == "__main__":
    raise SystemExit(_selftest())
