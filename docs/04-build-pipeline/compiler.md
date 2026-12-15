---
tags: [grevikt, build-pipeline, compiler]
---

# compiler.py — Source Generation & Compilation

`backend/codegen/compiler.py` has two stages: **source generation** (renders Jinja2 templates into a build directory) and **compilation** (invokes gcc/clang/covirt on those sources).

---

## Helper Functions

### `_gen_cb_enc_ctx() → dict`

XOR-encodes clipboard API names (user32, kernel32, shell32 and 14 specific APIs) at build time with a random 16-byte key. Returns a dict with `key`, `key_len`, and per-API `{name}` / `{name}_len` fields for use in templates so the strings never appear in the IAT.

### `_find_top_level_include_end(lines) → int`

Scans C source lines and returns the line index after the last top-level `#include` (skipping those inside `#ifdef` blocks). Used to insert `api_hash.h` into each translation unit when API hashing is enabled.

### `_generate_seal_keypair(config)`

Generates a 2048-bit RSA keypair for SEAL (ChaCha20 + RSA key exchange). Writes three config keys:
- `saas_privkey_pem` — PKCS8 PEM (stored in build dir as `.seal_privkey.pem`, **not** baked into binary)
- `saas_pubkey_win` — custom blob format (4-byte magic `0x31415352`, 2048-bit, e-bytes, n-bytes) as C byte array
- `saas_pubkey_der` — SubjectPublicKeyInfo DER as C byte array

Skips if `saas_privkey_pem` already present (rebuild case).

### `_generate_server_sign_keypair(config)`

Same as `_generate_seal_keypair` but for the server signing key (used to authenticate server → implant commands). Writes `server_sign_privkey_pem`, `server_sign_pubkey_win`, `server_sign_pubkey_der`.

---

## Source Generation

### `generate_source(config) → Path`

Main source generator for normal (online) builds. Returns the `build_dir` path.

**Steps:**

1. Creates `build_dir = output/{name}_{8 hex chars}/`
2. Extracts `target_os`, `target_arch` from config
3. Generates P2P config (`p2p_listen_port`, `p2p_parent_*`, random `p2p_peer_key_bytes`)
4. Generates a 32-byte random `transport_key` (hex stored in config, C array in template ctx)
5. Calls `_generate_seal_keypair()` and `_generate_server_sign_keypair()`
6. Resolves transports list (falls back to `config.transport` → `"tcp"`)
7. Sets malleable HTTP defaults if `"http"` in transports
8. Converts `kill_date` ISO string → unix timestamp
9. Builds `str_crypt` context for `c2_host`, `poll_uri`, `exfil_uri`
10. Optionally generates `cmd_hash_seed` + `cmd_hashes` dict for DJB2-based command dispatch (when `obfuscation.vm_protect` is set)
11. Renders and writes:
    - `str_crypt.h` from `str_crypt.h.j2`
    - `covirt_stub.h`, `winhttp_dynamic.h` (static copies)
    - `main.c` from `main.c.j2`
    - Transport templates: `transport_dns`, `transport_ws`, `transport_icmp`, `transport_deaddrop`, `transport_smb` (`.c.j2` + `.h.j2`)
    - `api_hash.h` from `api_hash.h.j2` (if `api_hashing` enabled)
    - Core files: `c2_exfil`, `c2_cmd`, `c2_aes`, `proc_utils`, `ipc_pipe`, `hotpatch` (each `.c` + `.h`)
    - P2P files: `mod_p2p.c/h` if P2P is configured
    - `mod_sysinfo.c/h` for windows and linux
    - Windows-only: `builtin_tools.c/h`, `mod_bof.c/h`, `mod_loader.c/h`
    - Linux-only: `mod_loader.c/h`
    - RandomX blob: if miner capability is selected, reads the prebuilt `.so`/`.dll` from `backend/resources/` and writes `randomx_blob.c` as a static C byte array; also writes `pthread_blob.c` on Windows
    - All module templates: `mod_{name}.c.j2` + `.h.j2` per capability in `config.capabilities`
    - Windows disguise: renders `resources.rc` (version info, icon, padding) if `config.disguise` is set
12. Pops private keys into `.seal_privkey.pem` / `.server_sign_privkey.pem`
13. If `api_hashing`: inserts `#include "api_hash.h"` at the top of every `.c` that doesn't already have it

### `_generate_offline_source(config) → Path`

Offline variant — only renders modules that work without a live C2 (see `_OFFLINE_CAPABLE_MODULES`). Always includes the miner module. Writes stub `c2_exfil.h` and `c2_cmd.h` so modules compile without the transport layer. Handles `watchdog → persistence` dependency.

**`_OFFLINE_CAPABLE_MODULES`:** `persistence`, `process_inject`, `evasion`, `watchdog`, `selfdestruct`, `antiforensics`

### `generate_sideload_source(config, proxy_dll_name, proxy_exports) → Path`

Generates source for a DLL sideload trojan. Writes `trojan_sideload.c` (from `trojan_sideload.c.j2`) and `trojan_sideload.def` (export ordinals for the proxy DLL). Shares most setup logic with `generate_source` but skips Linux-specific files.

---

## Compilation

### `compile_source(build_dir, config) → Path | None`

Compiles sources in `build_dir`. Returns the output binary path, or `None` on error (writes `compile_error.log`).

**Compiler selection:**

| Condition | Compiler |
|---|---|
| `obfuscation.ollvm` + windows + ollvm available | OLLVM clang (from `OLLVM_COMPILERS`) |
| linux + (musl libc or static_link) + musl available | musl-gcc cross-compiler |
| otherwise | GCC from `COMPILERS` dict |

**Key compile flags injected:**

| Flag | Condition |
|---|---|
| `-fno-ident` | Linux — suppresses GCC version in `.comment` |
| `-DCOVIRT_VM_PROTECT` | `vm_protect` enabled |
| `-DTELEGRAM_STANDALONE` / `-DDISCORD_STANDALONE` | Standalone module mode |
| `-DHTTP_TRANSPORT` | Any non-TCP transport present |
| `-DTCP_TRANSPORT` | `"tcp"` in transports |
| `-DHT_PORT_OVERRIDE={port}` | HTTP transport with custom port |
| `DNS_TRANSPORT`, `WS_TRANSPORT`, `ICMP_TRANSPORT`, `DEADDROP_TRANSPORT`, `SMB_TRANSPORT` | Respective transports |
| `-shared -fPIC -DBUILD_DLL` | DLL/SO output format |
| `-nostdlib -fPIC -fno-stack-protector -static -Wl,--oformat=binary` | Shellcode format |
| `-static` | `execution.static_link` set |

**OLLVM path (per-TU compilation):**

Uses `_compile_tu()` which tries `strong` then `light` obfuscation levels with 2 seed attempts each before falling back to a plain compile.

**Post-compilation steps:**

1. **CovirtVM:** runs `covirt` on the output if `vm_protect` is set and `has_covirt()` — replaces output in-place
2. **Linux hardening:** `strip --strip-all` then `objcopy --remove-section` for `.comment`, `.note.gnu.build-id`, `.note.ABI-tag`, `.gnu_debuglink`
3. **PE timestamp zeroing:** `_zero_pe_timestamp()` on Windows output
4. **Signature transplant:** copies Authenticode signature from donor file (`.sig` cached in `donors/`) via `_extract_signature()` + `_transplant_signature()`
5. **Shellcode extraction:** runs `objcopy -O binary -j .text` to produce a `.bin` for Windows shellcode output

---

## Internal Helpers for OLLVM

### `_write_obf_yaml(build_dir, obf, level) → Path`

Writes an obfuscation config YAML for the llvm-obfus plugin. Controls MBA depth, block splitting, string encoding, constant encoding, and indirect dispatch. `strong` uses more aggressive settings than `light`.

### `_compile_tu(cc, src, obj, base_flags, plugin_path, obf, build_dir) → (bool, str)`

Compiles a single translation unit with the obfuscation plugin. Tries `strong` → `light` with 2 seed attempts each, then plain. Returns `(success, stderr)`.

---

## Stub Constants

```python
_C2_EXFIL_STUB  # no-op c2_exfil.h for offline builds
_C2_CMD_STUB    # no-op c2_cmd.h for offline builds
```

---

## See Also

- [[constants]] — `COMPILERS`, `TEMPLATE_DIR`, `jinja_env`, toolchain helpers
- [[pe-utils]] — `_extract_signature`, `_zero_pe_timestamp`, `_transplant_signature`
- [[str-crypt]] — `make_str_crypt_context`
- [[api-hashes]] — `compute_api_hashes`
- [[crypter]] — wraps output from `compile_source`
- [[overview]] — full build pipeline flow
