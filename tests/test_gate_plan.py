"""Gate failover ordering (backend/gate_plan.py)."""

import time

from backend import gate_plan as gp
from backend.routes.gates_routes import _split_host

from fastapi import HTTPException
import pytest


def gate(gid, host, last_seen=0, transports='["http"]', port=443):
    return {"id": gid, "host": host, "listen_port": port,
            "last_seen": last_seen, "transports_json": transports}


def test_healthy_gate_comes_first():
    now = int(time.time())
    gates = [gate("slow", "10.0.0.1", now), gate("fast", "10.0.0.2", 0)]
    probes = {
        "slow": {"ok": True, "ms": 90, "error": ""},
        "fast": {"ok": True, "ms": 5, "error": ""},
    }
    plan = gp.build_plan(gates, probes, limit=5)
    assert [p["gate_id"] for p in plan] == ["fast", "slow"]
    assert plan[0]["state"] == "up" and plan[0]["latency_ms"] == 5


def test_seen_gate_beats_quiet_gate_and_dead_is_dropped():
    now = int(time.time())
    gates = [gate("quiet", "10.0.0.3", 0), gate("seen", "10.0.0.4", now), gate("dead", "10.0.0.5", 0)]
    probes = {"dead": {"ok": False, "ms": 2000, "error": "timeout"}}
    plan = gp.build_plan(gates, probes, limit=5)
    assert [p["gate_id"] for p in plan] == ["seen", "quiet"]
    with_dead = gp.build_plan(gates, probes, limit=5, include_dead=True)
    assert [p["gate_id"] for p in with_dead] == ["seen", "quiet", "dead"]
    assert with_dead[-1]["error"] == "timeout"


def test_gate_without_host_never_enters_the_plan():
    gates = [gate("nohost", "", int(time.time())), gate("ok", "10.0.0.9", 0)]
    plan = gp.build_plan(gates, {"ok": {"ok": True, "ms": 1, "error": ""}}, limit=5)
    assert [p["gate_id"] for p in plan] == ["ok"]
    assert gp.diagnose(gates)["unconfigured"] == 1


def test_transport_filter():
    gates = [gate("httpg", "10.0.0.1", 0, '["http"]'), gate("tcpg", "10.0.0.2", 0, '["tcp"]')]
    probes = {g["id"]: {"ok": True, "ms": 1, "error": ""} for g in gates}
    plan = gp.build_plan(gates, probes, limit=5, transport="tcp")
    assert [p["gate_id"] for p in plan] == ["tcpg"]


def test_limit_is_honoured():
    gates = [gate(f"g{i}", f"10.0.0.{i}", 0) for i in range(1, 6)]
    probes = {g["id"]: {"ok": True, "ms": i, "error": ""} for i, g in enumerate(gates)}
    assert len(gp.build_plan(gates, probes, limit=2)) == 2
    assert len(gp.build_plan(gates, probes, limit=0)) == 1  # never empty-handed


def test_fallback_shape_is_complete():
    plan = [{"gate_id": "g", "name": "n", "host": "gate.example.net", "port": 8443,
             "transports": ["http", "tcp"], "state": "up", "latency_ms": 3,
             "error": "", "last_seen": 0}]
    fb = gp.plan_to_fallbacks(plan)
    assert fb[0]["type"] == "http"
    assert fb[0]["host"] == "gate.example.net" and fb[0]["port"] == 8443
    for key in ("dns_domain", "dns_server", "smb_host", "smb_pipe", "dd_url", "dd_key"):
        assert key in fb[0], key


def test_split_host_accepts_urls_and_ports():
    assert _split_host("relay.example.net:8443") == ("relay.example.net", 8443)
    assert _split_host("https://relay.example.net/path") == ("relay.example.net", None)
    assert _split_host("10.0.0.5") == ("10.0.0.5", None)
    with pytest.raises(HTTPException):
        _split_host("bad host")
    with pytest.raises(HTTPException):
        _split_host("relay.example.net:99999")
    with pytest.raises(HTTPException):
        _split_host("")


def test_probe_reports_a_closed_port_as_down():
    import asyncio
    res = asyncio.run(gp.probe("127.0.0.1", 1))
    assert res["ok"] is False and res["error"]
