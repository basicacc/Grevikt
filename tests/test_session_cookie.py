"""Self-contained pytest suite for HttpOnly cookie + WebSocket session auth.

Runs entirely against the in-process ASGI app with a temporary SQLite
database — no running server or static credentials required.
"""

import asyncio
import os
import time
import uuid
from pathlib import Path

import httpx
import pyotp
import pytest
from starlette.testclient import TestClient

os.environ.setdefault("DATABASE_PATH", f"/tmp/grevikt_cookie_init_{uuid.uuid4().hex}.db")

from backend import database  # noqa: E402
from backend import state as app_state  # noqa: E402
from backend.app import app  # noqa: E402
from backend.auth import create_access_token, hash_password  # noqa: E402


@pytest.fixture
def isolated_db(tmp_path):
    """Give each test a clean temporary SQLite database."""
    old_path = database.DB_PATH
    old_db = database._db
    if old_db is not None:
        asyncio.run(old_db.close())
        database._db = None

    database.DB_PATH = Path(tmp_path) / "test.db"

    async def _setup():
        await database.init_db()
        now = int(time.time())
        db = await database.get_db()
        owner_id = f"owner-{uuid.uuid4().hex[:8]}"
        user_id = f"user-{uuid.uuid4().hex[:8]}"
        totp_secret = pyotp.random_base32()
        pw = "TestPass#2026!"

        await db.execute(
            "INSERT INTO users (id, username, password_hash, role, created_at, status, token_version, email_verified) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (owner_id, "test_owner", hash_password(pw), "owner", now, "active", 1, 1),
        )
        await db.execute(
            "INSERT INTO licenses (id, key_hash, org, tier, seats, expires_at, revoked, user_id) "
            "VALUES (?,?,?,?,?,?,?,?)",
            ("lic-owner", f"h-{uuid.uuid4().hex}", "test", "elite", 5, now + 86400 * 30, 0, owner_id),
        )
        await db.execute("UPDATE users SET license_id='lic-owner' WHERE id=?", (owner_id,))
        await db.execute(
            "INSERT INTO totp_secrets (user_id, secret, enabled, pending, created_at) VALUES (?,?,?,?,?)",
            (owner_id, totp_secret, 1, 0, now),
        )

        # Unverified regular user for impersonation / drain tests
        await db.execute(
            "INSERT INTO users (id, username, password_hash, role, created_at, status, token_version, email_verified) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (user_id, "test_user", hash_password(pw), "user", now, "active", 1, 0),
        )
        await db.commit()
        return {
            "owner_id": owner_id,
            "user_id": user_id,
            "password": pw,
            "totp_secret": totp_secret,
        }

    seeded = asyncio.run(_setup())
    yield seeded

    async def _teardown():
        if database._db is not None:
            await database._db.close()
            database._db = None

    asyncio.run(_teardown())
    database.DB_PATH = old_path
    app_state.draining = False


def test_cookie_login_totp_refresh_and_logout_revokes_jti(isolated_db):
    async def _run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
            # 1. Password login returns TOTP challenge, sets no session cookies
            r = await c.post("/api/auth/login", json={
                "username": "test_owner",
                "password": isolated_db["password"],
            })
            assert r.status_code == 200
            d = r.json()
            assert d.get("requires_totp") is True
            assert "grevikt_sid" not in c.cookies

            # 2. TOTP verify sets HttpOnly SameSite=Strict cookies
            code = pyotp.TOTP(isolated_db["totp_secret"]).now()
            r = await c.post("/api/auth/totp/verify", json={
                "totp_pending_token": d["totp_pending_token"],
                "code": code,
            })
            assert r.status_code == 200, r.text
            acc = r.cookies.get("grevikt_sid")
            ref = r.cookies.get("grevikt_rid")
            assert acc and ref
            set_cookie_hdr = " ".join(r.headers.get_list("set-cookie")).lower()
            assert "httponly" in set_cookie_hdr
            assert "samesite=strict" in set_cookie_hdr

            # 3. Cookie alone authenticates protected APIs
            me = await c.get("/api/auth/me")
            assert me.status_code == 200
            assert me.json()["role"] == "owner"
            assert (await c.get("/api/sessions")).status_code == 200
            assert (await c.get("/api/modules")).status_code == 200

            # 4. Bearer header still works for API clients
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as bare:
                assert (await bare.get("/api/sessions")).status_code == 401
                assert (await bare.get(
                    "/api/sessions",
                    headers={"Authorization": f"Bearer {acc}"},
                )).status_code == 200

            # 5. Refresh via cookie alone re-issues grevikt_sid
            r_ref = await c.post("/api/auth/refresh", json={})
            assert r_ref.status_code == 200
            assert "grevikt_sid" in r_ref.cookies

            # 6. Logout clears cookies AND revokes the cookie's refresh token jti
            r_out = await c.post("/api/auth/logout", json={})
            assert r_out.status_code == 200
            assert (await c.get("/api/auth/me")).status_code == 401

            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://testserver",
                cookies={"grevikt_rid": ref},
            ) as replay:
                r_replay = await replay.post("/api/auth/refresh", json={})
                assert r_replay.status_code == 401

    asyncio.run(_run())


def test_totp_enable_login_time_sets_cookies(isolated_db):
    async def _run():
        # Create a fresh operator without TOTP enrolled yet
        now = int(time.time())
        op_id = f"op-{uuid.uuid4().hex[:8]}"
        db = await database.get_db()
        await db.execute(
            "INSERT INTO users (id, username, password_hash, role, created_at, status, token_version, email_verified) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (op_id, "new_op", hash_password(isolated_db["password"]), "operator", now, "active", 1, 1),
        )
        await db.commit()

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
            r = await c.post("/api/auth/login", json={
                "username": "new_op",
                "password": isolated_db["password"],
            })
            assert r.status_code == 200
            d = r.json()
            assert d.get("requires_totp_setup") is True
            pt = d["totp_pending_token"]

            setup = await c.post("/api/auth/totp/setup", json={"totp_pending_token": pt})
            assert setup.status_code == 200
            secret = setup.json()["secret"]

            en = await c.post("/api/auth/totp/enable", json={
                "totp_pending_token": pt,
                "code": pyotp.TOTP(secret).now(),
            })
            assert en.status_code == 200, en.text
            assert en.json().get("access_token")
            assert en.cookies.get("grevikt_sid")
            assert en.cookies.get("grevikt_rid")
            assert (await c.get("/api/auth/me")).status_code == 200

    asyncio.run(_run())


def test_websocket_auth_via_cookie_after_reload(isolated_db):
    # No ?token= query param — simulates browser reload where authToken in memory is null
    token = create_access_token(isolated_db["owner_id"], "owner", token_version=1)
    with TestClient(app) as client:
        with pytest.raises(Exception):
            with client.websocket_connect("/ws/live"):
                pass

        client.cookies.set("grevikt_sid", token)
        with client.websocket_connect("/ws/live") as ws:
            msg = ws.receive_json()
            assert msg["type"] in ("operator_join", "operators_online")


def test_drain_mode_and_impersonation_stop_via_cookie(isolated_db):
    async def _run():
        transport = httpx.ASGITransport(app=app)
        owner_tok = create_access_token(isolated_db["owner_id"], "owner", token_version=1)
        user_tok = create_access_token(isolated_db["user_id"], "user", token_version=1)

        # Drain mode allows owner, rejects normal user with 503
        app_state.draining = True
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver",
            cookies={"grevikt_sid": owner_tok},
        ) as c_owner:
            assert (await c_owner.get("/api/auth/me")).status_code == 200

        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver",
            cookies={"grevikt_sid": user_tok},
        ) as c_user:
            r_drain = await c_user.get("/api/auth/me")
            assert r_drain.status_code == 503
        app_state.draining = False

        # Impersonating an unverified user still allows stopping impersonation
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver",
            cookies={"grevikt_sid": owner_tok},
        ) as c_imp:
            r_imp = await c_imp.post(f"/api/admin/impersonate/{isolated_db['user_id']}", json={})
            assert r_imp.status_code == 200
            r_stop = await c_imp.post("/api/admin/impersonate/stop", json={})
            assert r_stop.status_code == 200
            assert r_stop.json()["user"]["id"] == isolated_db["owner_id"]

    asyncio.run(_run())


def test_invite_redeem_sets_cookies_and_sliding_refresh_mints_new_jwt(isolated_db):
    async def _run():
        import jwt as pyjwt
        from backend.auth import JWT_ALGORITHM, JWT_SECRET

        now = int(time.time())
        db = await database.get_db()
        code = f"INV-{uuid.uuid4().hex[:8]}"
        await db.execute(
            "INSERT INTO invites (id, code, tier, max_uses, uses, created_by, created_at, active, role) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (f"inv-{uuid.uuid4().hex[:8]}", code, "elite", 1, 0, isolated_db["owner_id"], now, 1, "user"),
        )
        await db.commit()

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
            r = await c.post(f"/api/auth/invite/{code}/redeem", json={
                "username": "invited_op",
                "password": isolated_db["password"],
                "email": "invited@example.invalid",
            })
            assert r.status_code == 200, r.text
            assert r.cookies.get("grevikt_sid")
            assert r.cookies.get("grevikt_rid")

        # Aged cookie (> half of access lifetime) must slide forward with a fresh exp
        stale_tok = pyjwt.encode(
            {
                "sub": isolated_db["owner_id"],
                "role": "owner",
                "type": "access",
                "tv": 1,
                "iat": now - 600,
                "exp": now + 300,
            },
            JWT_SECRET,
            algorithm=JWT_ALGORITHM,
        )
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver",
            cookies={"grevikt_sid": stale_tok},
        ) as c_slide:
            r_me = await c_slide.get("/api/auth/me")
            assert r_me.status_code == 200
            new_tok = r_me.cookies.get("grevikt_sid")
            assert new_tok and new_tok != stale_tok
            new_claims = pyjwt.decode(new_tok, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            assert new_claims["exp"] > now + 300

    asyncio.run(_run())
