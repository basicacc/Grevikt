"""Listener self-fingerprint: what a passive or active scanner sees of us."""

import asyncio

from fastapi import APIRouter, HTTPException, Request

from .. import tls_fingerprint
from ..state import has_role_level

router = APIRouter(prefix="/api/listeners", tags=["listeners"])


@router.get("/tls")
async def listener_tls(request: Request, host: str = "127.0.0.1",
                       port: int = 8443, timeout: float = 6.0):
    """Fingerprint a TLS listener.

    Returns the JA4S hash, the selected version and cipher, the ServerHello
    extension list, and the certificate summary — the same facts a scanner
    records. A listener that speaks plain TCP returns ``tls: false`` and an
    error string instead of failing the request.
    """
    if not has_role_level(request, "operator"):
        raise HTTPException(403)
    if not host.strip():
        raise HTTPException(400, "host is required")
    if port < 1 or port > 65535:
        raise HTTPException(400, "port must be 1-65535")
    timeout = min(max(timeout, 1.0), 15.0)
    try:
        return await asyncio.to_thread(tls_fingerprint.fingerprint, host.strip(), port, timeout)
    except Exception as e:
        return {"host": host, "port": port, "tls": False, "error": str(e)}
