"""Exfil retention: old rows and their files must go, spoke rows keep their file.

Runs against a temporary SQLite database and a temporary exfil directory.
"""

import asyncio
import json
import os
import time
import uuid
from pathlib import Path

import pytest

os.environ.setdefault("DATABASE_PATH", f"/tmp/grevikt_retention_init_{uuid.uuid4().hex}.db")

from backend import database  # noqa: E402
from backend import state as app_state  # noqa: E402


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Fresh database plus a fresh exfil directory, both temporary."""
    old_path = database.DB_PATH
    old_db = database._db
    if old_db is not None:
        asyncio.run(old_db.close())
        database._db = None
    database.DB_PATH = Path(tmp_path) / "test.db"

    exfil_dir = Path(tmp_path) / "exfil"
    exfil_dir.mkdir()
    monkeypatch.setattr(app_state, "get_exfil_dir", lambda: exfil_dir)

    async def _setup():
        await database.init_db()
    asyncio.run(_setup())

    yield exfil_dir

    if database._db is not None:
        asyncio.run(database._db.close())
        database._db = None
    database.DB_PATH = old_path


def _insert(rel_path, ts, spoke_id=None):
    payload = {"rel_path": rel_path}
    if spoke_id:
        payload["spoke_id"] = spoke_id

    async def _go():
        db = await database.get_db()
        await db.execute(
            "INSERT INTO live_events (ts, type, data_json) VALUES (?,?,?)",
            (ts, "exfil", json.dumps(payload)))
        await db.commit()
    asyncio.run(_go())


def _count():
    async def _go():
        db = await database.get_db()
        rows = await db.execute_fetchall(
            "SELECT id FROM live_events WHERE type = 'exfil'")
        return len(rows)
    return asyncio.run(_go())


def test_zero_days_keeps_everything(env):
    from backend.exfil_retention import cleanup_old_exfil

    old_file = env / "sess" / "a.txt"
    old_file.parent.mkdir(parents=True)
    old_file.write_text("x")
    _insert("sess/a.txt", int(time.time()) - 86400 * 90)

    report = asyncio.run(cleanup_old_exfil(retention_days=0))
    assert report["enabled"] is False
    assert _count() == 1
    assert old_file.exists()


def test_old_row_and_file_are_removed(env):
    from backend.exfil_retention import cleanup_old_exfil

    old_file = env / "sess" / "old.txt"
    old_file.parent.mkdir(parents=True)
    old_file.write_text("secret")

    fresh_file = env / "sess" / "new.txt"
    fresh_file.write_text("keep me")

    _insert("sess/old.txt", int(time.time()) - 86400 * 30)
    _insert("sess/new.txt", int(time.time()))

    report = asyncio.run(cleanup_old_exfil(retention_days=7))

    assert report["enabled"] is True
    assert report["rows"] == 1
    assert report["files"] == 1
    assert not old_file.exists()
    assert fresh_file.exists()
    assert _count() == 1


def test_spoke_row_drops_but_its_file_is_not_touched(env):
    from backend.exfil_retention import cleanup_old_exfil

    # A spoke's file lives on the remote node; a local file with that name must
    # not be deleted by the retention job.
    local = env / "sess" / "spoke.txt"
    local.parent.mkdir(parents=True)
    local.write_text("local copy")

    _insert("sess/spoke.txt", int(time.time()) - 86400 * 30, spoke_id="spoke-1")

    report = asyncio.run(cleanup_old_exfil(retention_days=7))

    assert report["rows"] == 1
    assert report["files"] == 0
    assert local.exists()


def test_path_outside_the_exfil_dir_is_not_deleted(env):
    from backend.exfil_retention import cleanup_old_exfil

    outside = env.parent / "outside.txt"
    outside.write_text("not ours")
    _insert("../outside.txt", int(time.time()) - 86400 * 30)

    report = asyncio.run(cleanup_old_exfil(retention_days=7))

    assert report["rows"] == 1
    assert report["files"] == 0
    assert outside.exists()
