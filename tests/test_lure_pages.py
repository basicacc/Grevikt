"""The delivery pages must run their own inline script.

The app policy is ``script-src 'self'``, which blocks inline script. The lure and
ClickFix pages depend on inline script for the download button and the clipboard
copy, so ``/dl/`` must get a policy that allows it.
"""

import tempfile
from pathlib import Path


def _client(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from backend import state
    from backend.app import app

    monkeypatch.setattr(state, "OUTPUT_DIR", tmp_path, raising=False)
    monkeypatch.setattr(state, "get_output_dir", lambda: tmp_path, raising=False)
    return TestClient(app)


def _make_build(tmp_path: Path, token: str, page: str):
    d = tmp_path / "bld_test"
    d.mkdir(parents=True, exist_ok=True)
    (d / "lure_token.txt").write_text(token, encoding="utf-8")
    (d / "lure_clickfix.html").write_text(page, encoding="utf-8")
    return d


def test_clickfix_page_is_served_with_inline_script_allowed(monkeypatch, tmp_path):
    from backend.routes import phish

    _make_build(tmp_path, "tok123", "<html><script>var CMD='x';</script></html>")
    monkeypatch.setattr(phish, "_build_for_token", lambda t: tmp_path / "bld_test" if t == "tok123" else None)

    client = _client(monkeypatch, tmp_path)
    r = client.get("/dl/tok123/clickfix")
    assert r.status_code == 200
    assert "var CMD" in r.text
    csp = r.headers.get("content-security-policy", "")
    assert "unsafe-inline" in csp, csp


def test_unknown_token_goes_to_the_decoy(monkeypatch, tmp_path):
    from backend.routes import phish

    monkeypatch.setattr(phish, "_build_for_token", lambda t: None)
    client = _client(monkeypatch, tmp_path)
    r = client.get("/dl/nope/clickfix", follow_redirects=False)
    assert r.status_code == 302


def test_app_pages_keep_the_strict_policy(monkeypatch, tmp_path):
    client = _client(monkeypatch, tmp_path)
    r = client.get("/healthz")
    csp = r.headers.get("content-security-policy", "")
    assert "script-src 'self'" in csp, csp
    assert "script-src 'self' 'unsafe-inline'" not in csp, csp
