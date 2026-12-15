---
tags: [grevikt, macos, templates, c]
---

# macOS Templates

All macOS templates live in `templates/macos/`. The build system is in [[macos-build]].

---

## Core Templates

| Template | Output File | Purpose |
|---|---|---|
| `c2_main.c.j2` | `c2_main.c` | Main entry point; starts C2 loop, loads modules |
| `c2_exfil.c/h.j2` | `c2_exfil.c/h` | Exfil functions — uploads data to C2 server |
| `c2_cmd.c/h.j2` | `c2_cmd.h` | Command dispatch and argument parsing |
| `c2_crypto.c/h.j2` | `c2_crypto.c/h` | SEAL encryption (ChaCha20 + RSA) for macOS |
| `c2_encode.c/h.j2` | `c2_encode.c/h` | Base64 / hex encoding helpers |

---

## Launch Agent / Persistence

| Template | Output File | Purpose |
|---|---|---|
| `launchagent.plist.j2` | `com.apple.update.plist` | LaunchAgent plist for `~/Library/LaunchAgents/` persistence |
| `Info.plist.j2` | `Info.plist` | App bundle metadata (CFBundleIdentifier, version, etc.) |

---

## Module Templates (`macos/modules/`)

| Template | Lang | Purpose |
|---|---|---|
| `mod_camera.m/h.j2` | Obj-C | AVFoundation camera: one JPEG frame via fork-child; exfil tag `CAMERA` |
| `mod_clipboard.c/h.j2` | C | Clipboard snapshot via `launchctl asuser <uid> pbpaste` |
| `mod_credentials.c/h.j2` | C | Keychain bplist extraction, Safari/Chrome profile files |
| `mod_encrypt.c/h.j2` | C | File encryption (ransomware module) |
| `mod_evasion.c/h.j2` | C | VM/sandbox/debugger detection via `sysctl` |
| `mod_file_exfil.c/h.j2` | C | Targeted file upload by path or glob |
| `mod_keylogger.c/h.j2` | C | CGEventTap keyboard hook (requires Accessibility permission) |
| `mod_microphone.m/h.j2` | Obj-C | AVAudioRecorder AAC/m4a capture; exfil tag `MICROPHONE` |
| `mod_miner.c/h.j2` | C | RandomX CPU miner (embedded `.dylib`) |
| `mod_persistence.c/h.j2` | C | LaunchAgent plist; `getpwuid()` HOME fallback for launchd context |
| `mod_process_inject.c/h.j2` | C | Task injection via `task_for_pid` + Mach ports |
| `mod_recon.c/h.j2` | C | System survey: hostname, OS, hardware, SIP, netstat, logins |
| `mod_screenshot.c/h.j2` | C | `launchctl asuser` screencapture (daemon-safe); CGWindowListCreateImage fallback; headless guard |
| `mod_selfdestruct.c/h.j2` | C | LaunchAgent removal, binary wipe, exit |
| `mod_shell.c/h.j2` | C | PTY reverse shell; relay loop runs in detached pthread (non-blocking dispatch) |
| `mod_watchdog.c/h.j2` | C | Relaunches main binary if killed |

**Language note:** `.m` modules (camera, microphone) are Objective-C and are compiled by the build system alongside `.c` files. The `-lobjc` flag is added automatically when any ObjC module is included.

---

## Template Context Variables

| Variable | Type | Notes |
|---|---|---|
| `config` | dict | Full build config |
| `target_arch` | str | `x64` or `arm64` |
| `c2_host` | str | C2 hostname |
| `c2_port` | int | C2 port |
| `transport` | str | `http` / `tcp` |
| `seal_pubkey_der` | str | C byte array (DER-encoded RSA pubkey) |
| `seal_pubkey_der_len` | int | Length |
| `kill_date` | int | Unix timestamp or 0 |
| `sc` | dict | str_crypt context (encrypted strings) |
| `capabilities` | list | Enabled modules |
| `disguise` | dict | Bundle name, identifier, icon overrides |

---

## macOS 15 Sequoia Specific Issues

These were discovered during live testing and are fixed in the current templates:

| Issue | Root Cause | Fix |
|---|---|---|
| Pre-`main()` crash | CoreGraphics/ApplicationServices pull in EFILogin/OctagonTrust/CloudServices framework initializers that crash in non-GUI daemon context | Screenshot frameworks only linked when `screenshot` capability is present |
| `libssl` dlopen abort | macOS 15 crypto framework policy: loading libssl via `dlopen()` triggers SIGABRT | `_hn_ssl_load()` early-exits on `__APPLE__`; curl uses Apple native TLS (SecureTransport) |
| Unsigned binary silent failure | macOS 15 rejects unsigned binaries before `main()` | `_adhoc_sign()` called after every build; uses `ldid -S<entitlements.plist>` |
| `shell` blocks dispatch | PTY relay loop ran synchronously in dispatch thread | Relay loop moved to `pthread_create()` detached thread; child closes fds 3–1023 before `execv` |
| `persistence` fails in launchd | `getenv("HOME")` returns NULL (launchd spawns with no env) | `getpwuid(getuid())` fallback; `system("/bin/mkdir -p ...")` fallback |
| `screenshot` crashes headless | `CGWindowListCreateImage` forks a GCD child that SIGABRT without WindowServer | `stat("/dev/console")` uid check at top of `_sc_via_fork()`; skip CoreGraphics if no interactive user |

---

## Build Output

The macOS compiler (`macos_compiler.py`) produces:

- **Single-arch Mach-O**: direct osxcross clang output for x64 or arm64
- **Universal binary**: `lipo -create` of x64 + arm64 outputs (when both arches selected)
- **App bundle**: `{name}.app/` with `Contents/MacOS/{name}` + `Contents/Info.plist` + icon

---

## See Also

- [[macos-build]] — full compilation flow, osxcross setup
- [[constants]] — `OSXCROSS_DIR`, `get_osxcross_compiler`
- [[modules]] — Windows/Linux module reference
- [[android-templates]] — Android equivalents
