---
tags: [grevikt, routes, build]
---

# Build Routes

`backend/routes/build.py`

---

## Build Request Schema

`POST /api/build` accepts a `BuildRequest` body. Key nested types:

### TargetConfig

| Field | Default | Description |
|---|---|---|
| `os` | `"windows"` | `windows`, `linux`, `android`, `macos` |
| `arch` | `"x64"` | `x64`, `x86`, `aarch64`, `armhf` |
| `libc` | `"glibc"` | `glibc` or `musl` (Linux only) |

### ObfuscationConfig

| Field | Default | Description |
|---|---|---|
| `ollvm` | false | OLLVM pass compiler |
| `cfg_flatten` | true | Control flow flattening |
| `bogus_cf` | true | Bogus control flow |
| `substitution` | true | Instruction substitution |
| `string_obf` | true | String obfuscation (compile-time) |
| `vm_protect` | false | CoVirt VM protection |
| `api_hashing` | false | WinAPI hash-resolved at runtime |
| `pe_crypter` | false | PE crypter wrapper |
| `pe_crypter_opts` | `PeCrypterOpts()` | See below |
| `string_encryption` | false | Runtime AES string decryption |
| `junk_code` | false | Junk code insertion |
| `control_flow` | false | Additional CF passes |
| `r8` | false | Android R8 minifier |
| `resource_obf` | false | Resource name obfuscation |

### PeCrypterOpts

| Field | Default | Description |
|---|---|---|
| `hidden` | true | No console window |
| `sleep_check` | true | Anti-sandbox sleep timing check |
| `loader_sleep_obf` | false | Obfuscate loader sleep |
| `loader_legit_calls` | false | Inject benign API calls in loader |
| `sleep_ms` | 0 | Pre-execution sleep (0 = random) |
| `staged` | false | Staged dropper (no embedded payload) |
| `loader_type` | `"basic"` | `"basic"`, `"hellsgate"`, or `"zig"` |

### ExecutionConfig

| Field | Default | Description |
|---|---|---|
| `entry_point` | `"main"` | Entry function name |
| `persistence` | false | Install persistence mechanism |
| `output_format` | `"exe"` | `exe`, `dll`, `so`, `bin` |
| `static_link` | false | Static link (Linux) |
| `hidden` | false | No console window |
| `request_admin` | false | UAC elevation manifest |
| `linux_anti_debug` | true | ptrace/TracerPid/timing checks |
| `linux_harden` | true | Strip + remove .comment/.note |

### AndroidConfig

| Field | Default | Description |
|---|---|---|
| `package` | `"com.android.system.manager"` | APK package name |
| `app_label` | `"System Manager"` | Display name |
| `ndk` | false | Build native JNI layer |
| `anti_debug` | true | Frida/debugger detection |
| `dex_encrypt` | false | DEX encryption |
| `dex_staged` | false | Download DEX from C2 |
| `trojan_bind` | false | Bind into donor APK |
| `trojan_apk_id` | `""` | Donor APK ID |
| `perm_strategy` | `"aggressive"` | Permission request mode |
| `accessibility` | false | Request accessibility service |

### FallbackTransport

| Field | Description |
|---|---|
| `type` | `tcp`, `http`, `websocket`, `dns`, `icmp`, `smb`, `deaddrop` |
| `host/port/http_port` | Transport-specific addressing |
| `dns_domain/dns_server` | DNS transport config |
| `smb_host/smb_pipe` | SMB transport config |
| `dd_url/dd_key` | Dead-drop transport config |

### P2PConfig (mesh)

| Field | Description |
|---|---|
| `listen_port` | Parent mode: accept child connections |
| `parent_host/port` | Child mode: connect to parent implant |
| `parent_session_id` | For topology tracking |
| `peer_key` | 16-byte AES-128 key hex (auto-generated if blank) |

---

## Build API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/build` | Create and compile a new build. Success is `200`; a failed compile is `422` with the same body (`status`, `errors`, `error`). |
| `GET` | `/api/builds` | List the caller's builds |
| `DELETE` | `/api/builds/{build_id}` | Delete build + output file |
| `GET` | `/api/builds/{build_id}/source` | Download the generated source archive |
| `GET` | `/api/download/{build_id}/{filename}` | Download compiled binary (also `HEAD`) |
| `GET` | `/api/builds/presets` | List saved build presets |
| `POST` | `/api/builds/presets` | Create a build preset |
| `DELETE` | `/api/builds/presets/{preset_id}` | Delete a build preset |
| `GET` | `/api/build/restrictions` | Per-user build limits and available options |
| `GET` | `/api/modules` | Full module/capability catalogue (from `backend/codegen/catalog.py`) |

### Toolchain Status

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/ollvm/status` | Is OLLVM available |
| `POST` | `/api/ollvm/setup` | Download + install OLLVM (admin only) |
| `GET` | `/api/covirt/status` | Is CoVirt available |
| `POST` | `/api/covirt/setup` | Build CoVirt from source (admin only) |

---

## Build Restrictions (`GET /api/build/restrictions`)

Returned to the frontend to gate the build form. Admins get all fields unrestricted:

```json
{
  "admin": false,
  "forced_transport": "tcp",      // null if not forced
  "default_host": "c2.domain.com",
  "permissions": {...},
  "quotas": {
    "builds_used": 3,
    "builds_today": 1,
    "max_builds": 10,
    "sessions_active": 2,
    "max_sessions": 5
  },
  "codesign_active": false,
  "osxcross_available": {"x64": true, "arm64": false}
}
```

---

## Module Catalogue (`GET /api/modules`)

Returns all available capabilities (modules) with their options and supported platforms. Key modules:

| Name | Category | Platforms |
|---|---|---|
| `shell` | EXECUTION | all |
| `recon` | COLLECTION | all |
| `file_exfil` | COLLECTION | all |
| `credentials` | COLLECTION | windows, linux, macos |
| `download_exec` | EXECUTION | windows, linux |
| `audio` | COLLECTION | windows, linux, android |
| `screenshot` | COLLECTION | all |
| `keylog` | COLLECTION | all |
| `persistence` | PERSISTENCE | windows, linux |
| `selfdestruct` | UTILITY | all |
| `mod_msf_tunnel` | TUNNEL | windows, linux |
| `mod_miner` | MINER | windows, linux |
| `clipboard` | COLLECTION | windows, linux |
| `webcam` | COLLECTION | windows, linux, android |
| `p2p` | NETWORK | windows, linux |

See also: [[compiler]] for how capabilities map to C template includes.

---

## Build Compilation Flow

![build routes](../assets/diagrams/build-routes.svg)

Build runs in a `ThreadPoolExecutor` (max 4 workers) to avoid blocking the event loop.

---

## Staged Builds

When `pe_crypter_opts.staged = true`:
1. Compiler emits a small stub dropper with no embedded payload
2. At runtime the dropper calls back to `/api/exploit/stage/{token}`
3. The server returns the real payload once, then removes the token

See [[infrastructure]] (`staging.py`) for stage token lifecycle.
