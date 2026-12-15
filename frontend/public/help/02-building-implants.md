# Building Implants

The **Build** page compiles implants for Windows, Linux, or Android.

![Video: Full build page walkthrough — modules, connection, obfuscation, and crypter options](video-placeholder)

![Screenshot: Build page overview with modules panel open](img/build-overview.png) All configuration is baked in at compile time — choose carefully before building. You can save named **presets** for common configurations and restore a **draft** if you close the page mid-configuration.

---

## Capabilities panel (left)

The left panel lists all available modules. Click a module to enable it; a module must be enabled here to be available in the C2 session. Modules are grouped by category and filtered to the selected target OS. If a module has configurable options, an expand arrow appears when it is enabled.

Module categories:

| Category | Includes |
|----------|---------|
| COLLECTION | credentials, screenshot, keylogger, clipboard, audio, webcam, file_exfil, recon |
| EXECUTION | shell, download_exec, process_inject |
| PERSISTENCE | persistence, pam (Linux), fakesudo (Linux), antiforensics |
| REMOTE_ACCESS | remote_desktop, ssh_harvest (Linux) |
| UTILITY | miner, toast (Windows) |
| DESTRUCTIVE | selfdestruct, wiper, encrypt |

See **Modules Reference** for a full description of each module.

---

## CONNECTION section

| Field | Description |
|-------|-------------|
| **Implant Name** | Label for this build. Shown in the session list and file names. |
| **C2 Transport** | Primary protocol used to reach the Gate. See transport table below. |
| **Fallback Transports** | Tried in order if primary fails. |
| **Gate Host / Port** | Public address of your Gate. Never use the Grevikt backend address here. |
| **Sleep (ms)** | Beacon interval in milliseconds. 500 = half-second, 30000 = 30 seconds. |
| **Jitter %** | Random ± variation applied to sleep. 20% on 10000ms = 8000–12000ms actual. |
| **Kill Date** | Implant self-destructs after this timestamp. Leave blank for no expiry. |
| **Offline Buffer** | When enabled, exfil data is buffered to disk if the gate is unreachable and auto-flushed on next successful connection. Set a max size (MB) to cap disk usage. |

### Transports

| Transport | Use case |
|-----------|---------|
| **HTTPS** | Default. Works through almost every firewall and proxy. Set Gate domain + port (use 443 to blend with HTTPS). |
| **TCP** | Raw socket. Lowest latency, easiest to detect in network flow logs. |
| **DNS** | Encodes data in DNS TXT queries. Bypasses HTTP-level firewalls. Requires DNS listener on Gate and delegated NS records. Slow. |
| **WebSocket** | Full-duplex, lower latency than HTTP polling. Gate upgrades from HTTP. |
| **ICMP** | Data in echo request payloads. Gate needs root. Bypasses most application-layer firewalls. |
| **SMB** | Named pipe. Windows only. Use `.` for local pivot, hostname for LAN lateral movement. |
| **Dead Drop** | Reads/writes via a third-party paste service. No direct connection to Gate. Very slow but covert. |

> Android only supports HTTPS and WebSocket.

---

## TARGET section

| Field | Description |
|-------|-------------|
| **OS** | Windows, Linux, or Android. Changes available modules and obfuscation options. |
| **Arch** | x64 or x86 (Windows/Linux only). |
| **Format** | EXE (Windows) or ELF (Linux). DLL available via entry point options. |
| **Hidden** | Suppresses console window on Windows. |
| **Static Link** | Statically links the C runtime. Larger binary, fewer runtime dependencies. |
| **Request Admin** | Adds UAC manifest requesting elevation on launch (Windows). Shows a UAC prompt to the user — does not bypass UAC. |

### Android-specific options

| Option | Description |
|--------|-------------|
| **Package Name** | APK package ID, e.g. `com.android.system.manager`. Should look legitimate. |
| **App Label** | Name shown in the launcher and app drawer. |
| **Notification Title/Text** | Foreground service notification text. Required to keep the implant alive on modern Android. |
| **Cover App** | Bundles a fake UI (System Update, Security Scanner, Battery Optimizer, WiFi Analyzer, File Manager) so the app appears functional. |
| **Trojan Bind** | Repackages a legitimate donor APK — upload the original and the implant is injected into it. Overrides Cover App. |
| **Permission Strategy** | Aggressive: requests all permissions immediately on launch. On-demand: no auto-prompts — trigger individual permissions from DEBUG tab in C2. |
| **NDK Native Core** | Compiles C2 core as a native library. Harder to decompile than Java. |
| **Anti-Debug** | Detects ADB debugging and emulators at runtime. |
| **DEX Encryption** | Encrypts DEX bytecode; decrypted in memory at runtime only. Staged option downloads DEX from a URL instead of embedding it. |
| **Accessibility Service** | Required for keylogger (cross-app input capture), A11Y gesture injection, and screenshot fallback on Android 11+. Auto-enabled when keylogger module is on. |
| **String Encryption** | XOR-encrypts all string literals. Breaks string-search static analysis. |
| **Junk Code** | Inserts dead code blocks into every class. Bloats bytecode, confuses decompilers. |
| **Control Flow Obf** | Wraps conditionals in opaque predicates. |
| **R8 Shrink/Obf** | Runs R8 minifier + identifier renaming. Renames all class/method names, shrinks APK. |
| **Resource Obf** | Randomises drawable and string resource IDs. Incompatible with cover app templates. |

---

![Screenshot: Obfuscation panel with PE Crypter and LLVM options](img/build-obfuscation.png)

## OBFUSCATION section (Windows)

| Option | Description |
|--------|-------------|
| **LLVM Obfuscation** | Applies OLLVM passes during compilation. Requires OLLVM toolchain on server. |
| ↳ CFG Flattening | Restructures all control flow into a flat dispatcher loop. Makes disassembly unreadable. |
| ↳ Bogus Control Flow | Adds fake branches that never execute. Bloats and confuses analysis. |
| ↳ MBA Substitution | Replaces arithmetic with mathematically equivalent complex expressions. |
| ↳ String Obfuscation | Encrypts all string literals in the binary. |
| **VM Protection** | Wraps selected functions in a virtual machine interpreter (CoVirt). Different code on every build. |
| **API Hashing** | Replaces Win32 API names with hashes resolved at runtime. Eliminates API strings from the binary. |
| **PE Crypter** | Wraps the compiled implant in a separate loader stub. Payload is ChaCha20-encrypted inside the loader. |

### PE Crypter — Loader types

| Loader | Description |
|--------|-------------|
| **Basic** | C loader. ChaCha20-encrypted chunked PE. No BCrypt, no PEB walking, no VirtualAlloc strings. Default. |
| **Hell's Gate** | Direct syscalls via runtime SSN extraction. No GetProcAddress in IAT. Halo's Gate fallback for hooked stubs. Best against EDRs. |
| **Zig** | Native Zig loader: ChaCha20, nibble scatter obfuscation, NtAllocateVirtualMemory via runtime resolution. Different code signatures from C loaders. x64 only. |
| **Go** | Go runtime loader with donut shellcode execution. Inline ChaCha20, nibble scatter, XOR-encoded API names. Unique Go PE signature. x64 only. |

### PE Crypter — Options

| Option | Description |
|--------|-------------|
| **Hidden** | Loader runs without a console window. |
| **Sandbox Sleep Check** | Sleeps for a set duration before executing; detects sandboxes that fast-forward time. |
| **Loader Sleep Obf** | Adds jittered sleeps between loader stages. Configure duration in ms. |
| **Legit Startup Calls** | Makes benign API calls before decryption to mimic legitimate startup. Requires Sleep Obf. |
| **Staged Dropper** | Loader downloads the encrypted payload from the Gate at runtime instead of embedding it. Tiny loader file on disk. |

---

## TROJAN section (Windows)

Bundles a legitimate EXE as a decoy. When run, the legitimate EXE executes (via a sacrificial process) while the implant runs in the background. Upload the legitimate EXE, choose a sacrificial process name (default: RuntimeBroker), and optionally enable self-delete of the dropper after launch.

---

## DISGUISE section (Windows/Linux)

Customises the binary's version info and appearance:
- Set company name, product name, description, version numbers, copyright
- Upload a custom icon (ICO)
- Upload a signature donor EXE to copy its signature block (appearance only — not a valid trust-chain signature)
- Set UAC manifest level (asInvoker, requireAdministrator, highestAvailable)

---

## Building and downloading

Click **BUILD**. Compilation typically takes 15–45 seconds for Windows with obfuscation. The download link appears on success. All builds are saved in the **Build History** panel (below the stage panel) and can be re-downloaded at any time.

Deleting a build from history immediately revokes its authentication token — the implant will stop communicating.

---

## Presets and drafts

- **Draft**: your full configuration auto-saves to browser storage. On next visit you are offered to restore it.
- **Presets**: save named configurations to the server. Load them from the preset menu at any time. Useful for standard implant configurations you reuse across engagements.
