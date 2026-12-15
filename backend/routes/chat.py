import uuid
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import FileResponse

from ..state import get_request_user, broadcast_live
from .. import database as db
from ..http_utils import request_json

router = APIRouter(prefix="/api/chat", tags=["chat"])

from ..secrets import get_secret
GIPHY_API_KEY = get_secret("GIPHY_API_KEY")

CHAT_ATTACH_DIR = Path(__file__).parent.parent.parent / "data" / "chat_attachments"
CHAT_ATTACH_DIR.mkdir(parents=True, exist_ok=True)

_SUPPORT_ROLES = {"support", "operator", "admin", "owner"}
_ADMIN_ROLES = {"admin", "owner"}


def _is_support(user: dict) -> bool:
    return user.get("role", "user") in _SUPPORT_ROLES


def _is_admin(user: dict) -> bool:
    return user.get("role", "user") in _ADMIN_ROLES


async def _assert_access(room_id: str, user: dict) -> dict:
    room = await db.chat_get_room(room_id)
    if not room:
        raise HTTPException(404, "Room not found")
    if not await db.chat_is_member(room_id, user["id"]):
        if room["type"] == "support" and _is_support(user):
            await db.chat_add_member(room_id, user["id"])
            return room
        raise HTTPException(403, "Not a member of this room")
    return room


# ── Rooms ─────────────────────────────────────────────────────────────────────

@router.get("/rooms")
async def list_rooms(request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    return await db.chat_get_rooms_for_user(user["id"], user.get("role", "user"))


@router.post("/rooms")
async def create_group(request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    body = await request_json(request)
    name = (body.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "name required")
    member_ids = [user["id"]]
    for uname in (body.get("members") or []):
        u = await db.get_user_by_username(uname)
        if u:
            member_ids.append(u["id"])
    room_id = str(uuid.uuid4())
    room = await db.chat_create_room(room_id, "group", name, user["id"], member_ids)
    await broadcast_live({"type": "chat_room_new", "room": room, "for_users": list(set(member_ids))})
    return room


@router.post("/dm")
async def open_dm(request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    body = await request_json(request)
    target_uname = (body.get("username") or "").strip()
    if not target_uname:
        raise HTTPException(400, "username required")
    target = await db.get_user_by_username(target_uname)
    if not target:
        raise HTTPException(404, "User not found")
    if target["id"] == user["id"]:
        raise HTTPException(400, "Cannot DM yourself")
    if await db.chat_is_blocked(user["id"], target["id"]):
        raise HTTPException(403, "Cannot message this user")
    existing = await db.chat_get_dm_room(user["id"], target["id"])
    if existing:
        return existing
    dm_id = "dm:" + ":".join(sorted([user["id"], target["id"]]))
    room = await db.chat_create_room(dm_id, "dm", None, user["id"], [user["id"], target["id"]])
    await broadcast_live({"type": "chat_room_new", "room": room, "for_users": [user["id"], target["id"]]})
    return room


@router.post("/support")
async def open_support_ticket(request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    body = await request_json(request)
    subject = (body.get("subject") or "").strip() or f"Support ticket from {user['username']}"
    room_id = str(uuid.uuid4())
    room = await db.chat_create_room(room_id, "support", subject, user["id"], [user["id"]])
    await broadcast_live({"type": "chat_room_new", "room": room, "for_users": None})
    return room


# ── Messages ──────────────────────────────────────────────────────────────────

@router.get("/rooms/{room_id}/messages")
async def get_messages(room_id: str, request: Request, before: int = None, limit: int = 50):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    await _assert_access(room_id, user)
    msgs = await db.chat_get_messages(room_id, before_ts=before, limit=min(limit, 100))
    return msgs


@router.post("/rooms/{room_id}/messages")
async def send_message(
    room_id: str,
    request: Request,
    content: str = Form(default=""),
    reply_to: str = Form(default=None),
    gif_url: str = Form(default=None),
    files: list[UploadFile] = File(default=[]),
):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    room = await _assert_access(room_id, user)
    content = (content or "").strip()
    gif_url = (gif_url or "").strip() or None
    if gif_url and not gif_url.startswith("https://media"):
        gif_url = None  # only allow GIPHY CDN URLs
    if not content and not files and not gif_url:
        raise HTTPException(400, "Message must have content or attachment")
    if room["type"] == "dm":
        other_ids = [uid for uid in await db.chat_get_member_ids(room_id) if uid != user["id"]]
        if other_ids and await db.chat_is_blocked(user["id"], other_ids[0]):
            raise HTTPException(403, "Cannot message this user")

    msg_id = str(uuid.uuid4())
    msg = await db.chat_insert_message(msg_id, room_id, user["id"], user["username"], content, reply_to or None, gif_url=gif_url)

    attachments = []
    for f in files:
        if not f.filename:
            continue
        att_id = str(uuid.uuid4())
        att_dir = CHAT_ATTACH_DIR / msg_id
        att_dir.mkdir(parents=True, exist_ok=True)
        safe_name = Path(f.filename).name
        data = await f.read()
        (att_dir / safe_name).write_bytes(data)
        att = await db.chat_insert_attachment(
            att_id, msg_id, safe_name,
            f.content_type or "application/octet-stream",
            len(data), f"{msg_id}/{safe_name}")
        attachments.append(att)
    msg["attachments"] = attachments

    member_ids = await db.chat_get_member_ids(room_id)
    for_users = None if room["type"] == "support" else member_ids
    await broadcast_live({"type": "chat_message", "room_id": room_id, "message": msg,
                          "room_type": room["type"], "for_users": for_users})
    return msg


@router.patch("/messages/{msg_id}")
async def edit_message(msg_id: str, request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    body = await request_json(request)
    content = (body.get("content") or "").strip()
    if not content:
        raise HTTPException(400, "content required")
    if not await db.chat_edit_message(msg_id, user["id"], content):
        raise HTTPException(403, "Cannot edit this message")
    _db = await db.get_db()
    rows = await _db.execute_fetchall("SELECT room_id FROM chat_messages WHERE id=?", (msg_id,))
    if rows:
        rid = rows[0]["room_id"]
        room = await db.chat_get_room(rid)
        for_users = None if (room and room["type"] == "support") else await db.chat_get_member_ids(rid)
        await broadcast_live({"type": "chat_edit", "room_id": rid, "message_id": msg_id,
                              "content": content, "for_users": for_users})
    return {"ok": True}


@router.delete("/messages/{msg_id}")
async def delete_message(msg_id: str, request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    if not await db.chat_delete_message(msg_id, user["id"], _is_admin(user)):
        raise HTTPException(403, "Cannot delete this message")
    _db = await db.get_db()
    rows = await _db.execute_fetchall("SELECT room_id FROM chat_messages WHERE id=?", (msg_id,))
    if rows:
        rid = rows[0]["room_id"]
        room = await db.chat_get_room(rid)
        for_users = None if (room and room["type"] == "support") else await db.chat_get_member_ids(rid)
        await broadcast_live({"type": "chat_delete", "room_id": rid, "message_id": msg_id,
                              "for_users": for_users})
    return {"ok": True}


@router.post("/messages/{msg_id}/react")
async def react(msg_id: str, request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    body = await request_json(request)
    emoji = (body.get("emoji") or "").strip()
    if not emoji:
        raise HTTPException(400, "emoji required")
    reactions = await db.chat_toggle_reaction(msg_id, user["id"], emoji)
    _db = await db.get_db()
    rows = await _db.execute_fetchall("SELECT room_id FROM chat_messages WHERE id=?", (msg_id,))
    if rows:
        rid = rows[0]["room_id"]
        room = await db.chat_get_room(rid)
        for_users = None if (room and room["type"] == "support") else await db.chat_get_member_ids(rid)
        await broadcast_live({"type": "chat_react", "room_id": rid, "message_id": msg_id,
                              "reactions": reactions, "for_users": for_users})
    return reactions


# ── Rooms — members & read ────────────────────────────────────────────────────

@router.post("/rooms/{room_id}/read")
async def mark_read(room_id: str, request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    await db.chat_mark_read(room_id, user["id"])
    return {"ok": True}


# ── Pinned messages ───────────────────────────────────────────────────────────
# The sidebar has shipped a pin/unpin control for a while, but neither endpoint
# existed, so every pin attempt 404'd and the UI swallowed it in a try/catch.

@router.get("/rooms/{room_id}/pinned")
async def list_pinned(room_id: str, request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    await _assert_access(room_id, user)
    return await db.chat_list_pinned(room_id)


@router.post("/messages/{msg_id}/pin")
async def pin_message(msg_id: str, request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    _d = await db.get_db()
    rows = await _d.execute_fetchall(
        "SELECT room_id FROM chat_messages WHERE id=? AND deleted=0", (msg_id,))
    if not rows:
        raise HTTPException(404, "Message not found")
    room_id = rows[0]["room_id"]
    await _assert_access(room_id, user)
    if not await db.chat_pin_message(msg_id, room_id):
        raise HTTPException(404, "Message not found")
    await broadcast_live({"type": "chat_pin", "room_id": room_id, "message_id": msg_id,
                          "pinned": True})
    return {"ok": True, "pinned": True, "message_id": msg_id, "room_id": room_id}


@router.delete("/messages/{msg_id}/pin")
async def unpin_message(msg_id: str, request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    _d = await db.get_db()
    rows = await _d.execute_fetchall(
        "SELECT room_id FROM chat_messages WHERE id=? AND deleted=0", (msg_id,))
    if not rows:
        raise HTTPException(404, "Message not found")
    room_id = rows[0]["room_id"]
    await _assert_access(room_id, user)
    await db.chat_unpin_message(msg_id, room_id)
    await broadcast_live({"type": "chat_pin", "room_id": room_id, "message_id": msg_id,
                          "pinned": False})
    return {"ok": True, "pinned": False, "message_id": msg_id, "room_id": room_id}


@router.get("/rooms/{room_id}/members")
async def get_members(room_id: str, request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    await _assert_access(room_id, user)
    return await db.chat_get_members(room_id)


@router.post("/rooms/{room_id}/members")
async def add_member(room_id: str, request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    room = await _assert_access(room_id, user)
    if room["type"] == "dm":
        raise HTTPException(400, "Cannot add members to a DM")
    body = await request_json(request)
    target = await db.get_user_by_username((body.get("username") or "").strip())
    if not target:
        raise HTTPException(404, "User not found")
    await db.chat_add_member(room_id, target["id"])
    await broadcast_live({"type": "chat_room_new", "room": await db.chat_get_room(room_id),
                          "for_users": [target["id"]]})
    return {"ok": True}


# ── GIF search (GIPHY proxy) ──────────────────────────────────────────────────

@router.get("/gifs/trending")
async def gifs_trending(request: Request, limit: int = 24, offset: int = 0):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    if not GIPHY_API_KEY:
        raise HTTPException(503, "GIF search not configured (GIPHY_API_KEY missing)")
    async with httpx.AsyncClient(timeout=8) as client:
        r = await client.get("https://api.giphy.com/v1/gifs/trending", params={
            "api_key": GIPHY_API_KEY, "limit": min(limit, 50), "offset": offset, "rating": "r",
        })
    if r.status_code != 200:
        raise HTTPException(502, "GIPHY error")
    data = r.json()
    return {"gifs": _format_gifs(data.get("data", [])), "total": data.get("pagination", {}).get("total_count", 0)}


@router.get("/gifs/search")
async def gifs_search(request: Request, q: str = "", limit: int = 24, offset: int = 0):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    if not GIPHY_API_KEY:
        raise HTTPException(503, "GIF search not configured (GIPHY_API_KEY missing)")
    if not q.strip():
        return await gifs_trending(request, limit=limit, offset=offset)
    async with httpx.AsyncClient(timeout=8) as client:
        r = await client.get("https://api.giphy.com/v1/gifs/search", params={
            "api_key": GIPHY_API_KEY, "q": q.strip(), "limit": min(limit, 50),
            "offset": offset, "rating": "r", "lang": "en",
        })
    if r.status_code != 200:
        raise HTTPException(502, "GIPHY error")
    data = r.json()
    return {"gifs": _format_gifs(data.get("data", [])), "total": data.get("pagination", {}).get("total_count", 0)}


def _format_gifs(items: list) -> list:
    out = []
    for g in items:
        images = g.get("images", {})
        preview = images.get("fixed_width_downsampled") or images.get("fixed_width_small") or {}
        full = images.get("fixed_width") or images.get("downsized") or {}
        out.append({
            "id":      g.get("id"),
            "title":   g.get("title", ""),
            "preview": preview.get("url", ""),
            "url":     full.get("url", preview.get("url", "")),
            "width":   full.get("width", "200"),
            "height":  full.get("height", "150"),
        })
    return out


# ── Attachments ───────────────────────────────────────────────────────────────

@router.get("/attachments/{att_id}")
async def get_attachment(att_id: str, request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    att = await db.chat_get_attachment(att_id)
    if not att:
        raise HTTPException(404, "Not found")
    path = CHAT_ATTACH_DIR / att["rel_path"]
    if not path.exists():
        raise HTTPException(404, "File not found")
    return FileResponse(str(path), filename=att["filename"],
                        media_type=att["mimetype"] or "application/octet-stream")


# ── Block / unblock ────────────────────────────────────────────────────────────

@router.get("/blocked")
async def get_blocked(request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    return {"blocked": await db.chat_get_blocked_usernames(user["id"])}


@router.post("/block")
async def block_user(request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    body = await request_json(request)
    target = await db.get_user_by_username((body.get("username") or "").strip())
    if not target:
        raise HTTPException(404, "User not found")
    if target["id"] == user["id"]:
        raise HTTPException(400, "Cannot block yourself")
    await db.chat_block(user["id"], target["id"])
    return {"ok": True}


@router.delete("/block/{username}")
async def unblock_user(username: str, request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    target = await db.get_user_by_username(username)
    if not target:
        raise HTTPException(404, "User not found")
    await db.chat_unblock(user["id"], target["id"])
    return {"ok": True}


# ── Delete / leave rooms ───────────────────────────────────────────────────────

@router.delete("/rooms/{room_id}")
async def delete_room(room_id: str, request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    room = await db.chat_get_room(room_id)
    if not room:
        raise HTTPException(404, "Room not found")
    if not await db.chat_is_member(room_id, user["id"]):
        if not (room["type"] == "support" and _is_support(user)):
            raise HTTPException(403, "Not a member")
    if room["type"] == "dm":
        pass  # either member can delete DM
    elif room["type"] == "group":
        if room["created_by"] != user["id"] and not _is_admin(user):
            raise HTTPException(403, "Only the group creator or admin can delete this group")
    elif room["type"] == "support":
        if not _is_admin(user):
            raise HTTPException(403, "Only admin/owner can delete support rooms")
    member_ids_before = await db.chat_get_member_ids(room_id)
    rel_paths = await db.chat_delete_room(room_id)
    for rp in rel_paths:
        try:
            p = CHAT_ATTACH_DIR / rp
            if p.exists():
                p.unlink()
            parent = p.parent
            if parent.exists() and not any(parent.iterdir()):
                parent.rmdir()
        except Exception:
            pass
    for_users = None if room["type"] == "support" else member_ids_before
    await broadcast_live({"type": "chat_room_deleted", "room_id": room_id, "for_users": for_users})
    return {"ok": True}


@router.post("/rooms/{room_id}/leave")
async def leave_room(room_id: str, request: Request):
    user = get_request_user(request)
    if not user:
        raise HTTPException(401, "Unauthorized")
    room = await db.chat_get_room(room_id)
    if not room:
        raise HTTPException(404, "Room not found")
    if room["type"] == "dm":
        raise HTTPException(400, "Use DELETE to remove a DM")
    if not await db.chat_is_member(room_id, user["id"]):
        raise HTTPException(403, "Not a member")
    await db.chat_leave_room(room_id, user["id"])
    return {"ok": True}
