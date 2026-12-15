# Modules Reference

Modules are compiled into the implant at build time. You cannot add a module to a running implant without redeploying, but you can dynamically load additional capabilities into a live session via the **LOAD** tab (BOF, PE, .NET, ELF) without touching the implant binary.

![Screenshot: Build page module panel showing module categories and enabled modules](img/build-modules-panel.png)

---

## COLLECTION

### credentials `Windows · Linux · Android`

Collects saved browser passwords, cookies, autofill, saved payment cards, browser extension wallets, desktop wallet files, SSH private keys, cloud credentials (AWS, Azure, GCP), and password manager databases.

**Windows details:**
- Chrome 127+ introduced App-Bound Encryption (v20 prefix blobs). The module calls the IElevator COM service to decrypt the master key. If the service is not running, it falls back to exfilling the raw `Login Data` and `Local State` files as `CREDS_RAW_*` tags for offline decryption.
- Supports 40+ browser extension wallets (MetaMask, Phantom, Coinbase, Keplr, Rabby, OKX, Binance Wallet, Eternl, Martian, Petra, Leap, Uniswap, and more).
- Desktop wallets: Bitcoin Core, Electrum, Exodus, Atomic, Wasabi, Jaxx, Guarda, Sparrow, Frame, Ledger Live, Daedalus, Bisq, Specter, Solana CLI (`WALLET_SOLANA_KEYPAIR` tag), NEAR CLI, Phantom Desktop, and more.

**Linux details:**
- Queries GNOME Keyring via `secret-tool lookup application chrome/chromium/brave` to get the real PBKDF2 master key (not the hardcoded "peanuts" fallback used on headless systems).
- Queries KWallet via `kwallet-query` for Chrome, Chromium, and Brave keys.
- If both fail, raw Login Data is exfilled for offline decryption.
- Firefox: tries multiple libnss3.so paths including Snap Firefox path.

**Output**: CREDS tab, COOKIES tab, FILES tab (CREDS / COOKIES / WALLET_* / CREDS_RAW_* tags)

---

### screenshot `Windows · Linux · Android`

Captures the screen. Configure single capture or interval mode (captures every N seconds).

On Android uses MediaProjection — requires screen recording permission on first capture.

**Output**: SCREENSHOTS tab (SCREENSHOT tag)

---

### keylogger `Windows · Linux · Android`

Captures all keystrokes with active window/application context. On Android requires Accessibility Service enabled at build time (auto-enabled when this module is on).

**Output**: KEYLOG tab (KEYLOG tag)

---

### clipboard `Windows · Linux`

Captures clipboard contents (text and images). Trigger on demand or configure continuous monitoring.

**Output**: CLIPBOARD tab for text, SCREENSHOTS tab for images

---

### audio `Windows · Linux · Android`

Records the microphone. Single capture (set duration) or ambient continuous mode.

**Output**: AUDIO tab (AUDIO tag)

---

### webcam `Windows · Linux`

Captures from the device camera. Single capture.

**Output**: SCREENSHOTS tab (WEBCAM tag)

---

### file_exfil `Windows · Linux · Android`

Searches the filesystem for documents and exfils them. Configure max depth (folder levels) and max file size. On Android also provides media browsing (photos, videos, documents) in the FILES tab.

**Output**: FILES tab (FILE tag)

---

### recon `Windows · Linux · Android`

Collects a full system snapshot: hostname, OS version, CPU, RAM, disk layout, network interfaces, active connections, running processes, installed software, environment variables. On Windows also collects AV/EDR detection, domain info, domain controller IP, and domain group memberships.

**Best practice**: run automatically on first check-in (disable manual-only in module options) to get an immediate picture of the target.

**Output**: RECON tab (RECON tag)

---

## EXECUTION

### shell `Windows · Linux · Android`

Interactive reverse shell over WebSocket. Full PTY — use from the SHELL tab. Ctrl+C sends interrupt, Ctrl+D closes.

**Note**: On Android the shell is sandboxed to the app's permissions unless the device is rooted.

---

### download_exec `Windows · Linux`

Downloads a file from a URL and executes it. Useful for chaining additional payloads or tools.

---

### process_inject `Windows`

Injects shellcode into a target process. Used from the PROCESSES tab — select a process and send shellcode.

---

## PERSISTENCE

### persistence `Windows · Linux · Android`

Installs a persistence mechanism to survive reboots. Configure the method in module options:

- **Windows**: registry Run key, startup folder, scheduled task, service
- **Linux**: cron job, systemd service, bashrc/profile, XDG autostart
- **Android**: app already persists as a foreground service; this module can re-enable it if killed

---

### pam `Linux`

Installs a PAM (Pluggable Authentication Modules) backdoor that captures all authentication attempts system-wide — login, sudo, SSH, su. Survives password changes. Captured credentials appear in the LINTOOLS → PAM section.

---

### fakesudo `Linux`

Drops a fake `sudo` wrapper earlier in the user's PATH than the real sudo. When the user runs any `sudo` command, the fake wrapper captures the password, then passes through to the real sudo so behaviour appears normal. Captured passwords appear in LINTOOLS → FAKE SUDO.

---

### antiforensics `Windows · Linux`

Cleans logs, command history, browser history, prefetch files, and other forensic artifacts. Can run on demand from LINTOOLS tab (Linux) or be configured to run automatically on implant exit at build time (Auto Clean on Exit option).

**Output**: AF tag in FILES tab

---

## REMOTE ACCESS

### remote_desktop `Windows · Linux · Android`

Live screen view with mouse/keyboard input forwarding. View from the REMOTE tab.

- **Windows**: enables RDP (via registry) or VNC from the REMOTE tab toolbar
- **Linux**: enables xrdp or x11vnc
- **Android**: MediaProjection stream rendered in browser

---

### ssh_harvest `Linux`

Patches the OpenSSH client to log all outgoing connection details: hostname, username, and password. Completely transparent to the user — SSH connections work normally. Results appear in LINTOOLS → SSH HARVEST and are also included in CREDS tab output.

**Output**: SSH_HARVEST tag in FILES tab

---

## UTILITY

### miner `Windows · Linux`

Runs an XMRig-based Monero miner. Configure pool URL and wallet address in module options. Control from the MINER tab: start, stop, get status. Live hashrate and share counts update automatically.

**Output**: MINERSTAT tag (live stats)

---

### msf_tunnel `Windows · Linux`

Enables Metasploit tunneling through the implant channel. When enabled, an MSF relay can be opened from the Exploit page without exposing any new ports or IP addresses — traffic multiplexes inside the existing gate connection the implant already holds.

Must be enabled at build time. Without it, the **Start Tunnel** button on the Exploit page stays inactive for this session.

> See [Exploit / MSF](12-exploit.md) for tunnel setup, the module browser, post-ex modules, and the vulnerability/loot database.

---

### toast `Windows`

Sends a Windows toast notification visible to the logged-in user. Configure from the TOAST tab:
- **AUMID**: the application identity the notification appears to come from (pick from common apps or enter a custom AUMID)
- **Scenario**: default, reminder, alarm, or incomingCall (affects how it renders and sounds)
- **Title and body**: notification text
- **Icon URL**: optional image shown in the notification

---

## DESTRUCTIVE

> **All destructive operations are irreversible. Confirm before triggering.**

### selfdestruct `Windows · Linux · Android`

Removes the implant binary, cleans up persistence mechanisms, and exits. Sends a final beacon before terminating. The session will show as offline afterward.

---

### wiper `Windows · Linux`

Wipes specified directories or drives. Configure target paths in the DESTRUCT tab before triggering. Cannot be undone.

---

### encrypt `Windows · Linux`

Encrypts files with AES. An AES key is generated per session and displayed in the DESTRUCT tab. **Copy the key before triggering — there is no recovery without it.** The session's DESTRUCT tab shows the key.

---

## See also

- **Exploit / MSF** — Metasploit integration routed through the implant channel. Requires the `msf_tunnel` module enabled at build time. See [Exploit / MSF](12-exploit.md).
- **Sessions** — Module output is delivered to session tabs (CREDS, SCREENSHOTS, KEYLOG, etc.) and the FILES tab. See [C2 Sessions](04-sessions.md).
- **Building** — Module selection and options are configured at build time. See [Building Implants](02-building-implants.md).
