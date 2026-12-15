---
tags: [grevikt, build-pipeline, constants]
---

# constants.py — Build Paths & Compiler Registry

`backend/codegen/constants.py` defines all directory paths, compiler tables, toolchain probes, and the shared Jinja2 environment for the build pipeline.

---

## Directory Paths

All paths resolve relative to `backend/codegen/constants.py` (i.e. `../../` = project root):

| Variable | Path | Notes |
|---|---|---|
| `TEMPLATE_DIR` | `templates/` | Jinja2 templates root |
| `OUTPUT_DIR` | `output/` | Default build output (overridden at runtime) |
| `ICON_DIR` | `icons/` | `.ico` files for disguise |
| `DONOR_DIR` | `donors/` | Donor PE files for signature transplant |
| `TROJAN_DIR` | `trojans/` | Trojan sideload source DLLs |
| `APK_DONOR_DIR` | `apk_donors/` | Base APK files for Android builds |
| `OLLVM_DIR` | `toolchains/ollvm-mingw/` | OLLVM-patched MinGW distribution |
| `COVIRT_DIR` | `toolchains/covirt/` | CovirtVM binary protector |
| `OBFUS_DIR` | `toolchains/llvm-obfus/` | LLVM obfuscation plugin |
| `OSXCROSS_DIR` | `$OSXCROSS_DIR` env or `/opt/osxcross` | macOS cross-compiler |

`ICON_DIR`, `DONOR_DIR`, `TROJAN_DIR`, `APK_DONOR_DIR` are created at import time if missing.

### `get_output_dir() → Path`

Returns the live output directory. Reads `server_config.get("output_dir")` if available (set via admin panel); falls back to `OUTPUT_DIR`. Creates it if needed.

---

## Jinja2 Environment

```python
jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATE_DIR)),
    trim_blocks=True,
    lstrip_blocks=True,
)
```

Custom filters registered:
- `xorstr(s, key=0x5A)` — XOR-encodes an ASCII string at build time, returns a C `{0xNN, ...}` byte array including null terminator
- `xorlen(s)` — returns `len(s.encode()) + 1` for buffer sizing

---

## Windows Compiler Table (`COMPILERS`)

| Target | `cc` | `cxx` | Notes |
|---|---|---|---|
| windows/x64 | `x86_64-w64-mingw32-gcc` | `...-g++` | Defines: `_WIN32`, `WIN32`, `_WIN64` |
| windows/x86 | `i686-w64-mingw32-gcc` | `...-g++` | Defines: `_WIN32`, `WIN32` |
| linux/x64 | `gcc` | `g++` | Defines: `__linux__`, `_GNU_SOURCE` |
| linux/x86 | `gcc` | `g++` | Extra: `-m32` |
| linux/aarch64 | `aarch64-linux-gnu-gcc` | `...-g++` | |
| linux/armhf | `arm-linux-gnueabihf-gcc` | `...-g++` | |

Windows libs: `-lws2_32 -lgdi32 -liphlpapi -ladvapi32 -luser32 -lshell32 -luuid -lcrypt32 -lmpr -lbcrypt -lwlanapi -lwininet -lwbemuuid`

Linux libs: `-lpthread -ldl -lrt -lutil`

---

## OLLVM Compiler Table (`OLLVM_COMPILERS`)

Uses system `clang`/`clang++` with ollvm-mingw sysroot flags. Available for windows/x64 and windows/x86. The `sysroot_flags` list includes `--target`, `--sysroot`, `-isystem`, `-L` paths, `-fuse-ld=lld`, `-rtlib=compiler-rt`.

---

## macOS Cross-Compiler (osxcross)

Target triple: `{arch}-apple-darwin23` (macOS 14 SDK).

| Arch | CC |
|---|---|
| x64 | `x86_64-apple-darwin23-clang` |
| arm64 | `aarch64-apple-darwin23-clang` |

### `has_osxcross(arch) → bool`
Checks PATH and `$OSXCROSS_DIR/bin/` for the compiler binary.

### `get_osxcross_compiler(arch) → dict | None`
Returns `{cc, strip, lipo, bin_dir, arch}` or None if not available.

---

## musl-libc Cross-Compilers

For static Linux builds without glibc dependency.

| Arch | CC |
|---|---|
| x64 | `x86_64-linux-musl-gcc` |
| x86 | `i686-linux-musl-gcc` |
| aarch64 | `aarch64-linux-musl-gcc` |
| armhf | `arm-linux-musleabihf-gcc` |

### `has_musl(arch) → bool`
### `get_musl_compiler(arch) → dict | None`
Returns same structure as `COMPILERS` entries, with appropriate strip/objcopy binaries.

---

## Toolchain Probe Functions

| Function | Returns |
|---|---|
| `has_ollvm() → bool` | True if ollvm clang + obfus plugin both present |
| `has_covirt() → bool` | True if `toolchains/covirt/build/covirt` or `covirt` on PATH |
| `has_osxcross(arch) → bool` | True if osxcross compiler available |
| `has_musl(arch) → bool` | True if musl-gcc on PATH |
| `get_covirt_bin() → str | None` | Path to covirt binary |
| `get_obfus_plugin() → str | None` | Path to `obf_plugin.so` |
| `get_musl_compiler(arch) → dict | None` | Full compiler dict or None |
| `get_osxcross_compiler(arch) → dict | None` | Full compiler dict or None |

---

## Internal Helpers

### `_find_ollvm_clang(arch) → str | None`
Checks `OLLVM_DIR/bin/{triple}-clang`, `OLLVM_DIR/bin/clang`, then PATH.

### `_find_obfus_plugin() → str | None`
Checks `OBFUS_DIR/build/obf_plugin.so`.

### `_find_obfus_runtime(target_os) → str | None`
Returns path to `libobf_runtime.a` (linux) or `libobf_runtime_win64.a` (windows).

### `_find_covirt_bin() → str | None`
Checks `COVIRT_DIR/build/covirt` then PATH.

### `_ollvm_sysroot_flags(arch) → list[str]`
Builds the full sysroot flag list for using system clang with the ollvm-mingw headers/libs.

---

## See Also

- [[compiler]] — imports all of these; uses `COMPILERS`, `jinja_env`, `get_output_dir`
- [[android-build]] — uses `APK_DONOR_DIR`
- [[macos-build]] — uses `get_osxcross_compiler`
- [[crypter]] — uses `DONOR_DIR`, `TEMPLATE_DIR`
