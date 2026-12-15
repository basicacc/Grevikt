import base64
import struct

from fastapi import APIRouter, Request
from fastapi.responses import Response

from ..state import verify_gate_token
from ..http_utils import request_json

router = APIRouter()


def _b32_decode(data: str) -> bytes:
    data = data.upper()
    pad = (8 - len(data) % 8) % 8
    return base64.b32decode(data + "=" * pad)


def _build_txt_response(txid: int, qname: str, txt_data: bytes) -> bytes:
    hdr = struct.pack("!HHHHHH", txid, 0x8180, 1, 1, 0, 0)

    qname_wire = b""
    for label in qname.split("."):
        qname_wire += bytes([len(label)]) + label.encode("ascii")
    qname_wire += b"\x00"

    question = qname_wire + struct.pack("!HH", 16, 1)

    rdata = b""
    for i in range(0, len(txt_data), 255):
        chunk = txt_data[i : i + 255]
        rdata += bytes([len(chunk)]) + chunk

    answer = (
        struct.pack("!H", 0xC00C)
        + struct.pack("!HH", 16, 1)
        + struct.pack("!I", 0)
        + struct.pack("!H", len(rdata))
        + rdata
    )

    return hdr + question + answer


@router.post("/api/gate/dns")
async def gate_dns_ingest(request: Request):
    if not verify_gate_token(request):
        return Response(status_code=404)

    import httpx

    body = await request_json(request)
    qname = body.get("qname", "")
    txid_hex = body.get("txid", "0000")
    txid = int(txid_hex, 16)

    if not qname:
        return Response(status_code=400)

    lower = qname.lower()
    parts = lower.split(".")
    if len(parts) < 3:
        return Response(content=b"", media_type="application/octet-stream")

    prefix = ".".join(parts[:-2])
    b32_str = prefix.replace(".", "")

    try:
        payload = _b32_decode(b32_str)
    except Exception:
        return Response(content=b"", media_type="application/octet-stream")

    text = payload.decode("utf-8", errors="replace")
    text_parts = text.split("\n", 2)
    path = text_parts[0] if text_parts else "/"
    hdrs_str = text_parts[1] if len(text_parts) > 1 else ""
    req_body = text_parts[2].encode("utf-8") if len(text_parts) > 2 else b""

    headers = {"X-Gate-Token": request.headers.get("X-Gate-Token", "")}
    if hdrs_str:
        for line in hdrs_str.split("\r\n"):
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip()] = v.strip()

    from ..http_utils import internal_client
    async with internal_client() as client:
        try:
            if req_body:
                resp = await client.post(path, content=req_body, headers=headers)
            else:
                resp = await client.get(path, headers=headers)
            resp_data = resp.content
        except Exception:
            resp_data = b""

    txt_payload = base64.b64encode(resp_data)
    reply = _build_txt_response(txid, qname, txt_payload)

    return Response(content=reply, media_type="application/octet-stream")

