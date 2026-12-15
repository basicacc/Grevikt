"""Two-person approval for destructive commands.

``selfdestruct`` and ``encrypt`` destroy the target's data and cannot be undone.
One operator must not send them alone: the first request is held, and a second,
different account must approve it. Approval expires, and it can be used once.

Flow:

1. ``POST /api/sessions/{id}/command {cmd: "encrypt", arg: "/home"}``
   → 202, body ``{"approval_required": true, "approval_id": "..."}``.
2. A second operator calls ``POST /api/approvals/{approval_id}/approve``.
3. The first operator repeats the same call with ``approval_id`` in the body.
   The command goes out and the approval is marked used.

The store is in memory, like the session tables: a restart drops pending
approvals, which is the safe direction (nothing is sent without approval).

A deployment with only one account cannot satisfy the rule. Set
``GREVIKT_TWO_PERSON=off`` to turn the gate off; every use of a destructive
command is still written to the audit log.
"""

from __future__ import annotations

import os
import secrets
import time
from dataclasses import dataclass

ENABLED = os.environ.get("GREVIKT_TWO_PERSON", "on").strip().lower() not in (
    "0", "off", "false", "no")

# Commands that destroy data or the host. Aliases are included so a typo or an
# older UI name does not slip past the check.
DESTRUCTIVE_COMMANDS: frozenset[str] = frozenset({
    "selfdestruct",
    "self_destruct",
    "wiper",
    "wipe",
    "encrypt",
    "ransomware",
    "cryptolocker",
})

# A held request waits this long for the second operator.
APPROVAL_TTL_SECONDS = 15 * 60

# Bulk commands target more than one session; store this as the target.
BULK_TARGET = "*"


@dataclass
class Approval:
    id: str
    session_id: str
    cmd: str
    arg: str
    requester_id: str
    requester: str
    created_at: float
    expires_at: float
    status: str = "pending"          # pending | approved | used | denied
    approver_id: str = ""
    approver: str = ""
    approved_at: float = 0.0

    def public(self) -> dict:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "cmd": self.cmd,
            "arg": self.arg,
            "requester": self.requester,
            "requester_id": self.requester_id,
            "created_at": int(self.created_at),
            "expires_at": int(self.expires_at),
            "status": self.status,
            "approver": self.approver,
            "approved_at": int(self.approved_at) if self.approved_at else 0,
        }


_approvals: dict[str, Approval] = {}


def reset() -> None:
    """Drop all approvals. Tests use this; a restart does the same."""
    _approvals.clear()


def requires_approval(cmd: str) -> bool:
    if not ENABLED:
        return False
    return (cmd or "").strip().lower() in DESTRUCTIVE_COMMANDS


def _expired(a: Approval, now: float | None = None) -> bool:
    return (now or time.time()) > a.expires_at


def _sweep(now: float | None = None) -> None:
    """Mark expired pending or approved approvals and drop old used ones."""
    now = now or time.time()
    for a in list(_approvals.values()):
        if a.status in ("pending", "approved") and _expired(a, now):
            a.status = "expired"
        if a.status in ("used", "denied", "expired") and now - a.created_at > 3600:
            _approvals.pop(a.id, None)


def request_approval(session_id: str, cmd: str, arg: str,
                     requester_id: str, requester: str) -> Approval:
    """Hold a destructive command. Repeats of the same request share one entry."""
    now = time.time()
    _sweep(now)
    for a in _approvals.values():
        if (a.status == "pending" and a.session_id == session_id
                and a.cmd == cmd and a.arg == arg
                and a.requester_id == requester_id and not _expired(a, now)):
            return a
    a = Approval(
        id=secrets.token_hex(8),
        session_id=session_id,
        cmd=cmd,
        arg=arg,
        requester_id=requester_id,
        requester=requester,
        created_at=now,
        expires_at=now + APPROVAL_TTL_SECONDS,
    )
    _approvals[a.id] = a
    return a


def get(approval_id: str) -> Approval | None:
    _sweep()
    return _approvals.get(approval_id or "")


def approve(approval_id: str, approver_id: str, approver: str) -> Approval:
    """Second operator approves. Raises ValueError on any illegal transition."""
    a = get(approval_id)
    if a is None:
        raise ValueError("approval not found")
    if a.status != "pending":
        raise ValueError(f"approval is {a.status}")
    if a.requester_id and approver_id == a.requester_id:
        raise ValueError("the requester cannot approve their own request")
    a.status = "approved"
    a.approver_id = approver_id
    a.approver = approver
    a.approved_at = time.time()
    return a


def deny(approval_id: str, approver_id: str, approver: str) -> Approval:
    a = get(approval_id)
    if a is None:
        raise ValueError("approval not found")
    if a.status != "pending":
        raise ValueError(f"approval is {a.status}")
    a.status = "denied"
    a.approver_id = approver_id
    a.approver = approver
    return a


def list_approvals(status: str = "pending", session_id: str = "") -> list[Approval]:
    _sweep()
    out = []
    for a in _approvals.values():
        if status and a.status != status:
            continue
        if session_id and a.session_id not in (session_id, BULK_TARGET):
            continue
        out.append(a)
    out.sort(key=lambda x: x.created_at, reverse=True)
    return out


def consume(approval_id: str, session_id: str, cmd: str, arg: str,
            requester_id: str) -> Approval:
    """Use an approval once. Raises ValueError when it does not match."""
    a = get(approval_id)
    if a is None:
        raise ValueError("approval not found")
    if a.status != "approved":
        raise ValueError(f"approval is {a.status}, not approved")
    if a.cmd != cmd or a.arg != arg:
        raise ValueError("approval is for a different command")
    if a.session_id not in (session_id, BULK_TARGET):
        raise ValueError("approval is for a different session")
    if a.requester_id and requester_id and requester_id != a.requester_id:
        raise ValueError("approval belongs to another operator")
    a.status = "used"
    return a
