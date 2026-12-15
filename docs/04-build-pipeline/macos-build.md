---
tags: [grevikt, build-pipeline, macos]
---

# macOS Build Pipeline

`backend/codegen/macos_compiler.py`

Cross-compiles macOS implants from a Linux host using **osxcross**.

---

## Toolchain

osxcross provides a macOS cross-compilation toolchain on Linux. It wraps:
- `o64-clang` (x86_64-apple-darwin target)
- `oa64-clang` (arm64-apple-darwin target, M1/M2)

Path detection:

```python
has_osxcross("x64")   # checks for osxcross x86_64 wrapper
has_osxcross("arm64") # checks for osxcross arm64 wrapper
```

osxcross install location: configurable via `OSXCROSS_ROOT` env var, default `data/toolchains/osxcross/`.

Darwin target triple: `x86_64-apple-darwin25.1` (x64) / `aarch64-apple-darwin25.1` (arm64).

---

## Build Steps

```
generate_source (macos variant)
  → render main.c.j2 with target_os="macos"
  → render mod_*.c.j2 templates
  → compile with osxcross clang
  → optional: code-sign with rcodesign / codesign
  → output: Mach-O binary or .dmg
```

---

## Compiler Invocation

```bash
# x86_64
x86_64-apple-darwin25.1-clang main.c mod_*.c mod_*.m \
  -arch x86_64 -mmacosx-version-min=11.0 -Os \
  -fuse-ld=x86_64-apple-darwin25.1-ld \
  -framework CoreFoundation \
  -framework Security \
  -framework IOKit \
  -framework SystemConfiguration \
  [-framework CoreGraphics -framework ApplicationServices -framework ImageIO]  # screenshot only
  [-framework AVFoundation -framework CoreImage -framework CoreMedia]          # camera/microphone
  [-lobjc]       # clipboard, camera, microphone (ObjC runtime)
  [-lsqlite3]    # credentials
  -o implant
```

```bash
# arm64 (Apple Silicon)
aarch64-apple-darwin25.1-clang main.c mod_*.c mod_*.m \
  -arch arm64 -mmacosx-version-min=11.0 -Os \
  -o implant
```

**Important:** `.m` (Objective-C) source files are compiled alongside `.c` files. Camera and microphone modules use Objective-C (`AVFoundation` APIs require ObjC runtime).

---

## macOS-Specific Modules

| Module | macOS Implementation |
|---|---|
| `screenshot` | `launchctl asuser <console_uid> screencapture` (daemon-safe); falls back to `CGWindowListCreateImage` in GUI session |
| `camera` | `AVCaptureVideoDataOutput` / `AVCaptureStillImageOutput` — one JPEG frame, fork-child pattern, exfil tag `CAMERA` |
| `microphone` | `AVAudioRecorder` — AAC/m4a 16 kHz mono, `NSRunLoop` drives delegate, exfil tag `MICROPHONE` |
| `credentials` | Keychain bplist extraction + Safari/Chrome profile files |
| `recon` | `sysctl`, `system_profiler`, `networksetup` — JSON bundle |
| `persistence` | LaunchAgent plist in `~/Library/LaunchAgents/`; uses `getpwuid()` HOME fallback (no `$HOME` env in launchd context) |
| `keylog` | `CGEventTap` (requires Accessibility permission; returns no-op without it) |
| `clipboard` | `launchctl asuser <console_uid> pbpaste` (daemon-safe) |

**Daemon/headless notes:**
- `screenshot`: skips `_sc_via_fork()` (CGWindowListCreateImage) when `/dev/console` uid == 0 (no interactive user). Uses `screencapture` via `launchctl asuser` as primary path.
- `camera`/`microphone`: use a fork-child pattern — the AVFoundation session runs in a child process so a crash doesn't kill the implant. If `AVCaptureDevice` returns nil (no hardware), child `_exit(1)` → parent returns -1 gracefully.
- `persistence`: `getpwuid(getuid())` provides HOME when `getenv("HOME")` is NULL (launchd spawns processes with no environment).

---

## Code Signing

macOS 15 Sequoia (and Ventura+) silently rejects unsigned binaries before `main()` is reached.

The build pipeline calls `_adhoc_sign()` automatically after compilation:

1. **`ldid -S<entitlements.plist>`** — preferred; bundled with osxcross or installed separately. Ad-hoc only, no developer cert required. Works on macOS 15 for execution.
2. **`codesign --force --sign -`** — fallback if `ldid` not found.
3. **Developer ID cert** — requires Apple Developer account; use `rcodesign` for cross-platform signing.

**Critical:** Binaries built manually (bypassing `compile_macos()`) must be signed separately with `ldid -S<entitlements.plist> <binary>` before deployment.

---

## Targets

| Target | Triple | Notes |
|---|---|---|
| `x64` | `x86_64-apple-darwin25.1` | Intel Macs |
| `arm64` | `aarch64-apple-darwin25.1` | Apple Silicon (M1/M2/M3) |

Universal binaries (fat Mach-O for both architectures) can be produced with `lipo`:
```bash
lipo -create implant_x64 implant_arm64 -output implant_universal
```

---

## Template Directory

macOS templates live in `templates/macos/`:

| Template | Language | Description |
|---|---|---|
| `c2_main.c.j2` | C | Entry point, daemonize, C2 poll + dispatch loop |
| `c2_cmd.c.j2` | C | Command dispatch table |
| `c2_exfil.c.j2` | C | Exfil transport (curl native TLS on macOS) |
| `c2_crypto.c.j2` | C | SEAL (ChaCha20 + RSA) + AES-CTR session crypto |
| `mod_screenshot.c.j2` | C | `screencapture` via launchctl + CGWindowListCreateImage fallback |
| `mod_camera.m.j2` | Obj-C | AVFoundation camera capture → JPEG exfil |
| `mod_camera.h.j2` | C | Camera module header |
| `mod_microphone.m.j2` | Obj-C | AVAudioRecorder → AAC/m4a exfil |
| `mod_microphone.h.j2` | C | Microphone module header |
| `mod_credentials.c.j2` | C | Keychain bplist + browser profile extraction |
| `mod_keylogger.c.j2` | C | CGEventTap keyboard hook |
| `mod_persistence.c.j2` | C | LaunchAgent plist install + getpwuid HOME fallback |
| `mod_clipboard.c.j2` | C | pbpaste via launchctl asuser |
| `mod_recon.c.j2` | C | System survey JSON |
| `mod_shell.c.j2` | C | Reverse shell (PTY relay in detached pthread) |
| `mod_file_exfil.c.j2` | C | Targeted file upload |
| `mod_selfdestruct.c.j2` | C | Cleanup and exit |
