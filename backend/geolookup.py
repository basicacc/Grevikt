import asyncio
import ipaddress
import time

import httpx

_cache: dict[str, dict] = {}
_cache_ttl = 86400
_last_request = 0.0
_min_interval = 1.5

API_URL = "http://ip-api.com/json/{ip}?fields=status,country,countryCode,city,lat,lon,isp,query"


async def lookup(ip: str) -> dict | None:
    global _last_request

    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return None
    if addr.is_private or addr.is_loopback:
        return None

    now = time.time()
    cached = _cache.get(ip)
    if cached and (now - cached.get("_ts", 0)) < _cache_ttl:
        return cached

    wait = _min_interval - (now - _last_request)
    if wait > 0:
        await asyncio.sleep(wait)

    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get(API_URL.format(ip=ip))
            _last_request = time.time()
            if resp.status_code != 200:
                return None
            data = resp.json()
    except Exception:
        return None

    if data.get("status") != "success":
        return None

    result = {
        "country": data.get("country"),
        "country_code": (data.get("countryCode") or "").upper(),
        "city": data.get("city"),
        "lat": data.get("lat"),
        "lng": data.get("lon"),
        "isp": data.get("isp"),
        "_ts": time.time(),
    }
    _cache[ip] = result
    return result
