"""One answer for "your MSF instance is not ready".

Sessions/vulns/creds/modules used to disagree: 200 [], 200 {..., msf_ready:
false}, and 503 {"detail": ...}. The UI turned all three into an empty list, so
an operator could not tell "booting" from "nothing found".
"""

import pytest

from backend.routes import exploit


def test_no_user_instance_is_not_ready():
    assert exploit._user_inst_ready("does-not-exist") is False


def test_not_ready_body_has_one_shape():
    resp = exploit._msf_not_ready()
    assert resp.status_code == 503
    import json
    body = json.loads(resp.body)
    assert body == {
        "ok": False,
        "msf_ready": False,
        "error": exploit.MSF_NOT_READY_MSG,
    }
    assert "detail" not in body, "FastAPI's detail shape must not leak here"
