"""Unit and integration tests for auth primitives, /healthz, license rate limits, and exfil pruning."""

import asyncio
import json
import os
import time
import uuid
from pathlib import Path

import httpx
import pytest

os.environ.setdefault("DATABASE_PATH", f"/tmp/grevikt_auth_init_{uuid.uuid4().hex}.db")

from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402

from backend import database  # noqa: E402
from backend import license as lic  # noqa: E402
from backend import state as app_state  # noqa: E402
from backend.app import app  # noqa: E402
from backend.auth import (  # noqa: E402
    TOTP_PURPOSE_ENROLL,
    check_password,
    consume_totp_pending_token,
    create_access_token,
    create_refresh_token,
    create_totp_pending_token,
    decode_access_token,
    decode_refresh_token,
    decode_totp_pending_token,
    hash_password,
    totp_pending_burned,
)
from backend.routes import admin_routes
from backend.routes.admin import licenses as admin_licenses  # noqa: E402
from backend.totp import generate_backup_codes, hash_backup_code, verify_backup_code  # noqa: E402


@pytest.fixture
def temp_env(tmp_path, monkeypatch):
    old_path = database.DB_PATH
    old_db = database._db
    if old_db is not None:
        asyncio.run(old_db.close())
        database._db = None

    database.DB_PATH = Path(tmp_path) / "auth.db"
    exfil_dir = tmp_path / "exfil"
    exfil_dir.mkdir()
    monkeypatch.setattr(app_state, "_DEFAULT_EXFIL_DIR", exfil_dir)
    monkeypatch.setattr(app_state, "get_exfil_dir", lambda: exfil_dir)

    async def _setup():
        await database.init_db()
        now = int(time.time())
        db = await database.get_db()
        owner_id = f"owner-{uuid.uuid4().hex[:8]}"
        await db.execute(
            "INSERT INTO users (id, username, password_hash, role, created_at, status, token_version, email_verified) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (owner_id, "auth_owner", hash_password("Secret#2026!"), "owner", now, "active", 2, 1),
        )
        await db.commit()
        return {"owner_id": owner_id, "exfil_dir": exfil_dir}

    ctx = asyncio.run(_setup())
    yield ctx

    async def _teardown():
        if database._db is not None:
            await database._db.close()
            database._db = None

    asyncio.run(_teardown())
    database.DB_PATH = old_path
    app_state.draining = False
    admin_licenses._license_create_attempts.clear()


def test_password_and_backup_codes():
    pw = "S3cure!Pass#2026"
    h = hash_password(pw)
    assert check_password(pw, h)
    assert not check_password("wrong", h)

    codes = generate_backup_codes()
    assert len(codes) >= 4
    hashes = [hash_backup_code(c) for c in codes]
    assert verify_backup_code(codes[0], hashes[0])
    assert verify_backup_code(codes[0].replace("-", "").lower(), hashes[0])
    assert not verify_backup_code("XXXX-XXXX-XXXX-XXXX", hashes[0])


def test_jwt_type_isolation_and_pending_single_use():
    acc = create_access_token("u1", "owner", token_version=1)
    ref, jti = create_refresh_token("u1", token_version=1)
    assert jti
    assert decode_access_token(acc) is not None
    assert decode_refresh_token(acc) is None
    assert decode_refresh_token(ref) is not None
    assert decode_access_token(ref) is None

    pt = create_totp_pending_token("u1", purpose=TOTP_PURPOSE_ENROLL)
    data = decode_totp_pending_token(pt)
    assert data is not None
    assert not totp_pending_burned(data)
    assert consume_totp_pending_token(data) is True
    assert totp_pending_burned(data)
    assert consume_totp_pending_token(data) is False


def test_token_version_mismatch_rejected(temp_env):
    async def _run():
        stale = create_access_token(temp_env["owner_id"], "owner", token_version=1)
        valid = create_access_token(temp_env["owner_id"], "owner", token_version=2)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
            r_stale = await c.get("/api/auth/me", headers={"Authorization": f"Bearer {stale}"})
            assert r_stale.status_code == 401
            r_ok = await c.get("/api/auth/me", headers={"Authorization": f"Bearer {valid}"})
            assert r_ok.status_code == 200

    asyncio.run(_run())


def test_healthz_and_exfil_prune_and_license_rate_limit(temp_env, monkeypatch):
    # Ephemeral signing key so /api/admin/license/create works in CI without keys/ on disk
    priv = Ed25519PrivateKey.generate()
    pub_hex = priv.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    ).hex()
    priv_path = temp_env["exfil_dir"].parent / "ed25519_private.pem"
    priv_path.write_bytes(
        priv.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    monkeypatch.setattr(lic, "LICENSE_PUBKEY_HEX", pub_hex)
    monkeypatch.setattr(lic, "_PRIVATE_KEY_PATH", priv_path)
    monkeypatch.setattr(admin_licenses, "LICENSE_PUBKEY_HEX", pub_hex, raising=False)

    async def _run():
        # Seed one valid exfil file, one missing local exfil row, and one spoke row
        edir = temp_env["exfil_dir"]
        live_file = edir / "sess1" / "screenshots" / "ok.png"
        live_file.parent.mkdir(parents=True)
        live_file.write_bytes(b"PNG")
        await database.insert_live_event({
            "type": "exfil", "session": "sess1", "rel_path": "sess1/screenshots/ok.png", "ts": 100
        })
        await database.insert_live_event({
            "type": "exfil", "session": "sess1", "rel_path": "sess1/screenshots/gone.png", "ts": 101
        })
        await database.insert_live_event({
            "type": "exfil", "session": "sess2", "rel_path": "sess2/a.png", "spoke_id": "spoke-1", "ts": 102
        })
        app_state.exfil_events[:] = [
            {"type": "exfil", "session": "sess1", "rel_path": "sess1/screenshots/gone.png", "ts": 101},
            {"type": "exfil", "session": "sess1", "rel_path": "sess1/screenshots/ok.png", "ts": 100},
        ]

        tok = create_access_token(temp_env["owner_id"], "owner", token_version=2)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://testserver",
            headers={"Authorization": f"Bearer {tok}"},
        ) as c:
            h1 = await c.get("/healthz")
            assert h1.status_code == 200
            assert h1.json()["status"] == "ok"
            assert h1.json()["db"] == "ok"

            app_state.draining = True
            h2 = await c.get("/healthz")
            assert h2.status_code == 503
            assert h2.json()["status"] == "draining"
            app_state.draining = False

            pr = await c.post("/api/admin/exfil/prune", json={})
            assert pr.status_code == 200
            assert pr.json()["removed_db"] == 1
            assert pr.json()["removed_mem"] == 1
            remaining = await database.get_live_events(event_type="exfil")
            assert {e["rel_path"] for e in remaining} == {"sess1/screenshots/ok.png", "sess2/a.png"}

            # Rate limit check on /api/admin/license/create + audit log records license_id only
            monkeypatch.setattr(admin_licenses, "_license_create_max", 2)
            r1 = await c.post("/api/admin/license/create", json={"org": "o1", "tier": "basic", "days": 7})
            assert r1.status_code == 200
            lic_id = r1.json()["license_id"]
            r2 = await c.post("/api/admin/license/create", json={"org": "o2", "tier": "basic", "days": 7})
            assert r2.status_code == 200
            r3 = await c.post("/api/admin/license/create", json={"org": "o3", "tier": "basic", "days": 7})
            assert r3.status_code == 429

            db = await database.get_db()
            rows = await db.execute_fetchall(
                "SELECT detail_json FROM audit_log WHERE action = 'admin_create_license' ORDER BY created_at ASC"
            )
            assert rows
            details = json.loads(rows[0]["detail_json"])
            assert details["license_id"] == lic_id
            assert "license_key" not in details

    asyncio.run(_run())
