---
tags: [grevikt, index]
---

# Grevikt — Documentation Index

Grevikt is a full-stack C2 (command-and-control) framework. It consists of a **Python/FastAPI backend**, a **Svelte 4 frontend**, **C/C++ implant templates** (Windows/Linux/macOS), **Java/Android templates**, and tooling for building, encrypting, and deploying implants.

---

## Sections

### 01 — Overview
- [[architecture]] — System components, data flows, high-level diagram
- [[quickstart]] — Running, deploying, first login

### 02 — Backend (Python)
- [[app]] — FastAPI entry point, middleware, WebSocket endpoints
- [[state]] — Global in-memory state: session dict, queues, broadcast
- [[sessions]] — ShellSession and ExfilSession dataclasses
- [[transport]] — XorStream / AesCtrStream encryption wrappers
- [[auth]] — JWT tokens, bcrypt passwords, TOTP
- [[database]] — All 40+ SQLite tables and every DB function
- [[listeners]] — TCP exfil handler + all alternate listeners (DNS/WS/ICMP/SMB/deaddrop)
- [[campaigns]] — Campaign workspaces, membership, role enforcement
- [[permissions]] — Per-user permissions, IP filter, password policy, license
- [[infrastructure]] — Hub/spoke cluster, gate monitor, Metasploit relay, staging
- [[notifications]] — Mailer, webhooks, admin notifications, playbooks, loot
- [[utilities]] — Audit log, geo lookup, exfil archiver, metrics, backup, scheduler

### 03 — API Routes
- [[auth-routes]] — Login, invite redemption, TOTP, API keys, user notifications, settings
- [[build-routes]] — Build creation, module catalogue, build restrictions, OLLVM/CoVirt setup
- [[sessions-routes]] — Session commands, bulk command, cleanup, network topology
- [[exfil-routes]] — Exfil browse, download tickets, HTTP transport check-in, spoke exfil
- [[reference]] — Every route, generated from the app
- [[admin-routes]] — User management, invites, licenses, groups, IP rules, server config
- [[other-routes]] — Detection reporting, exploit/staging, delivery, loot, BadUSB, chat, playbooks, metrics
- [[email-routes]] — Password reset, email verify (rate-limited, token-based)
- [[event-routes]] — Live event feed (session connects, exfil, cmd results)
- [[gate-routes]] — DNS proxy + TCP-over-HTTP tunnel for gate relay traffic
- [[relay-routes]] — Gate build, registration, heartbeat, health reporting
- [[showcase-routes]] — Public landing page, pricing table, media serving
- [[supplychain-routes]] — npm/pip/VSCode malicious package generator
- [[phish-routes]] — Email phishing, page cloning, lure delivery

### 04 — Build Pipeline
- [[overview]] — Full pipeline: source gen → compile → crypter → sign
- [[crypter]] — PE encryption, ChaCha20, nibble scatter, loader types
- [[str-crypt]] — Compile-time string encryption, split key scheme
- [[api-hashes]] — Win32 API hash table, DJB2, PEB walk resolver
- [[android-build]] — Android APK build, Java obfuscation, DEX encrypt, trojan binding
- [[macos-build]] — macOS cross-compile via osxcross, signing
- [[compiler]] — Source generation, template rendering, compilation flags, post-compile hardening
- [[pe-utils]] — PE import analysis, signature transplant, Rich header injection, timestamp zeroing
- [[constants]] — Directory paths, compiler tables (GCC/OLLVM/musl/osxcross), Jinja2 env

### 05 — Implant Templates
- [[overview]] — Template directory structure, all 216 templates by category
- [[core]] — main.c.j2, c2_exfil.c.j2, c2_cmd.c.j2, frame protocol, anti-debug
- [[modules]] — All mod_*.c.j2: credentials, keylogger, screenshot, audio, persistence, etc.
- [[transports]] — TCP, HTTP, WebSocket, DNS, ICMP, SMB, dead-drop transport templates
- [[android-templates]] — All Android Java module templates + native C modules
- [[macos-templates]] — All macOS C templates (core, modules, transport)

### 06 — Frontend
- [[overview]] — Svelte 4 structure, pages, WebSocket events, component tree
- [[stores]] — All Svelte stores: sessions, visibleSessions, activeCampaign, auth, etc.

### 07 — Tools
- [[exfil-viewer]] — Standalone ZIP viewer: file types, keylog renderer, credential table
- [[deployment]] — Docker, ports, hub/spoke setup, gate relay, backup

