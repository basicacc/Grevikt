---
tags: [grevikt, build-pipeline]
---

# Build Pipeline Overview

`backend/codegen/`

---

## Pipeline Stages

![overview](../assets/diagrams/overview.svg)

---

## Module Map

| Module | File | Purpose |
|---|---|---|
| `compiler.py` | `codegen/compiler.py` | Orchestrates full build: source gen, compile, crypter |
| `crypter.py` | `codegen/crypter.py` | PE crypter: ChaCha20 encrypt + loader generation |
| `constants.py` | `codegen/constants.py` | Compiler paths, template dirs, toolchain detection |
| `str_crypt.py` | `codegen/str_crypt.py` | Compile-time string encryption for config strings |
| `api_hashes.py` | `codegen/api_hashes.py` | WinAPI hash computation for hash-resolved calls |
| `pe_utils.py` | `codegen/pe_utils.py` | PE header manipulation (rich header, debug strip) |
| `android_compiler.py` | `codegen/android_compiler.py` | Android APK build (javac + dx/d8, optional NDK) |
| `macos_compiler.py` | `codegen/macos_compiler.py` | macOS build via osxcross |
| `java_obfuscation.py` | `codegen/java_obfuscation.py` | Java/Android string obfuscation, resource renaming |
| `hollowing.py` | `codegen/hollowing.py` | Process hollowing wrapper |
| `lure.py` | `codegen/lure.py` | Lure document generation (Office, PDF) |

---

## Source Generation (`generate_source`)

`compiler.py::generate_source(config)` is the main entry point:

1. Creates `build_dir` under `OUTPUT_DIR/{name}_{rand}`
2. Generates cryptographic material:
   - `transport_key` — 32-byte random XOR/AES key embedded in implant
   - SEAL RSA-2048 keypair — `_generate_seal_keypair(config)`
   - Server signing keypair — `_generate_server_sign_keypair(config)`
3. Builds Jinja2 context (`ctx`) with all config values
4. Generates `str_crypt.h` — encrypted config strings (c2_host, URIs)
5. Renders `main.c.j2` → `main.c`
6. Renders module templates: `mod_{name}.c.j2` + `mod_{name}.h.j2` for each capability
7. Renders transport templates for non-TCP transports
8. Renders core templates: `c2_exfil`, `c2_cmd`, `c2_aes`, `proc_utils`, `ipc_pipe`, `hotpatch`
9. Renders Windows-only templates: `builtin_tools`, `mod_bof`, `mod_loader`

### Context Variables (`ctx`)

Key values available to all Jinja2 templates:

| Variable | Description |
|---|---|
| `config` | Full BuildRequest config dict |
| `target_os` | `windows`, `linux`, `android`, `macos` |
| `target_arch` | `x64`, `x86`, `aarch64`, `armhf` |
| `sc` | `StrCryptContext` — encrypted config strings |
| `cmd_hash_seed` | Hash seed for CoVirt command dispatch |
| `cmd_hashes` | Dict of command name → hash value |
| `telegram_enabled` | Bool — Telegram relay module present |
| `discord_enabled` | Bool — Discord relay module present |
| `msf_tunnel_enabled` | Bool — MSF tunnel module present |
| `p2p_listen_port` | P2P parent listen port |
| `p2p_parent_host` | P2P child: parent host |
| `p2p_peer_key_bytes` | P2P AES-128 key as C array initializer |

---

## Compilation (`compile_binary`)

After source generation, `compile_binary(build_dir, config)` calls the appropriate compiler:

### Windows (mingw cross-compile)

```bash
x86_64-w64-mingw32-gcc main.c c2_exfil.c c2_cmd.c ... \
  -o output.exe \
  -lws2_32 -lshlwapi -lole32 -lntdll \
  [-mwindows]        # hidden window
  [-static-libgcc]   # reduce dependencies
```

OLLVM pass: uses `OLLVM_DIR/bin/x86_64-w64-mingw32-gcc` instead of system gcc.

### Linux (native gcc)

```bash
gcc main.c c2_exfil.c ... \
  -o output \
  [-lpthread -ldl -lX11]  # X11 only if screenshot/keylog enabled
  [-static]                # musl libc
  [-Wl,--strip-all]        # linux_harden
```

Cross-compilers for non-native arch:
- `aarch64-linux-gnu-gcc` for ARM64
- `arm-linux-gnueabihf-gcc` for ARMhf
- `x86_64-linux-musl-gcc` for musl x64

### Android

See [[android-build]].

### macOS

See [[macos-build]].

---

## Post-Compilation Steps

After the binary is produced:

1. **PE Crypter** (Windows only, if `obfuscation.pe_crypter = true`): see [[crypter]]
2. **osslsigncode** (Windows only, if code-signing cert configured): embeds Authenticode signature
3. **Strip + harden** (Linux, if `execution.linux_harden = true`):
   - `strip --strip-all`
   - `objcopy --remove-section .comment --remove-section .note`

---

## Toolchain Detection (`constants.py`)

At startup, `constants.py` detects available toolchains:

```python
has_ollvm()    # checks for OLLVM_DIR/bin/x86_64-w64-mingw32-gcc
has_covirt()   # checks for COVIRT_DIR/build/covirt binary
has_musl()     # checks for x86_64-linux-musl-gcc in PATH
has_osxcross(arch)  # checks for osxcross wrapper for x64 or arm64
```

Paths:
- `TEMPLATE_DIR` — `backend/templates/`
- `OUTPUT_DIR` — `data/output/` (overridable via `server_config`)
- `DONOR_DIR` — `data/donors/` — PE donor files for trojan-binding
- `APK_DONOR_DIR` — `data/apk_donors/` — APK donor files
- `ICON_DIR` — `data/icons/`
- `OLLVM_DIR` — `data/toolchains/ollvm-mingw/`
- `COVIRT_DIR` — `data/toolchains/covirt/`
