import json
import socket
import time

import httpx

from . import database as db

from .secrets import get_secret
VT_API_KEY = get_secret("VT_API_KEY")
ABUSEIPDB_KEY = get_secret("ABUSEIPDB_KEY")
SHODAN_KEY = get_secret("SHODAN_KEY")

_gate_health: dict[str, dict] = {}


def get_gate_health() -> dict[str, dict]:
    return dict(_gate_health)


async def check_gate_exposure(gate_id: str, ip: str, domain: str = "") -> dict:
    result = {
        "gate_id": gate_id,
        "ip": ip,
        "domain": domain,
        "checked_at": int(time.time()),
        "dns_ok": None,
        "vt": None,
        "abuseipdb": None,
        "shodan": None,
        "alerts": [],
        "score": 0,
    }

    if domain:
        try:
            resolved = socket.gethostbyname(domain)
            result["dns_ok"] = resolved == ip
            if not result["dns_ok"]:
                result["alerts"].append(f"DNS mismatch: {domain} resolves to {resolved}, expected {ip}")
                result["score"] += 30
        except Exception:
            result["dns_ok"] = False
            result["alerts"].append(f"DNS resolution failed for {domain}")
            result["score"] += 20

    if VT_API_KEY and ip:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.get(
                    f"https://www.virustotal.com/api/v3/ip_addresses/{ip}",
                    headers={"x-apikey": VT_API_KEY},
                )
                if r.status_code == 200:
                    data = r.json().get("data", {}).get("attributes", {})
                    stats = data.get("last_analysis_stats", {})
                    malicious = stats.get("malicious", 0)
                    suspicious = stats.get("suspicious", 0)
                    result["vt"] = {
                        "malicious": malicious,
                        "suspicious": suspicious,
                        "harmless": stats.get("harmless", 0),
                        "reputation": data.get("reputation", 0),
                    }
                    if malicious > 0:
                        result["alerts"].append(f"VT: {malicious} vendor(s) flag IP as malicious")
                        result["score"] += min(malicious * 10, 50)
                    if suspicious > 0:
                        result["score"] += min(suspicious * 5, 20)
        except Exception:
            pass

    if ABUSEIPDB_KEY and ip:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.get(
                    "https://api.abuseipdb.com/api/v2/check",
                    params={"ipAddress": ip, "maxAgeInDays": "90"},
                    headers={"Key": ABUSEIPDB_KEY, "Accept": "application/json"},
                )
                if r.status_code == 200:
                    data = r.json().get("data", {})
                    abuse_score = data.get("abuseConfidenceScore", 0)
                    reports = data.get("totalReports", 0)
                    result["abuseipdb"] = {
                        "confidence": abuse_score,
                        "total_reports": reports,
                        "is_public": data.get("isPublic", True),
                    }
                    if abuse_score > 25:
                        result["alerts"].append(f"AbuseIPDB: confidence score {abuse_score}%")
                        result["score"] += min(abuse_score // 2, 40)
        except Exception:
            pass

    if SHODAN_KEY and ip:
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.get(
                    f"https://api.shodan.io/shodan/host/{ip}",
                    params={"key": SHODAN_KEY},
                )
                if r.status_code == 200:
                    data = r.json()
                    ports = data.get("ports", [])
                    vulns = data.get("vulns", [])
                    result["shodan"] = {
                        "ports": ports[:20],
                        "org": data.get("org", ""),
                        "os": data.get("os"),
                        "vulns_count": len(vulns),
                    }
                    if ports:
                        result["alerts"].append(f"Shodan: {len(ports)} port(s) indexed")
                        result["score"] += 10
                    if vulns:
                        result["alerts"].append(f"Shodan: {len(vulns)} known vuln(s)")
                        result["score"] += min(len(vulns) * 5, 30)
        except Exception:
            pass

    result["score"] = min(result["score"], 100)

    if result["score"] >= 50:
        result["status"] = "critical"
    elif result["score"] >= 20:
        result["status"] = "warning"
    else:
        result["status"] = "ok"

    _gate_health[gate_id] = result
    return result


async def check_all_gates():
    gates = await db.get_all_gates()
    for gate in gates:
        gid = gate.get("id", "")
        name = gate.get("name", "")
        ip = ""
        domain = ""
        transports = gate.get("transports_json", "[]")
        try:
            ts = json.loads(transports) if isinstance(transports, str) else transports
        except Exception:
            ts = []

        if name and not name.replace(".", "").replace("-", "").isdigit():
            domain = name
            try:
                ip = socket.gethostbyname(domain)
            except Exception:
                pass
        elif name:
            ip = name

        if not ip and not domain:
            continue

        try:
            await check_gate_exposure(gid, ip, domain)
        except Exception:
            pass
