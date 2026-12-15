# Grevikt

Grevikt is a full-stack command-and-control framework. You compile implants, deliver them to targets, and operate them from this web panel. Everything is designed around **operational security by default** — the backend's real address is never exposed, all implant traffic routes through disposable Gate forwarders, and every feature has been built so that burning a Gate or losing a VPS does not cost you active sessions.

---

## How everything connects

![Video: Architecture and three-tier model overview](video-placeholder)

![Architecture](img/architecture.svg)

The diagram above shows the three-tier architecture every operation runs on:

**Implants** sit on target machines. A Windows EXE, Linux ELF, or Android APK — compiled from the Build page with every setting baked in at compile time. The implant only knows one thing: the Gate's address. It never knows where you are.

**Gates** are lightweight forwarder binaries you run on separate VPS nodes or tunnels. An implant connects to a Gate over whatever transport it was built with (HTTPS, TCP, DNS, WebSocket, ICMP, SMB, or Dead Drop). The Gate's only job is to accept that connection and forward it to the backend over HTTPS. You can run as many Gates as you want — one per engagement, one per region, one per operator. If a Gate is burned, seized, or blocked, the backend is completely insulated. Running sessions can be hotpatched to a new Gate address without touching the implant binary.

**The backend** (this panel) lives on your private VPS. Operators connect to it over HTTPS using their browser session or an API key. The backend coordinates everything — sessions, commands, exfil storage, builds, loot. Its real IP is never known to targets.

> **The cardinal rule:** never put the backend's IP or domain in an implant. Always build through a Gate.

---

## Navigation

| Tab | What it is |
|-----|-----------|
| **Build** | Compile implants for Windows, Linux, or Android. All options — transport, modules, obfuscation, format — baked at compile time. |
| **Sessions** | Your live operator workspace. Each active implant connection appears here. Select a session to send commands, browse collected data, open a shell, or trigger modules. |
| **Ops** | Everything at scale: campaigns, bulk commands, scheduler, playbooks, loot browser, event timeline, exfil browser. |
| **BadUSB** | Generate HID injection scripts for Arduino Leonardo, DigiSpark, or USB Rubber Ducky that auto-download and execute a payload. |
| **Docs** | This documentation. |
| **API** | Interactive API explorer. Browse every endpoint, fill in parameters, and fire live requests against the backend. |
| **Settings** | Your account, Gates management, notification relays (Discord / Telegram), API keys, and panel preferences. |
| **Chat** | Floating sidebar (✉ button in the top bar). Direct messages, group chats, and support tickets. Available on all pages. |

---

## Core concepts

| Term | What it means |
|------|--------------|
| **Implant** | The compiled binary or APK that runs on the target machine and beacons home. |
| **Session** | An active connection from a running implant. Appears in the Sessions tab on first check-in. Persists across reconnects. |
| **Module** | A capability compiled into the implant at build time — screenshot, keylogger, credentials, shell, etc. Must be enabled at build time; cannot be added after. |
| **Gate** | A forwarding binary you deploy on a machine you control. Implants connect here, Gate forwards to the backend over HTTPS. Completely disposable. |
| **Transport** | The protocol the implant uses to reach the Gate: HTTPS, TCP, DNS, WebSocket, ICMP, SMB pipe, or Dead Drop via a paste service. |
| **Fallback transports** | A prioritised list of transports tried in order if the primary is blocked. Configure at build time. |
| **Exfil** | Data sent from an implant back to the backend: screenshots, keystrokes, credentials, audio, files, wallet data. |
| **Loot** | All collected exfil, browsable and searchable in Ops → Loot and in each session's tabs. |
| **Beacon interval** | How often the implant checks in (configurable sleep + jitter %). Lower = more responsive, higher = quieter. |
| **Hotpatch** | Update a live session's gate address, sleep, or jitter without touching the implant binary on disk. |

---

## Your first operation — the right order

```
1.  Settings → GATES → BUILD GATE
        Pick OS, architecture, listen port, transports.
        Download the gate binary and deploy it to your VPS.
        The gate connects back and registers automatically.

2.  Build page → configure implant
        Set Gate Host to your VPS IP or domain.
        Pick transport (HTTPS on port 443 blends best).
        Enable the modules you need for this operation.
        Set sleep interval (5000–30000ms is reasonable).
        Click BUILD.

3.  Deliver the implant to the target.

4.  Sessions tab lights up on first check-in.

5.  Interact: run modules, open a shell, collect data.

6.  Ops → Loot to review everything collected.
```

---

## Platform support

| Platform | Output format | Notes |
|----------|--------------|-------|
| **Windows** | EXE, DLL | Full module set. PE crypter with 4 loader types. LLVM obfuscation. CoVirt VM protection. Trojan binding. |
| **Linux** | ELF | Most modules supported. PAM backdoor, fakesudo, SSH harvest, antiforensics, memfd shellcode loading. |
| **Android** | APK | Full mobile module set: SMS, location, camera, A11Y gestures, clipboard, keylogger. Cover app templates and donor APK trojanising. |

---

## What gets collected

Every piece of data exfilled from an implant carries a **tag** that determines where it appears in the UI. The most important ones:

| Tag | What it is |
|-----|-----------|
| `SCREENSHOT` | Screen capture |
| `KEYLOG` | Keystroke log with window context |
| `CREDS` | Parsed browser passwords, cookies, autofill, saved cards, crypto wallets |
| `CREDS_RAW_*` | Raw Login Data / Local State files for offline decryption (fallback when live decryption fails) |
| `AUDIO` | Microphone recording |
| `RECON` | System info: hostname, OS, hardware, network interfaces, installed software |
| `FILE` | File pulled via FILESBROWSER or file_exfil trigger |
| `WALLET_*` | Desktop wallet files — `WALLET_Exodus`, `WALLET_SOLANA_KEYPAIR`, etc. |
| `PAM` | Credentials captured by the Linux PAM backdoor |
| `SSH_HARVEST` | SSH credentials harvested on Linux |
| `SMS` | SMS messages (Android) |
| `LOCATION` | GPS coordinates (Android) |

All exfil lives under the session's **Files** tab, filterable by tag. Parsed credentials go into the **Creds** tab. The **Ops → Loot** page gives you a cross-session view of everything.
