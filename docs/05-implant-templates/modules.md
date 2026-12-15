---
tags: [grevikt, implant, modules]
---

# Implant Modules

Each capability is implemented as a `mod_{name}.c.j2` + `mod_{name}.h.j2` pair. This page covers the key modules in detail.

---

## Credentials (`mod_credentials`)

The most complex collection module. Extracts credentials from:

### Browser Data (Windows/Linux/macOS)

- **Chromium-based** (Chrome, Edge, Brave, Opera): `Login Data` SQLite → AES decrypt with DPAPI/Keychain
- **Firefox**: `key4.db` + `logins.json` → NSS decrypt
- **Cookies**: session cookies from SQLite `Cookies` DB
- **Credit cards**: `Web Data` SQLite
- **Browser history**: visited URLs

### Crypto Wallets

- **Extension wallets**: MetaMask, Phantom, Exodus, etc. — reads vault JSON from browser extension storage
- **Desktop wallets**: Electrum, Atomic, Exodus, Coinomi — reads wallet files

### Password Managers

- **KeePass** `.kdbx` files — copies file for offline cracking
- **1Password** vault export
- **Bitwarden** local vault JSON
- **LastPass** encrypted vault

### SSH Keys

Searches `~/.ssh/` for `id_rsa`, `id_ed25519`, etc. + `known_hosts`.

### WiFi Passwords (Windows only)

```cmd
netsh wlan show profiles name="SSID" key=clear
```

### Output Format

Sent as `<<<CREDS:{size}>>>\n{json}\n<<<END>>>\n`:

```json
[
  {"type": "browser", "browser": "Chrome", "url": "https://...", "username": "...", "password": "..."},
  {"type": "cookie", "name": "session", "value": "...", "domain": ".example.com"},
  {"type": "ssh_key", "file": "id_rsa", "content": "-----BEGIN..."}
]
```

---

## Keylogger (`mod_keylogger`)

### Windows

`SetWindowsHookEx(WH_KEYBOARD_LL, ...)` — system-wide low-level keyboard hook.

Captures: keystrokes, active window title changes, timestamps.

### Linux (4 backends)

See [[keylogger_backends]] for full detail:

| Backend | Mechanism | Notes |
|---|---|---|
| 1 | `/dev/input/event*` | Raw input, requires `/dev/input` read access |
| 2 | XRecord | X11 event recording, X session required |
| 3 | AT-SPI2 | Accessibility API, works in GNOME |
| 4 | `LD_PRELOAD` hook | Hooks `read()` in terminal processes, confirmed working |

Backend is selected at runtime based on what's available.

---

## File Exfil (`mod_file_exfil`)

Recursively walks configured paths and sends matching files.

Config options (from build):
- `max_depth` — max directory depth (default 5)
- `max_file_size` — skip files larger than this (default 50MB)
- `paths` — list of paths to search (default: user home, desktop, documents)
- `extensions` — file extensions to match

### Extension Targets

Default targets: `.doc`, `.docx`, `.xls`, `.xlsx`, `.pdf`, `.ppt`, `.pptx`, `.txt`, `.csv`, `.kdbx`, `.key`, `.pem`, `.ovpn`, `.rdp`, `.wallet`, `.dat`, `.db`

---

## Persistence (`mod_persistence`)

### Windows

| Method | Location |
|---|---|
| Registry `Run` | `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` |
| Startup folder | `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup` |
| Scheduled task | `schtasks /create` — `SYSTEM` or user context |
| COM hijack | HKCU COM object registration |
| WMI subscription | Event subscription (requires admin) |

### Linux

| Method | Command/Location |
|---|---|
| Crontab | `@reboot {path}` via `crontab -e` |
| Systemd user unit | `~/.config/systemd/user/{name}.service` |
| `.bashrc` / `.profile` | Append exec line |
| `/etc/rc.local` | Requires root |

### macOS

LaunchAgent plist written to `~/Library/LaunchAgents/com.apple.{random}.plist`.

---

## Screenshot (`mod_screenshot`)

### Windows

`BitBlt` with `GetDC(NULL)` → `DIBSection` → PNG encode.

Multi-monitor: iterates all monitors with `EnumDisplayMonitors`.

### Linux

`XGetImage` on root window + `libpng` encode.

Wayland: falls back to `grim` (if installed) or `scrot`.

### macOS

Primary: `launchctl asuser <console_uid> screencapture -x -t png /tmp/{rand}.png` — works from a LaunchDaemon or daemon context because it creates a session in the console user's context.

Fallback (GUI session only): `CGWindowListCreateImage` / `CGDisplayCreateImage`. Skipped when `/dev/console` is owned by root (no interactive user logged in) to avoid a GCD child SIGABRT.

---

## Camera (`mod_camera`) — macOS only

**`mod_camera.m.j2`** (Objective-C)

Uses `AVCaptureVideoDataOutput` to capture one JPEG frame from the default camera device.

Flow:
1. Fork a child process (protects implant from AVFoundation crashes/assertions)
2. Child: `[AVCaptureDevice defaultDeviceWithMediaType:AVMediaTypeVideo]`
3. If nil → `_exit(1)` (graceful fail — no camera hardware or permission)
4. `AVCaptureSession` → `AVCaptureStillImageOutput` → JPEG buffer
5. Write JPEG to temp file → parent reads and exfils with tag `CAMERA`
6. TCC permission `NSCameraUsageDescription` required (macOS 10.14+)

Output stored in `exfil/screenshots/camera_*.jpg`.

---

## Microphone (`mod_microphone`) — macOS only

**`mod_microphone.m.j2`** (Objective-C)

Uses `AVAudioRecorder` to record a short audio clip.

Settings: 16 kHz, mono, AAC codec, 32 kbps.

Flow:
1. Fork a child process
2. Child: `[AVCaptureDevice defaultDeviceWithMediaType:AVMediaTypeAudio]`
3. If nil → `_exit(1)` (graceful fail)
4. `AVAudioRecorder` with `AVAudioRecorderDelegate` — semaphore signals on completion
5. `NSRunLoop` runs for the configured duration driving AVFoundation callbacks
6. Output: `.m4a` file → exfiled with tag `MICROPHONE`
7. TCC permission `NSMicrophoneUsageDescription` required

Output stored in `exfil/audio/microphone_*.m4a`.

---

## Audio (`mod_audio`)

### Windows

WASAPI loopback recording (captures both mic and speaker output). Falls back to DirectSound.

### Linux

PulseAudio → `pa_simple_read()`. Falls back to ALSA (`snd_pcm_readi`).

### Android

`AudioRecord` with `RECORD_AUDIO` permission. Auto-trigger: starts when configured app processes appear (`auto_record_apps` config list).

### macOS

Handled by `mod_microphone` (see above) — separate from `mod_audio`.

---

## Self-Destruct (`mod_selfdestruct`)

Cleanup sequence:

1. Remove persistence (if installed)
2. If `secure_delete: true`: overwrite binary with random bytes before delete
3. Delete own executable
4. If `wipe: true` (selfdestruct:wipe command):
   - Clear browser history
   - Delete exfil traces in temp dirs
   - If `clear_logs`: Windows Event Log clear, Linux `journalctl --vacuum` or `/var/log` cleanup
5. Exit

### Trigger: Timer Mode

When `trigger: timer`: counts main loop iterations. After `timer_ticks` iterations, auto-triggers.

---

## Mining (`mod_miner`)

See [[gpu_miner_plan]] for the full implementation plan.

CPU mining via RandomX (XMR/Monero compatible) — uses bundled `randomx_lin_x64.so` / `randomx_win_x64.dll`.

GPU mining (Etchash/Keccak) via OpenCL — uses bundled OpenCL kernel.

Throttle: configurable CPU usage cap (e.g., 50%) to avoid detection by high CPU.

---

## BOF Loader (`mod_bof`)

Executes Cobalt Strike-compatible Beacon Object Files in-memory.

1. Receive BOF binary over command channel (base64 encoded)
2. Allocate RWX memory
3. Resolve BOF import stubs (calls to `BeaconPrintf`, etc.)
4. Jump to BOF entry point
5. Capture output via hooked `BeaconPrintf`

Compatible with standard CS BOFs. Provides `BeaconPrintf`, `BeaconOutput`, `BeaconDataParse`, and other beacon APIs.

---

## P2P (`mod_p2p`)

Mesh networking between implants on the same LAN.

**Parent mode** (`listen_port > 0`):
- Listens on a TCP port
- Accepts child implant connections
- Proxies their C2 traffic upstream to the real C2

**Child mode** (`parent_host` set):
- Connects to parent implant's `listen_port`
- Sends all traffic through the parent
- Parent session appears in topology with child sessions linked

Encryption: AES-128-CBC with `peer_key` (generated at build time or specified).

---

## Evasion (`mod_evasion`)

AMSI bypass (Windows):
- Patch `amsi.dll!AmsiScanBuffer` → return `AMSI_RESULT_CLEAN`
- Or: load a clean copy of amsi.dll from disk before patching

ETW bypass (Windows):
- Patch `ntdll!EtwEventWrite` → `ret` instruction

WLDP bypass:
- Patch `wldp.dll!WldpQueryDynamicCodeTrust` → return S_OK

All patches use `VirtualProtect` → write → restore protection.

---

## Fake Sudo (`mod_fakesudo`) — Linux

Replaces the real `sudo` binary path in `$PATH` with a wrapper:

1. Shows a fake password prompt matching real `sudo` appearance
2. Captures entered password
3. Sends it via exfil channel as `<<<CREDS:...>>>`
4. Removes itself and calls real `sudo` transparently

---

## Anti-Forensics (`mod_antiforensics`)

Windows:
- Clear Windows Event Log: `ClearEventLog()`
- Clear Prefetch files: `%WINDIR%\Prefetch\*.pf`
- Clear USN journal: `fsutil usn deletejournal`
- Clear recent files: `%APPDATA%\Microsoft\Windows\Recent\`
- Clear temp files: `%TEMP%\`

Linux:
- Clear shell history: `~/.bash_history`, `~/.zsh_history`
- Clear `/var/log/auth.log`, `/var/log/syslog`
- Clear `lastlog`/`wtmp`
- `journalctl --vacuum-time=1s`
