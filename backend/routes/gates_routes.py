"""Gate (redirector) failover plan.

The operator owns gates; this router answers which ones a build should try, in
what order, and why. See ``backend/gate_plan.py`` for the ordering rules.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, Request

from .. import database as db
from .. import gate_plan
from ..state import get_request_user_id

router = APIRouter(prefix="/api/gates", tags=["gates"])


async def _owner_gates(request: Request) -> list[dict]:
    uid = get_request_user_id(request)
    if not uid:
        raise HTTPException(401, "Not authenticated")
    return await db.get_gates_for_user(uid)


@router.get("/plan")
async def gate_plan_view(request: Request, probe: bool = True, limit: int = 3,
                         include_dead: bool = False, transport: str = ""):
    """Ordered failover list for this operator's gates.

    ``probe=1`` (default) opens a TCP connection to each gate that has a host,
    in parallel, with a 2 s timeout. ``probe=0`` orders from ``last_seen`` only.
    """
    gates = await _owner_gates(request)
    limit = min(max(int(limit), 1), 10)
    probes = await gate_plan.probe_all(gates) if probe else {}
    plan = gate_plan.build_plan(
        gates, probes, limit=limit, include_dead=include_dead, transport=transport.strip().lower())
    return {
        "plan": plan,
        "fallbacks": gate_plan.plan_to_fallbacks(plan),
        "summary": gate_plan.diagnose(gates, probes),
        "probed": probe,
    }


@router.get("")
async def gate_list(request: Request, probe: bool = False):
    """Every gate of this operator with its state."""
    gates = await _owner_gates(request)
    probes = await gate_plan.probe_all(gates) if probe else {}
    now = gate_plan._now()
    out = []
    for g in gates:
        state, p = gate_plan._state(g, probes, now)
        out.append({
            "id": g.get("id"),
            "name": g.get("name", ""),
            "host": gate_plan.gate_host(g),
            "listen_port": g.get("listen_port", 0),
            "transports": gate_plan.gate_transports(g),
            "last_seen": g.get("last_seen", 0),
            "state": state,
            "latency_ms": p.get("ms"),
            "error": p.get("error", ""),
        })
    return {"gates": out, "summary": gate_plan.diagnose(gates, probes)}


def _split_host(raw: str) -> tuple[str, int | None]:
    """Accept ``host``, ``host:port`` or a full URL. Returns (host, port)."""
    value = (raw or "").strip().lower()
    if value.startswith(("http://", "https://")):
        value = value.split("://", 1)[1]
    value = value.split("/", 1)[0]
    port = None
    if value.count(":") == 1:
        value, _, port_s = value.partition(":")
        if port_s.isdigit():
            port = int(port_s)
    if not value or len(value) > 253:
        raise HTTPException(422, "host must be a name or an IPv4 address")
    if any(ch.isspace() for ch in value) or any(ch in value for ch in "/\\,;"):
        raise HTTPException(422, "host must be a name or an IPv4 address")
    if port is not None and not (1 <= port <= 65535):
        raise HTTPException(422, "port must be 1-65535")
    return value, port


@router.post("/{gate_id}/host")
async def gate_set_host(gate_id: str, request: Request):
    """Set the address the implant dials for a gate.

    ``host:port`` sets the listen port as well. An empty host clears it, and the
    gate then drops out of every plan. The owner of the gate is the only writer.
    """
    uid = get_request_user_id(request)
    if not uid:
        raise HTTPException(401, "Not authenticated")
    body = {}
    raw = await request.body()
    if raw:
        try:
            body = json.loads(raw)
        except Exception:
            raise HTTPException(400, "Body must be JSON")
    host = str(body.get("host") or "").strip()
    port = None
    if host:
        host, port = _split_host(host)
    ok = await db.set_gate_host(gate_id, uid, host, port)
    if not ok:
        raise HTTPException(404, "Gate not found")
    return {"gate_id": gate_id, "host": host, "listen_port": port}
