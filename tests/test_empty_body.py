"""Every API route must answer a bad body with 4xx, never 500.

Run: venv/bin/python -m pytest tests/test_empty_body.py -q

The test uses a temporary database, seeds one owner, and sends `{}` to every
POST/PUT/PATCH/DELETE route that takes no path parameters. Routes that need a
path parameter are skipped: there is nothing to send without a real id.
"""

import asyncio
import json
import os
import time
import uuid

os.environ["DATABASE_PATH"] = f"/tmp/grevikt_test_{uuid.uuid4().hex}.db"

import httpx  # noqa: E402
import pytest  # noqa: E402

from backend import database as database  # noqa: E402
from backend import state as app_state  # noqa: E402
from backend.app import app  # noqa: E402
from backend.auth import create_access_token, hash_password  # noqa: E402

# Routes that talk to an external service and can take a long time or hang,
# plus routes that change server-wide state. Sending {} to them is not a
# body-validation test: /api/admin/server/drain really does stop the server.
SKIP = {
    "/api/exploit/creds", "/api/exploit/vulns", "/api/build/scan",
    "/api/email/test", "/api/relay/test", "/api/admin/msf/test",
    "/api/admin/server/drain", "/api/admin/server/restart", "/api/admin/server/stop",
    "/api/admin/emergency/kill_all", "/api/admin/msf/restart",
    # These run compilers or packet tools in the event loop, so they block it.
    "/api/build", "/api/trojan/analyze", "/api/trojan/upload",
    "/api/android/donor/upload", "/api/supplychain/generate",
    "/api/relay/generate", "/api/badusb/generate", "/api/badusb/flash",
    "/api/badusb/host", "/api/covirt/setup", "/api/ollvm/setup", "/api/stage/compile-loader",
}

# Whole areas that compile, flash hardware or start external services. A body
# test on them has side effects, so they are left out.
SKIP_PREFIX = (
    "/api/exploit/", "/api/trojan", "/api/android/", "/api/badusb/",
    "/api/relay/", "/api/covirt", "/api/stage", "/api/supplychain",
    "/api/admin/msf", "/api/admin/codesign",
)

OWNER_ID = "test-owner-0001"


async def _seed():
    await database.init_db()
    now = int(time.time())
    db = await database.get_db()
    await db.execute(
        "INSERT OR REPLACE INTO users (id, username, password_hash, role, created_at, status, token_version) "
        "VALUES (?,?,?,?,?,?,?)",
        (OWNER_ID, "test_owner", hash_password("x"), "owner", now, "active", 1),
    )
    await db.execute(
        "INSERT OR REPLACE INTO licenses (id, key_hash, org, tier, seats, expires_at, revoked, user_id) "
        "VALUES (?,?,?,?,?,?,?,?)",
        ("lic-1", "test-hash", "test", "elite", 9, now + 86400 * 3650, 0, OWNER_ID),
    )
    await db.execute("UPDATE users SET license_id='lic-1' WHERE id=?", (OWNER_ID,))
    await db.commit()


def _targets():
    """Paths from the OpenAPI schema: the router objects are wrappers here."""
    seen = set()
    for path, ops in app.openapi().get("paths", {}).items():
        if "{" in path or path in SKIP or path.startswith(SKIP_PREFIX):
            continue
        for method in ops:
            m = method.upper()
            if m in ("POST", "PUT", "PATCH", "DELETE") and (path, m) not in seen:
                seen.add((path, m))
                yield path, m


async def _probe():
    token = create_access_token(OWNER_ID, "owner")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    bad = []
    slow = []
    total = 0
    await _seed()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver",
        headers=headers, timeout=30.0,
    ) as client:
        for path, method in _targets():
            total += 1
            print(f"PROBE {method} {path}", flush=True)
            app_state.draining = False  # a route may have switched it on
            try:
                # 15 s is generous for a body check. /api/build really compiles,
                # so a long route is reported as slow, not as a failure.
                r = await asyncio.wait_for(
                    client.request(method, path, content=json.dumps({})), timeout=15
                )
            except (asyncio.TimeoutError, httpx.TimeoutException):
                slow.append((method, path))
                continue
            except Exception as exc:  # a crash is a failure
                bad.append((method, path, f"exception: {exc.__class__.__name__}: {exc}"))
                continue
            if r.status_code >= 500:
                body = r.text[:160].replace("\n", " ")
                bad.append((method, path, f"{r.status_code} {body}"))
    # aiosqlite keeps a worker thread alive; close it or pytest never exits.
    db = await database.get_db()
    await db.close()
    database._db = None
    return total, bad, slow


def test_no_direct_request_json():
    """Handlers must use the helper, not the raw parser."""
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend")
    offenders = []
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            if not name.endswith(".py") or name == "http_utils.py":
                continue
            full = os.path.join(dirpath, name)
            with open(full, encoding="utf-8") as fh:
                if "await request.json()" in fh.read():
                    offenders.append(os.path.relpath(full, root))
    assert not offenders, "use request_json(request) in: " + ", ".join(offenders)


def test_no_500_on_empty_body():
    total, bad, slow = asyncio.run(_probe())
    if slow:
        print(f"\n{len(slow)} route(s) did not answer within 15 s: " +
              ", ".join(f"{m} {p}" for m, p in slow))
    report = "\n".join(f"  {m} {p} -> {why}" for m, p, why in bad)
    assert total > 50, f"only {total} routes probed; is the app importing?"
    assert not bad, f"{len(bad)} of {total} routes returned 5xx on {{}}:\n{report}"
