---
tags: [grevikt, build-pipeline, android]
---

# Android Build Pipeline

`backend/codegen/android_compiler.py`

---

## Toolchain Requirements

| Tool | Location | Purpose |
|---|---|---|
| `javac` | System PATH | Compile `.java` → `.class` |
| `d8` | `ANDROID_HOME/build-tools/{ver}/d8` | Convert `.class` → `.dex` |
| `aapt2` | `ANDROID_HOME/build-tools/{ver}/aapt2` | Compile + link resources |
| `apksigner` | `ANDROID_HOME/build-tools/{ver}/apksigner` | Sign APK |
| `android.jar` | `ANDROID_HOME/platforms/android-{ver}/android.jar` | Compile-time classpath |
| NDK clang | `ANDROID_NDK_ROOT/toolchains/llvm/prebuilt/...` | Optional native JNI layer |

SDK path: `$ANDROID_HOME` → `$ANDROID_SDK_ROOT` → `~/Android/Sdk`

NDK path: `$ANDROID_NDK_ROOT` → `$ANDROID_HOME/ndk/*` → `/opt/android-sdk/ndk/*` → `/opt/android-ndk-*`

---

## Build Steps

![android build](../assets/diagrams/android-build.svg)

---

## Java Templates (`templates/android/`)

The Java source is rendered from Jinja2 templates:

| Template | Description |
|---|---|
| `GreviktService.java.j2` | Main foreground service — C2 connectivity loop |
| `GreviktReceiver.java.j2` | BroadcastReceiver for BOOT_COMPLETED, SMS, calls |
| `MainActivity.java.j2` | Entry Activity (cover UI) |
| `mod_*.java.j2` | Per-module Java implementations |
| `covers/{name}Activity.java.j2` | Fake app UI overlays |
| `native/jni.c.j2` | Native JNI glue layer (NDK builds) |

Cover templates (disguise the app with a real UI):

| Cover | App label |
|---|---|
| `system_update` | System Update |
| `security_scanner` | Security Scanner |
| `battery_optimizer` | Battery Optimizer |
| `wifi_analyzer` | WiFi Analyzer |
| `file_manager` | File Manager |

---

## Java Obfuscation (`java_obfuscation.py`)

Applied before compilation:

| Function | Description |
|---|---|
| `encrypt_java_source(source)` | Encrypt string literals with a per-build XOR key |
| `generate_decryptor_class()` | Generates the runtime string decryptor class |
| `generate_java_junk()` | Dead code / junk method generation |
| `insert_junk_into_java(source)` | Inserts junk methods into source |
| `convert_switch_to_ifelse(source)` | Replaces switch statements with if/else chains |
| `obfuscate_control_flow(source)` | Adds opaque predicates and loop transformations |

With `r8: true`, R8 (`d8 --release`) runs after compilation for additional minification and dead code removal.

With `resource_obf: true`, resource names (IDs in `res/`) are renamed to random strings.

---

## DEX Encryption (`dex_encrypt: true`)

When enabled:
1. The compiled `classes.dex` is AES-CBC encrypted at build time
2. A stub Java loader (`DexLoader.java`) is compiled separately
3. The stub loads the encrypted DEX from assets, decrypts it, and uses `DexClassLoader` to load it at runtime

This means no plaintext DEX is stored in the APK — only the encrypted blob in `assets/`.

### Staged DEX (`dex_staged: true`)

Instead of embedding the DEX (encrypted or not), the app fetches it from the C2 on first run:
1. Stub app starts, checks in with `dex_stage_url`
2. Server delivers the DEX payload once (single-use stage token)
3. App stores it locally, loads it

---

## Trojan Binding (`trojan_bind: true`)

Binds the implant into a donor APK:
1. Operator uploads a donor APK via `/api/delivery/apk-donors`
2. Build system extracts the donor's `classes.dex` and resources
3. Implant's service/receiver is injected into the donor's manifest
4. Both `classes.dex` files are merged (`d8` handles multidex)
5. Result looks like the legitimate donor app with the implant running as a service

---

## Signing

APKs are signed with a generated debug keystore by default. If a custom keystore is configured (`codesign_pfx_path`), it is used instead.

```bash
apksigner sign \
  --ks debug.keystore \
  --ks-key-alias androiddebugkey \
  --ks-pass pass:android \
  --key-pass pass:android \
  output.apk
```

---

## Permissions Strategy

Controlled by `android.perm_strategy`:

| Strategy | Description |
|---|---|
| `aggressive` | Request all permissions at first launch |
| `incremental` | Request permissions lazily as features need them |
| `silent` | Only declare permissions that don't require runtime grants |

`accessibility: true` adds `AccessibilityService` declaration — enables keylogging on Android 11+ without root.
