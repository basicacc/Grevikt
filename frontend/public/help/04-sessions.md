# C2 Sessions

The **C2** page is your main operator workspace. The left sidebar lists all sessions; selecting one loads its data and controls into the tab panel on the right.

![Video: Full session walkthrough — RECON, SHELL, CREDS, and SCREENSHOTS tabs](video-placeholder)

![Screenshot: Sessions page overview with active session selected](img/sessions-overview.png)

---

## Session list

Each session in the sidebar shows the implant name, platform (Windows / Linux / Android), last check-in time, and online status. A green indicator means the implant checked in within its expected beacon window. Grey means offline — data is retained and the session reappears when the implant reconnects.

---

## Session sidebar controls

When a session is selected, the detail toolbar above the tab strip provides these controls:

| Control | Description |
|---------|-------------|
| **Tags** | Add short labels (e.g. `admin`, `domain`, `corp`). Shown in the session list. Use to group and filter sessions. |
| **Notes** | Free-text notes attached to the session. Expand the notes panel for multi-line notes. |
| **Elevate (Windows)** | Triggers a UAC bypass (method selected at build time: fodhelper, sdclt, or SilentCleanup task hijack). A new elevated session appears in the sidebar. |
| **Elevate / pkexec (Linux)** | Re-launches the implant via `pkexec`. Pops a polkit authentication dialog on the target. Requires a display environment (DISPLAY env var). If the user authenticates, a new root session appears. |
| **PATCH** | Hotpatch the running implant's sleep interval, jitter, or gate host/port without redeployment. Implant applies the change on next check-in. |
| **Upgrade** | Push a new implant binary to the session. Select a build from your build history — the implant downloads and re-executes itself. On Linux uses memfd_create (no disk write). |
| **Queue** | Schedule commands to run in sequence on successive check-ins. Useful for batching operations or pre-staging commands for offline sessions. |
| **Lock** | Locks the session to your account. Other operators can see the session but cannot send commands. Release when done. |

---

![Screenshot: Session sidebar toolbar controls](img/sessions-toolbar.png)

## Windows and Linux tabs

| Tab | Description |
|-----|-------------|
| **FEED** | Live stream of all events from the session: exfil items, command results, status changes. Thumbnail previews for screenshots and images inline. |
| **SCREENSHOTS** | Gallery of all screenshots, webcam captures, and clipboard images. Click any image to open a fullscreen lightbox. Trigger a new capture from the toolbar. |
| **KEYLOG** | Parsed keystroke log with window/application context. Keystrokes grouped by active window. Trigger from toolbar or configure continuous mode. |
| **CLIPBOARD** | Text clipboard captures. Trigger a dump from the toolbar. Clipboard images go to SCREENSHOTS. |
| **RECON** | System reconnaissance: hostname, OS, CPU, RAM, active user, network interfaces, installed software, environment variables. |
| **AUDIO** | Microphone recordings. Single capture (set duration in seconds) or ambient mode. Playback inline. |
| **CREDS** | Browser passwords, cookies, autofill, saved cards, extension wallet data, SSH keys, cloud credentials, Windows Credential Manager entries. Trigger full dump or per-browser via toolbar. SSH Harvest results (Linux) also appear here. |
| **FILES** | All exfil files across all categories, filterable by tag (SCREENSHOT, KEYLOG, CREDS, COOKIES, AUDIO, PAM, SSH_HARVEST, FILE, FS, AF, and more). Download any file. |
| **EXFIL** | Raw exfil session browser. Shows all data streams grouped by session ID. |
| **PAYLOAD** | Stage and deliver a new payload to this session. Same hosting options as Build page staging. |
| **LOAD** | Load additional capability into the running session without redeploying. Supports BOF (Beacon Object File), PE (reflective load), .NET assembly, and ELF (Linux). Module runs in-process and reports via exfil. |
| **REMOTE** | Remote desktop. On Windows: enable RDP or VNC from the toolbar; live view appears. On Linux: enable xrdp or x11vnc. Mouse/keyboard input forwarded. |
| **TOAST** | *(Windows only)* Send a Windows toast notification. Configure AUMID (application source), scenario (default/reminder/alarm/incomingCall), title, body, and optional icon. |
| **DESTRUCT** | Three sub-sections: **WIPER** (wipe files/directories), **FILE ENCRYPTION** (AES ransomware-style encryption — copy the key before triggering), **SELF-DESTRUCT** (remove implant and traces). All irreversible. |
| **PROCESSES** | Live process list. Sort by name, PID, CPU, memory. Filter by process name or user. Refresh on demand or auto-refresh. Kill a process or inject shellcode (process_inject module required). |
| **FILESBROWSER** | Remote file system browser. Navigate directories, read file contents inline, queue file downloads. Reads appear in FILES tab under FS tag. |
| **MINER** | Cryptominer control. Start, stop, get status of the XMRig miner. Live hashrate and share counts. |
| **LINTOOLS** | *(Linux only)* Four sections: **PAM** — captured auth attempts from PAM backdoor; **FAKE SUDO** — captured sudo passwords; **SSH HARVEST** — captured SSH credentials with download; **ANTIFORENSICS** — trigger log/history cleaning. |
| **SHELL** | Interactive reverse shell over WebSocket. Full PTY support. Ctrl+C sends interrupt, Ctrl+D closes. |

---

![Screenshot: CREDS tab. Harvested credentials land here](img/sessions-creds.png)

## Android tabs

Android sessions have a different tab set reflecting mobile-specific capabilities:

| Tab | Description |
|-----|-------------|
| **FEED** | Live event stream. |
| **SCREENSHOTS** | Screen captures via MediaProjection. Single or interval mode. |
| **CAMERA** | Front/back camera capture. Choose camera side before triggering. |
| **RECON** | Device info: model, Android version, IMEI, SIM, installed apps, accounts, network, battery. |
| **AUDIO** | Microphone recording. Duration in seconds or ambient continuous mode. |
| **KEYLOG** | Keystroke capture via Accessibility Service across all apps. Requires Accessibility Service enabled at build time. |
| **SMS** | Dump all SMS (inbox, sent, drafts). Send an SMS from the device — configure target number, message, and SIM for dual-SIM devices. |
| **LOCATION** | GPS/network location fix. Single or continuous tracking. Coordinates shown on inline map. |
| **ACCOUNTS** | List all Google and other accounts registered on the device. |
| **APPS** | Installed application list with package names and versions. |
| **FILES** | File exfil: browse photos, videos, and documents with thumbnails. Download individually. Configure per-type limits. |
| **EXFIL** | Raw exfil stream browser. |
| **MSG** | Send overlay messages and push notifications to the device screen. |
| **A11Y** | Accessibility gestures (requires Accessibility Service): tap at coordinates, swipe, set text in a UI element by resource ID, scroll, click a node by ID, open system settings pages. |
| **DORMANT** | Put the implant into a dormant state until a specified time. Useful to avoid detection during analysis windows. |
| **DESTRUCT** | Self-destruct: uninstalls the app and clears its data. |
| **SHELL** | Interactive shell (limited by Android sandbox unless rooted). |
| **DEBUG** | Trigger individual permission requests (for on-demand permission strategy builds), load dynamic modules, open URLs in the browser, launch apps by package name, install/uninstall APKs, configure notification suppression rules. |

---

## Exfil tags

Every item collected carries a tag visible in the FILES tab filter and FEED:

| Tag | Content |
|-----|---------|
| `SCREENSHOT` | Screen capture |
| `WEBCAM` | Camera image |
| `CLIPBOARD_IMG` | Image from clipboard |
| `KEYLOG` | Keystroke log |
| `AUDIO` | Microphone recording |
| `RECON` | System info |
| `CREDS` | Browser passwords / autofill / cards |
| `COOKIES` | Browser cookies |
| `FILE` | Exfil'd file from FILESBROWSER or file_exfil trigger |
| `SMS` | SMS messages (Android) |
| `LOCATION` | GPS coordinates |
| `PAM` | PAM backdoor captured authentications |
| `FS` | File system read result (FILESBROWSER) |
| `SSH_HARVEST` | SSH credential captures |
| `AF` | Antiforensics operation log |
| `WALLET_*` | Desktop wallet files (e.g. `WALLET_Exodus`, `WALLET_SOLANA_KEYPAIR`) |
| `CREDS_RAW_*` | Raw browser Login Data / Local State for offline decryption |
| `MINERSTAT` | Miner hashrate and share stats |
| `DEBUG` | Internal diagnostic messages |

---

## See also

- **Exploit / MSF** — Open an MSF tunnel through any active session to run Metasploit handlers and post-exploitation modules directly against the target. Requires the `msf_tunnel` module enabled at build time. See [Exploit / MSF](12-exploit.md).
- **Modules** — Full reference for every capability compiled into the implant, and how to dynamically load additional capabilities via the LOAD tab. See [Modules](05-modules.md).
- **Ops** — Collected loot, credentials, and session notes aggregate to the Ops page for review and export. See [Ops](ops.md).
