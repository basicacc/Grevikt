"""Per-instance Metasploit RPC credentials.

There is no shared MSF_PASS any more: every instance gets its own random
password, stored 0600 in private/msf/ and never returned by the admin API.
"""

import os
import stat
from pathlib import Path

import pytest

from backend import msf_manager


@pytest.fixture()
def cred_dir(tmp_path, monkeypatch):
    """Point the credential store at a throwaway directory."""
    d = tmp_path / "msf"
    monkeypatch.setattr(msf_manager, "_CRED_DIR", d)
    monkeypatch.setattr(msf_manager, "_msf_pass", None)
    return d


def test_password_is_generated_stored_and_stable(cred_dir):
    first = msf_manager._get_pass()
    assert len(first) >= 20, "password must be long enough to matter"

    path = msf_manager._cred_path("admin")
    assert path.exists()
    mode = stat.S_IMODE(path.stat().st_mode)
    assert mode == 0o600, f"credential file mode is {oct(mode)}, must be 0600"
    assert path.read_text().strip() == first

    # Second call must not mint a new one, or a restart would orphan msfrpcd.
    assert msf_manager._get_pass() == first


def test_each_scope_has_its_own_password(cred_dir):
    admin = msf_manager._load_or_create_pass("admin")
    alice = msf_manager._load_or_create_pass("user_alice")
    bob = msf_manager._load_or_create_pass("user_bob")
    assert len({admin, alice, bob}) == 3, "instances must not share a password"
    # Reloading one scope returns the same value, independently of the others.
    assert msf_manager._load_or_create_pass("user_alice") == alice


def test_rotation_persists_and_drops_cached_token(cred_dir):
    msf_manager._load_or_create_pass("admin")
    msf_manager._msf_token = "stale-token"
    msf_manager.set_admin_pass("rotated-secret-value")
    assert msf_manager._msf_token is None, "cached token must be dropped on rotation"
    assert msf_manager._get_pass() == "rotated-secret-value"
    assert msf_manager._cred_path("admin").read_text().strip() == "rotated-secret-value"


def test_no_shared_password_remains_in_config():
    from backend import server_config
    assert "msf_pass" not in server_config.DEFAULTS, (
        "MSF_PASS came back — one leaked .env would expose every operator's RPC"
    )
