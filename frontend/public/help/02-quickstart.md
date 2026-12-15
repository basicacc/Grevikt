# Quick Start

Get your first live session in about 10 minutes. This walkthrough assumes you're already logged in.

---

## 1 — Set up a Gate

A Gate is a forwarding binary you deploy on infrastructure you control. Implants connect to it — the Gate relays traffic to the backend without ever exposing the backend's address.

Go to **Settings → GATES** and click **BUILD GATE**.

| Field | What to set |
|-------|------------|
| **OS** | `linux` for a VPS (most common) |
| **Arch** | `x64` |
| **Listen port** | `443` — blends with HTTPS traffic |
| **Transports** | At minimum, enable **HTTPS** |

Download the binary, then deploy it to any internet-reachable machine:

```bash
scp grevikt-gate root@YOUR_VPS:/opt/grevikt-gate
ssh root@YOUR_VPS "chmod +x /opt/grevikt-gate && /opt/grevikt-gate"
```

The Gate registers with the backend automatically. Its status turns **ONLINE** in the Gates panel within a few seconds.

![Screenshot: GATES tab with the custom domain field and the gate binary form](img/settings-gates.png)

> If a Gate is already set up and online, skip to step 2.

---

## 2 — Build an implant

Go to the **Build** page.

1. **TARGET** — set the OS (Windows or Linux to match your target)
2. **CONNECTION** → **Gate Host**: your VPS IP or domain, **Gate Port**: `443`
3. **Sleep**: `5000`, **Jitter**: `10` — fast enough to test with
4. Leave obfuscation off for your first build
5. Enable any modules you want (start with **screenshot** and **recon**)
6. Click **BUILD**

Compilation takes 5–20 seconds. A download link appears on success.

![Video: Build page walkthrough — modules, connection settings, and downloading the output](video-placeholder)

![Screenshot: Build page with modules enabled and CONNECTION fields filled in](img/build-connection.png)

---

## 3 — Execute on the target

Run the built binary on your target machine:

```powershell
# Windows
.\implant.exe
```

```bash
# Linux
chmod +x ./implant && ./implant
```

Within one beacon interval (5 seconds with the settings above) a new session appears in the **C2** page sidebar.

![Screenshot: Session appearing in the session list after first check-in](img/sessions-overview.png)

---

## 4 — First commands

Click the session in the sidebar.

**RECON tab** — full system info in one click: hostname, OS, user, hardware, network interfaces, installed software, environment variables.

**SHELL tab** — interactive reverse shell. Type commands directly:

```
whoami
hostname
ipconfig     # Windows
ip addr      # Linux
```

**SCREENSHOTS tab** → click **CAPTURE** — a screenshot arrives within one beacon cycle and appears inline.

**CREDS tab** → click **DUMP ALL** — browser passwords, cookies, autofill, and saved cards, parsed and listed.

![Screenshot: RECON tab with results collected from a live Linux session](img/sessions-recon.png)

---

## What's next

| Topic | Where |
|-------|-------|
| All build options — transports, formats, obfuscation, crypter | **Building Implants** |
| Every module and its configuration | **Modules** |
| All session commands and tabs in detail | **Sessions** |
| Getting payloads onto real targets (BadUSB, macros, staging) | **Delivery** |
| Staying undetected — infra, OPSEC, sleep intervals | **OpSec** |
| Discord / Telegram alerts for new sessions and loot | **Relays** |
