"""Small helpers for request handling.

Use `request_json` everywhere instead of `await request.json()`. A missing,
empty or malformed body then reaches the handler as `{}`, and the handler can
answer 400 with a useful message instead of raising a 500 from the parser.
"""

import os

from fastapi import Request


def internal_base_url() -> str:
    """Base URL for a server-to-server call to this same app.

    The DNS/SMB/ICMP/WS/deaddrop relays all forward implant traffic to the app
    over loopback. They used to hardcode `http://127.0.0.1:8443`, so any server
    not on 8443 (or one on HTTPS) silently lost those sessions. start.py sets
    GREVIKT_INTERNAL_URL to the real scheme and port.
    """
    return os.environ.get("GREVIKT_INTERNAL_URL", "http://127.0.0.1:8443")


def internal_client(**kwargs):
    """httpx client pointed at this same app, with TLS verification off for
    the loopback self-signed cert."""
    import httpx
    url = internal_base_url()
    if url.startswith("https"):
        kwargs.setdefault("verify", False)
    return httpx.AsyncClient(base_url=url, **kwargs)


async def request_json(request: Request) -> dict:
    """Return the JSON body as a dict. Empty or malformed body gives {}."""
    try:
        body = await request.json()
    except Exception:
        return {}
    if isinstance(body, dict):
        return body
    return {}


async def request_body_or_none(request: Request) -> dict | None:
    """Like request_json, but tells a bad body (None) from an empty object."""
    try:
        body = await request.json()
    except Exception:
        return None
    return body if isinstance(body, dict) else None


def require_fields(body: dict, *names: str) -> str | None:
    """Return an error message when a required field is missing or empty."""
    missing = [n for n in names if body.get(n) in (None, "")]
    if missing:
        return "missing required field(s): " + ", ".join(missing)
    return None
