"""ld.so.preload build settings: the install path the stub and the module share."""

from backend.codegen.compiler import _preload_settings


def _cfg(methods, name="kmod-helper"):
    return {"capabilities": [{"name": "persistence", "linux_methods": methods,
                              "linux_service_name": name}]}


def test_selected_method_gives_one_path_used_by_both_parts():
    name, libdir = _preload_settings(_cfg(["ld_preload"]))
    assert name == "kmod-helper"
    assert libdir == "/usr/local/lib/.kmod-helper"


def test_other_methods_do_not_trigger_it():
    assert _preload_settings(_cfg(["crontab", "bashrc"])) is None


def test_no_persistence_capability():
    assert _preload_settings({"capabilities": [{"name": "shell"}]}) is None


def test_service_name_is_sanitised():
    name, libdir = _preload_settings(_cfg(["ld_preload"], name="../../etc/passwd"))
    assert "/" not in name and name
    assert libdir == f"/usr/local/lib/.{name}"


def test_empty_service_name_falls_back():
    name, _ = _preload_settings(_cfg(["ld_preload"], name=""))
    assert name == "systemd-resolved-helper"
