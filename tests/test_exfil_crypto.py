"""Encryption at rest for exfil files."""

import io
import os
import stat
import zipfile
from pathlib import Path

import pytest

from backend import exfil_crypto as ec


@pytest.fixture(autouse=True)
def _fresh_key(tmp_path, monkeypatch):
    monkeypatch.delenv("GREVIKT_EXFIL_KEY", raising=False)
    monkeypatch.delenv("GREVIKT_EXFIL_ENC", raising=False)
    monkeypatch.setattr(ec, "key_path", lambda: tmp_path / "data" / "exfil.key")
    ec.reset_key_cache()
    yield
    ec.reset_key_cache()


def test_round_trip_and_magic(tmp_path):
    data = b"login: admin password: hunter2\n" * 40
    blob = ec.encrypt_bytes(data)
    assert blob.startswith(ec.MAGIC)
    assert data not in blob
    assert ec.decrypt_bytes(blob) == data


def test_key_file_is_private(tmp_path):
    ec.encrypt_bytes(b"x")
    kp = tmp_path / "data" / "exfil.key"
    assert kp.exists() and len(kp.read_bytes()) == 32
    assert stat.S_IMODE(kp.stat().st_mode) == 0o600


def test_key_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv("GREVIKT_EXFIL_KEY", "ab" * 32)
    blob = ec.encrypt_bytes(b"secret")
    assert ec.decrypt_bytes(blob) == b"secret"


def test_plaintext_files_still_read(tmp_path):
    p = tmp_path / "old.txt"
    p.write_bytes(b"written before encryption existed")
    assert not ec.is_encrypted(p)
    assert ec.read_exfil_bytes(p) == b"written before encryption existed"


def test_write_then_read_file(tmp_path):
    p = tmp_path / "shot.jpg"
    ec.write_exfil_bytes(p, b"\xff\xd8\xff\xe0binary")
    assert ec.is_encrypted(p)
    assert b"binary" not in p.read_bytes()
    assert ec.read_exfil_bytes(p) == b"\xff\xd8\xff\xe0binary"


def test_encrypt_in_place_is_idempotent(tmp_path):
    p = tmp_path / "k.txt"
    p.write_bytes(b"keylog")
    ec.encrypt_in_place(p)
    first = p.read_bytes()
    ec.encrypt_in_place(p)
    assert p.read_bytes() == first
    assert ec.read_exfil_bytes(p) == b"keylog"


def test_off_switch_keeps_files_readable(tmp_path, monkeypatch):
    monkeypatch.setenv("GREVIKT_EXFIL_ENC", "off")
    p = tmp_path / "plain.txt"
    ec.write_exfil_bytes(p, b"visible")
    assert p.read_bytes() == b"visible"
    assert not ec.is_encrypted(p)
    assert ec.read_exfil_bytes(p) == b"visible"


def test_archive_holds_plaintext(tmp_path, monkeypatch):
    from backend import exfil_archiver
    from backend import state

    monkeypatch.setattr(state, "get_exfil_dir", lambda: tmp_path, raising=False)
    monkeypatch.setattr(exfil_archiver, "get_exfil_dir", lambda: tmp_path)
    sess = tmp_path / "10.0.0.5_lab_lab"
    (sess / "creds").mkdir(parents=True)
    ec.write_exfil_bytes(sess / "creds" / "creds_1.txt", b"user=lab pass=lab")
    (sess / "creds" / "creds_1.txt.meta").write_text("{}")

    blob, count = exfil_archiver._zip_user_exfil("u1", ["10.0.0.5_lab_lab"])
    assert count == 1
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        names = zf.namelist()
        assert names == ["10.0.0.5_lab_lab/creds/creds_1.txt"]
        assert zf.read(names[0]) == b"user=lab pass=lab"
