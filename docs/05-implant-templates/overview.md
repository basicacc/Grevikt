---
tags: [grevikt, implant, templates]
---

# Implant Templates Overview

All implant source code is generated from Jinja2 templates in `templates/`. There are 216 templates total across three target platforms.

---

## Directory Structure

```
templates/
├── main.c.j2                 ← C/C++ entry point (Windows/Linux)
├── c2_exfil.{c,h}.j2        ← TCP exfil channel
├── c2_cmd.{c,h}.j2          ← Command dispatch
├── c2_aes.{c,h}.j2          ← AES crypto helpers
├── proc_utils.{c,h}.j2      ← Process utilities
├── ipc_pipe.{c,h}.j2        ← IPC pipe (shell ↔ C2)
├── hotpatch.{c,h}.j2        ← Hot-patch / update mechanism
├── builtin_tools.{c,h}.j2   ← Built-in post-ex tools (Windows)
├── str_crypt.h.j2            ← Generated string encryption header
├── api_hash.h.j2             ← API hash table (optional)
├── covirt_stub.h             ← CoVirt VM protect stub
├── winhttp_dynamic.h         ← WinHTTP dynamic load helper
├── resources.rc.j2           ← Windows RC resource file (version info)
├── mod_*.{c,h}.j2            ← Module templates (Windows/Linux)
├── transport_*.{c,h}.j2      ← Non-TCP transport implementations
├── crypter_loader*.{c,zig,go}.j2  ← PE crypter loader variants
├── trojan_sideload.def.j2    ← DLL export forwarding for DLL sideload
├── android/                  ← Android Java templates
└── macos/                    ← macOS C templates
```

---

## Core Templates (Windows/Linux)

| Template | Purpose |
|---|---|
| `main.c.j2` | Entry point: init, SEAL handshake, main C2 loop |
| `c2_exfil.c.j2` | TCP exfil connection, frame send/receive |
| `c2_cmd.c.j2` | Command parser and dispatcher |
| `c2_aes.c.j2` | AES-256-CBC/CTR + SHA-256 HMAC for transport crypto |
| `proc_utils.c.j2` | Process enumeration, injection helpers |
| `ipc_pipe.c.j2` | Named pipe or UNIX socket for shell PTY ↔ C2 |
| `hotpatch.c.j2` | Download + overwrite self in memory |
| `builtin_tools.c.j2` | Built-in: `proclist`, `fs`, `load`, `patch`, `elevate` |
| `mod_bof.c.j2` | Beacon Object File (BOF) loader |
| `mod_loader.c.j2` | In-memory PE loader (reflective injection) |

---

## Module Templates (Windows/Linux)

Each capability generates a `mod_{name}.c` + `mod_{name}.h` pair:

| Module | Capabilities |
|---|---|
| `mod_shell` | Reverse shell via PTY (Windows: ConPTY/pipes, Linux: pty) |
| `mod_screenshot` | Screen capture (Windows: GDI, Linux: X11/libpng) |
| `mod_keylogger` | Keyboard hooks (Windows: SetWindowsHookEx, Linux: 4 backends) |
| `mod_audio` | Microphone recording (WASAPI/ALSA/PulseAudio) |
| `mod_file_exfil` | Recursive file search and exfil |
| `mod_credentials` | Browser credentials, cookies, wallets, SSH keys, WiFi passwords |
| `mod_recon` | System info, network, processes, installed software |
| `mod_webcam` | Camera capture |
| `mod_clipboard` | Clipboard monitoring and exfil |
| `mod_download_exec` | HTTP download → in-memory execution |
| `mod_persistence` | Startup persistence (registry/autostart/cron/launchd) |
| `mod_selfdestruct` | Self-delete + trace cleanup |
| `mod_p2p` | P2P mesh networking between implants |
| `mod_miner` | CPU/GPU mining (Keccak/RandomX/Etchash) |
| `mod_encrypt` | Ransomware encryption (AES file encryption) |
| `mod_evasion` | AV/EDR evasion techniques |
| `mod_antiforensics` | Log clearing, prefetch deletion, USN journal wiping |
| `mod_fakesudo` | Fake sudo prompt (Linux credential harvesting) |
| `mod_kerberos` | Kerberos ticket extraction (Windows) |
| `mod_adenum` | Active Directory enumeration |
| `mod_toast` | Windows toast notification (social engineering) |
| `mod_telegram` | Telegram bot relay |
| `mod_discord` | Discord webhook relay |
| `mod_bof` | Cobalt Strike BOF execution |
| `mod_loader` | In-memory PE/shellcode loader |
| `mod_remote_desktop` | Remote desktop / screen sharing |
| `mod_watchdog` | Watchdog process for persistence |

---

## Transport Templates

| Template | Transport |
|---|---|
| `transport_dns.{c,h}.j2` | DNS TXT record polling C2 |
| `transport_ws.{c,h}.j2` | WebSocket transport |
| `transport_icmp.{c,h}.j2` | ICMP echo covert channel |
| `transport_smb.{c,h}.j2` | SMB named pipe transport |
| `transport_deaddrop.{c,h}.j2` | Dead-drop (cloud/pastebin read) |

TCP (default) and HTTP transports are embedded in `main.c.j2` and `c2_exfil.c.j2`.

---

## Crypter Loader Templates

| Template | Type | Description |
|---|---|---|
| `crypter_loader.c.j2` | basic | Standard C loader with ChaCha20 + chunked loading |
| `crypter_loader_hellsgate.c.j2` | hellsgate | Same + Hell's Gate syscall resolution |
| `crypter_loader.zig.j2` | zig | Zig loader, WinMainCRTStartup entry |
| `crypter_loader_go.go.j2` | go | Go loader variant |
| `crypter_loader_staged.c.j2` | staged | Dropper stub that fetches payload from C2 |

---

## Android Templates (`templates/android/`)

See [[android-build]] for the full list. Key classes:

| Template | Description |
|---|---|
| `C2Service.java.j2` | Foreground service — main C2 loop |
| `CmdDispatch.java.j2` | Android command router |
| `Exfil.java.j2` | Exfil dispatcher (TCP/HTTP/WS/Telegram/Discord) |
| `Shell.java.j2` | Shell module (Runtime.exec) |
| `AndroidManifest.xml.j2` | Manifest with all permissions + components |
| `WatchdogService.java.j2` | Watchdog JobScheduler-based persistence |
| `modules/*.java.j2` | 30+ module implementations |
| `covers/*.java.j2` | Fake app UI covers |
| `native/implant.c.j2` | Optional NDK layer |

---

## macOS Templates (`templates/macos/`)

| Template | Description |
|---|---|
| `c2_main.c.j2` | macOS entry point |
| `c2_exfil.{c,h}.j2` | TCP exfil (macOS sockets) |
| `c2_cmd.{c,h}.j2` | Command dispatch |
| `c2_crypto.{c,h}.j2` | AES/SEAL crypto (CommonCrypto) |
| `launchagent.plist.j2` | LaunchAgent plist for persistence |
| `Info.plist.j2` | App bundle Info.plist |
| `modules/mod_*.{c,h}.j2` | macOS module implementations |

---

## Template Context

Every template receives the full `ctx` dict from `generate_source`. Key patterns used in templates:

```jinja2
{% if config.target.os == "windows" %}
  // Windows-specific code
{% endif %}

{% for mod in config.capabilities %}
  {% if mod.name == "screenshot" %}
    #include "mod_screenshot.h"
  {% endif %}
{% endfor %}

// String encryption usage:
const uint8_t c2_enc[] = {{ sc.enc_c("c2_host") }};
char c2_host[256];
_gs_decrypt(c2_enc, {{ sc.enc_len("c2_host") }}, c2_nonce, c2_host);
```
