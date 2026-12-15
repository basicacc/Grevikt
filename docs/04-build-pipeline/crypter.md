---
tags: [grevikt, build-pipeline]
---

# PE Crypter

`backend/codegen/crypter.py`

The PE crypter wraps a compiled Windows PE in an encrypted loader to evade static AV signatures. Triggered when `obfuscation.pe_crypter = true`.

---

## Architecture

```
[original PE]
      │
      ▼
ChaCha20 encrypt
      │
      ▼
nibble-scatter encode (entropy reduction)
      │
      ▼
split into N chunks (each XOR-obfuscated)
      │
      ▼
embed in loader template (basic/hellsgate/zig)
      │
      ▼
compile loader → output PE
```

---

## Encryption Layers

### ChaCha20 (`_chacha20_encrypt`)

Encrypts the payload with ChaCha20 (IETF variant, RFC 8439):
- 32-byte random key
- 12-byte random nonce
- ChaCha20 sigma constants are XOR-masked so "expand 32-byte k" never appears in output

### Nibble Scatter (`_nibble_scatter`)

Optionally applied to reduce entropy of the ciphertext:
- Each byte expanded to 2 bytes via a random 16-value permutation table
- Doubles size but entropy drops from ~8 bits/byte to ~4 bits/byte
- Makes the blob look less like encrypted data to entropy analyzers

### Chunked Loading (`_chunk_ciphertext`)

Splits ciphertext into N chunks (default 4):
- Each chunk XOR-obfuscated with a unique 8-byte key
- Loader reassembles chunks at runtime before decryption

---

## Loader Types

### `basic` — C Loader (default)

A small C stub that:
1. Allocates RWX memory via `NtAllocateVirtualMemory` (direct syscall)
2. Reassembles chunks
3. Decrypts with ChaCha20
4. Maps PE sections manually
5. Resolves imports
6. Jumps to entry point

Anti-sandbox features (if enabled):
- Sleep timing check (`sleep_check`): verifies sleep wasn't accelerated
- Compute loop before decryption (`loader_sleep_obf`): wastes time to evade time-limited sandboxes
- Benign API calls (`loader_legit_calls`): calls innocuous WinAPIs to appear legitimate

### `hellsgate` — Hell's Gate Loader

Same as `basic` but uses Hell's Gate / Tartarus Gate technique for syscall resolution:
- Dynamically finds syscall numbers by walking NTDLL's `EAT`
- Patches around hooked functions by scanning for `mov r10, rcx` / `syscall` sequences
- No hardcoded SSN (system call numbers)

### `zig` — Zig Loader

Native Zig language loader:
- x64 only
- Entry point: `WinMainCRTStartup` (avoids CRT setup differences)
- Uses `.winapi` calling convention for all Windows API calls
- Produces different compiler signatures than MinGW gcc output
- Useful when basic/hellsgate loader patterns are flagged

---

## Staged Mode

When `pe_crypter_opts.staged = true`:
- Loader stub is compiled WITHOUT the encrypted payload embedded
- At runtime, the stub calls back to `/api/exploit/stage/{token}` to fetch the payload
- Payload is delivered once then the stage token is consumed
- Stub only needs to contain: transport logic + HTTP client + decryption key

This minimizes the dropper size and means no static payload is ever written to disk.

---

## C Context (`_build_c_ctx`)

Dictionary passed to the loader Jinja2 template:

| Variable | Description |
|---|---|
| `ct_chunks` | List of chunk dicts: `{data, key, len}` |
| `key_bytes` | ChaCha20 key as C byte array |
| `nonce_bytes` | ChaCha20 nonce as C byte array |
| `sigma_xored` | XOR-masked ChaCha20 sigma |
| `sigma_mask` | Mask to XOR back to recover sigma |
| `sleep_ms` | Pre-exec sleep in ms (0 = skip) |
| `sleep_check` | Enable timing check bool |
| `loader_legit_calls` | Bool |
| `loader_sleep_obf` | Bool |
| `stage_url` | Staged mode only: URL to fetch payload |
| `stage_key` | Staged mode only: ChaCha20 key for payload |
| `n_chunks` | Number of chunks |

---

## PE Utilities (`pe_utils.py`)

Helper functions applied to the output PE to remove build artifacts:

```python
_inject_rich_header(pe_bytes, donor_bytes) -> bytes
# Copy Rich header from a donor PE into the target

_strip_buildid_section(pe_bytes) -> bytes
# Remove .buildid section that contains compiler fingerprint

_patch_debug_directory(pe_bytes) -> bytes
# Zero out debug directory timestamps and PDB path
```

These remove the most common static indicators that a file was freshly compiled.
