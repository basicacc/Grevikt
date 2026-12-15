# Delivery

After building an implant, you need to get it onto the target. Grevikt provides staging tools for hosting payloads and generating delivery one-liners, plus BadUSB script generation for physical access scenarios.

---

![Screenshot: Staged payload — the upload URL and XOR key that the generated loaders use](img/delivery-stage.png)

## Staging (Build page → STAGE panel)

After a successful build, the stage panel lets you host the payload and get delivery scripts. Choose a hosting method, then copy the generated loader.

### Hosting methods

| Method | Description |
|--------|-------------|
| **paste.rs** | Uploads to paste.rs anonymously. No account needed. Generates a direct download URL. Short-lived. |
| **litterbox** | Uploads to catbox.moe litterbox. Choose expiry: 1h, 12h, 24h, 72h. |
| **GitHub Gist** | Requires a GitHub Personal Access Token (PAT). Hosted as a private gist. More persistent than paste services. |
| **Gate** | Uploads to your own Gate server. Requires Gate URL and token. Most reliable — under your control. |

### Generated loaders

After staging, copy the delivery script for your scenario:

| Loader | Platform | Usage |
|--------|----------|-------|
| PowerShell one-liner | Windows | Paste in a run box, phishing macro, or terminal |
| cmd.exe | Windows | Works without PowerShell |
| mshta | Windows | Executes via HTML application handler |
| bash | Linux | Pipe to bash |

**Split mode**: generates a two-stage loader — a tiny stub that fetches the actual payload separately. Useful when the initial execution context has restrictions on payload size or inline code length.

**Compile loader EXE**: generates a standalone Windows dropper (~50 KB) that fetches and executes the staged payload. No embedded payload in the EXE itself. Good for USB drops and BadUSB scenarios.

---

## Lure URL

Every build gets a unique lure token. The lure URL (`/dl/<token>`) is a direct download link you can embed in phishing pages, link shorteners, or send directly. Available in the stage panel and in the BadUSB page. The token is revoked when the build is deleted.

---

## Build History

Below the stage panel, all previous builds are listed with build ID, timestamp, target OS/arch, and binary size. You can:
- Re-download any build
- Re-open its stage panel
- Delete it (immediately revokes its auth token — the implant stops communicating)

---

![Video: BadUSB page — generating a Rubber Ducky payload for a Windows target](video-placeholder)

## BadUSB page

Generates keystroke injection scripts for HID (Human Interface Device) implants. The device plugs in, is recognised as a keyboard, and types the download-execute command automatically.

### Target OS

Select **Windows** or **Linux**. Changes which execution methods are available.

### Board

| Board | Output |
|-------|--------|
| **Arduino Leonardo / Pro Micro** | Arduino sketch (.ino) using the Keyboard library |
| **DigiSpark ATtiny85** | DigiKeyboard sketch for ATtiny85 |
| **USB Rubber Ducky** | DuckyScript v1 payload |

### Execution method

| Method | Platform | How it works |
|--------|----------|-------------|
| curl (cmd.exe) | Windows | Opens Run box, downloads via curl, executes |
| PowerShell | Windows | Opens Run box, IEX download cradle |
| mshta | Windows | Opens Run box, executes via mshta HTML application handler |
| curl | Linux | Terminal download + pipe to bash |
| wget | Linux | Terminal download + pipe to bash |

### Payload source

- **Custom URL**: enter any publicly accessible URL
- **From builds**: select one of your existing builds and host it automatically (paste.rs, GitHub, or Gate) — the URL is filled in automatically
- **Lure URL**: use the build's built-in lure URL directly — no external hosting needed

### Timing options

| Option | Description |
|--------|-------------|
| **Delay before (ms)** | Wait after plug-in before typing. Gives the OS time to enumerate the HID. Minimum 500ms; 1500ms+ for slow or locked machines. |
| **Delay between (ms)** | Delay between keystrokes. Increase on slow targets to avoid dropped characters. 80–100ms is a safe default. |

> Rubber Ducky output uses DuckyScript's own `DELAY` commands — the delay fields above are auto-converted to DuckyScript syntax.

### Trust token

Adds an authentication token to the download request so the server only serves the payload to devices presenting this token. Prevents casual retrieval of the payload URL by anyone who finds it.
