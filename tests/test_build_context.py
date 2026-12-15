"""Every target and module set must render a complete context.

The templates run under a strict Jinja environment, so a missing key raises.
These tests render each target/module combination into a temporary output
directory and assert on the result, which catches a context gap without needing
a compiler or a toolchain.
"""

import os
import uuid

import pytest

os.environ.setdefault("DATABASE_PATH", f"/tmp/grevikt_buildctx_{uuid.uuid4().hex}.db")

from backend.codegen import compiler  # noqa: E402
from backend.codegen.catalog import MODULE_CATALOG, option_default  # noqa: E402


def base_config(os_name, modules, transport="tcp"):
    return {
        "name": f"t_{os_name}_{transport}",
        "transport": transport,
        "c2_host": "example.test",
        "c2_port": 8443,
        "target": {"os": os_name, "arch": "x64"},
        "capabilities": [{"name": m} for m in modules],
        "obfuscation": {},
    }


MINIMAL = ["shell"]
COMMON = ["shell", "recon", "file_exfil", "persistence"]
HEAVY = ["shell", "recon", "file_exfil", "persistence", "credentials", "screenshot",
         "keylogger", "process_inject", "evasion", "watchdog", "clipboard"]


@pytest.fixture
def out_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(compiler, "get_output_dir", lambda: tmp_path)
    return tmp_path


@pytest.mark.parametrize("os_name", ["windows", "linux"])
@pytest.mark.parametrize("modules", [MINIMAL, COMMON, HEAVY], ids=["minimal", "common", "heavy"])
@pytest.mark.parametrize("transport", ["tcp", "http"])
def test_context_renders_for_each_target(out_dir, os_name, modules, transport):
    cfg = base_config(os_name, modules, transport)
    build_dir = compiler.generate_source(cfg)

    main_c = (build_dir / "main.c").read_text()
    assert "int main" in main_c or "DllMain" in main_c
    # One module file per enabled capability, plus the always-on core.
    for mod in modules:
        assert (build_dir / f"mod_{mod}.c").exists(), f"mod_{mod}.c missing"
    assert (build_dir / "c2_cmd.c").exists()
    assert (build_dir / "mod_sysinfo.c").exists()
    # Defaults come from the catalogue, not from a second hard-coded copy.
    recon_defaults = option_default("recon", "checks")
    assert set(recon_defaults or []) >= {"system_info", "network"}


def test_macos_build_has_the_sysinfo_module(out_dir):
    cfg = base_config("macos", COMMON)
    from backend.codegen.macos_compiler import generate_macos_source
    build_dir = generate_macos_source(cfg)

    sysinfo = (build_dir / "mod_sysinfo.c").read_text()
    assert "__APPLE__" in sysinfo
    # The macOS branch must use libproc, not /proc.
    assert "libproc.h" in sysinfo
    assert "proc_listallpids" in sysinfo
    cmd = (build_dir / "c2_cmd.c").read_text()
    assert 'strcmp(cmd, "proclist")' in cmd


def test_catalogue_defaults_are_the_single_source():
    recon = option_default("recon", "checks")
    evasion = option_default("evasion", "techniques")
    assert isinstance(recon, list) and recon
    assert isinstance(evasion, list) and evasion
    # The compiler must not keep a private copy of either list.
    source = (compiler.__file__)
    text = open(source).read()
    assert 'default_recon_checks = ["system_info"' not in text
    assert "from .catalog import option_default" in text


def test_failed_build_is_not_a_200():
    from backend.routes.build import _build_response

    failed = {"status": "error", "errors": ["gcc: boom"], "build_id": "b1"}
    ok_admin = _build_response(dict(failed), True)
    ok_user = _build_response(dict(failed), False)
    assert ok_admin.status_code == 422
    assert ok_user.status_code == 422
    # Compiler output stays with the operator.
    assert b"gcc: boom" in ok_admin.body
    assert b"gcc: boom" not in ok_user.body

    good = _build_response({"status": "success", "binary": "a.exe"}, False)
    assert good.status_code == 200
