import asyncio

from fastapi import APIRouter, Request
from fastapi.responses import Response

from .http_utils import internal_client

router = APIRouter()

_pending: dict[str, bytes] = {}
_responses: dict[str, bytes] = {}
_http = None


@router.post("/api/dd/upload/{agent_id}/{nonce}")
async def dd_upload(agent_id: str, nonce: str, request: Request):
    global _http
    data = await request.body()
    if not data:
        return Response(content=b"ok", media_type="text/plain")

    text = data.decode("utf-8", errors="replace")
    parts = text.split("\n", 2)
    path = parts[0] if parts else "/"
    hdrs_str = parts[1] if len(parts) > 1 else ""
    body = parts[2].encode("utf-8") if len(parts) > 2 else b""

    headers = {}

    headers.setdefault("X-Via", "deaddrop")
    if hdrs_str:
        for line in hdrs_str.split("\r\n"):
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip()] = v.strip()

    if _http is None:
        _http = internal_client()

    try:
        if body:
            resp = await _http.post(path, content=body, headers=headers)
        else:
            resp = await _http.get(path, headers=headers)
        key = f"{agent_id}/{nonce}"
        _responses[key] = resp.content
        asyncio.get_event_loop().call_later(120, lambda: _responses.pop(key, None))
    except Exception:
        pass

    return Response(content=b"ok", media_type="text/plain")


@router.get("/api/dd/poll/{agent_id}/{nonce}")
async def dd_poll(agent_id: str, nonce: str):
    key = f"{agent_id}/{nonce}"
    data = _responses.pop(key, None)
    if data is None:
        return Response(content=b"", status_code=204)
    return Response(content=data, media_type="application/octet-stream")
