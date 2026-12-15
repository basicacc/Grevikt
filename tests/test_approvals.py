"""Two-person approval: destructive commands need a second, different operator."""

import time

import pytest

from backend import approvals


@pytest.fixture(autouse=True)
def clean():
    approvals.reset()
    yield
    approvals.reset()


def test_destructive_names_are_recognised():
    for cmd in ("selfdestruct", "wiper", "encrypt", "ransomware", "Encrypt"):
        assert approvals.requires_approval(cmd) is True
    for cmd in ("proclist", "fs", "shell", ""):
        assert approvals.requires_approval(cmd) is False


def test_gate_can_be_turned_off(monkeypatch):
    monkeypatch.setattr(approvals, "ENABLED", False)
    assert approvals.requires_approval("encrypt") is False


def test_request_then_approve_then_use():
    a = approvals.request_approval("sess1", "encrypt", "/home", "userA", "alice")
    assert a.status == "pending"

    approved = approvals.approve(a.id, "userB", "bob")
    assert approved.status == "approved"
    assert approved.approver == "bob"

    used = approvals.consume(a.id, "sess1", "encrypt", "/home", "userA")
    assert used.status == "used"
    # One approval, one send.
    with pytest.raises(ValueError):
        approvals.consume(a.id, "sess1", "encrypt", "/home", "userA")


def test_requester_cannot_approve_own_request():
    a = approvals.request_approval("sess1", "selfdestruct", "", "userA", "alice")
    with pytest.raises(ValueError, match="own request"):
        approvals.approve(a.id, "userA", "alice")
    assert approvals.get(a.id).status == "pending"


def test_approval_is_bound_to_command_and_session():
    a = approvals.request_approval("sess1", "encrypt", "/home", "userA", "alice")
    approvals.approve(a.id, "userB", "bob")
    with pytest.raises(ValueError, match="different command"):
        approvals.consume(a.id, "sess1", "selfdestruct", "", "userA")
    with pytest.raises(ValueError, match="different session"):
        approvals.consume(a.id, "sess2", "encrypt", "/home", "userA")
    with pytest.raises(ValueError, match="another operator"):
        approvals.consume(a.id, "sess1", "encrypt", "/home", "userC")


def test_bulk_approval_covers_any_session():
    a = approvals.request_approval(approvals.BULK_TARGET, "selfdestruct", "wipe",
                                   "userA", "alice")
    approvals.approve(a.id, "userB", "bob")
    used = approvals.consume(a.id, "any-session", "selfdestruct", "wipe", "userA")
    assert used.status == "used"


def test_repeat_request_reuses_pending_entry():
    a = approvals.request_approval("sess1", "encrypt", "/home", "userA", "alice")
    b = approvals.request_approval("sess1", "encrypt", "/home", "userA", "alice")
    assert a.id == b.id
    assert len(approvals.list_approvals()) == 1


def test_pending_approval_expires():
    a = approvals.request_approval("sess1", "encrypt", "/home", "userA", "alice")
    a.expires_at = time.time() - 1
    approvals._sweep()
    assert approvals.get(a.id).status == "expired"
    with pytest.raises(ValueError):
        approvals.approve(a.id, "userB", "bob")


def test_denied_approval_cannot_be_used():
    a = approvals.request_approval("sess1", "encrypt", "/home", "userA", "alice")
    approvals.deny(a.id, "userB", "bob")
    with pytest.raises(ValueError, match="denied"):
        approvals.consume(a.id, "sess1", "encrypt", "/home", "userA")
