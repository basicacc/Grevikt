---
tags: [grevikt, android, templates, java]
---

# Android Templates

All Android templates live in `templates/android/`. The build system is in [[android-build]].

---

## Top-Level Java Templates

These are rendered by `android_compiler.py` into a temporary Gradle project and compiled with the Android SDK.

| Template | Output Class | Purpose |
|---|---|---|
| `MainActivity.java.j2` | `MainActivity` | App entry point; requests permissions, starts `C2Service` |
| `C2Service.java.j2` | `C2Service` | Foreground service that runs the main C2 loop |
| `BootReceiver.java.j2` | `BootReceiver` | `BOOT_COMPLETED` receiver — restarts service after reboot |
| `DormantReceiver.java.j2` | `DormantReceiver` | Alarm-based wake receiver for periodic check-ins |
| `WatchdogService.java.j2` | `WatchdogService` | Foreground service that monitors and restarts `C2Service` |
| `WatchdogJob.java.j2` | `WatchdogJob` | `JobService` variant of watchdog (battery-optimised) |
| `WatchdogReceiver.java.j2` | `WatchdogReceiver` | Receives watchdog restart broadcasts |
| `ImplantAdminReceiver.java.j2` | `ImplantAdminReceiver` | `DeviceAdminReceiver` for device admin privileges |
| `BootstrapProvider.java.j2` | `BootstrapProvider` | `ContentProvider` used as an early-boot initialiser |
| `AndroidManifest.xml.j2` | `AndroidManifest.xml` | Package manifest — declares all components, permissions, capabilities |
| `PermissionRequestActivity.java.j2` | `PermissionRequestActivity` | Runtime permission request UI |
| `PermissionScheduler.java.j2` | `PermissionScheduler` | Schedules incremental permission requests to avoid suspicion |
| `OverlayActivity.java.j2` | `OverlayActivity` | Transparent overlay for phishing credential capture |
| `NativeBridge.java.j2` | `NativeBridge` | JNI bridge to native C modules (if native capabilities selected) |
| `ScreenCaptureActivity.java.j2` | `ScreenCaptureActivity` | Launches `MediaProjection` for screen capture |
| `ScreenRecordActivity.java.j2` | `ScreenRecordActivity` | Launches screen recording session |
| `BatteryBypass.java.j2` | `BatteryBypass` | Requests battery optimisation exclusion |
| `A11yPromptActivity.java.j2` | `A11yPromptActivity` | Lures user to enable Accessibility Service |
| `CmdDispatch.java.j2` | `CmdDispatch` | Dispatches incoming commands to module handlers |
| `DexDropper.java.j2` | `DexDropper` | Drops and loads a secondary DEX file at runtime |
| `DexLoader.java.j2` | `DexLoader` | Loads DEX from file path using `DexClassLoader` |

---

## Exfil Transport Templates

| Template | Transport |
|---|---|
| `Exfil.java.j2` | Base exfil class with SEAL encryption |
| `ExfilHttp.java.j2` | HTTP/HTTPS polling transport |
| `ExfilWs.java.j2` | WebSocket transport |
| `ExfilDiscord.java.j2` | Discord bot token relay |
| `ExfilTelegram.java.j2` | Telegram bot relay |
| `ShellHttp.java.j2` | Shell command dispatch over HTTP |
| `Shell.java.j2` | Local shell execution helper |

---

## Module Templates (`android/modules/`)

### Java Modules

| Template | Purpose |
|---|---|
| `AccountStealer.java.j2` | Harvests accounts via `AccountManager` |
| `AmbientAudio.java.j2` | Continuous background microphone capture |
| `AntiAnalysis.java.j2` | Emulator/debugger detection; delays or exits in analysis environments |
| `AppInventory.java.j2` | Enumerates installed packages |
| `AppManager.java.j2` | Silent app install/uninstall via device admin |
| `AudioActivity.java.j2` | Activity wrapper for microphone permission |
| `AudioModule.java.j2` | Triggered audio recording |
| `CallRecordReceiver.java.j2` | Hooks `PhoneStateListener` to record calls |
| `CameraActivity.java.j2` | Activity wrapper for camera permission |
| `CameraModule.java.j2` | Silent photo capture (front + rear) |
| `CameraVideoModule.java.j2` | Silent video recording |
| `DormantMode.java.j2` | Puts implant into sleep until trigger condition met |
| `DualSim.java.j2` | Reads dual-SIM info and carrier data |
| `FileExfilModule.java.j2` | Targeted file upload (paths from config or command) |
| `IconHider.java.j2` | Hides launcher icon via `PackageManager` |
| `ImplantAccessibilityService.java.j2` | Accessibility service for keylogging and UI scraping |
| `KeyloggerModule.java.j2` | Keystroke capture via `AccessibilityEvent` |
| `LocationModule.java.j2` | GPS + network location polling |
| `MediaExfil.java.j2` | Uploads photos/videos from `MediaStore` |
| `MessengerScraper.java.j2` | Reads SMS, notifications, and clipboard |
| `NotificationInterceptor.java.j2` | `NotificationListenerService` — reads all incoming notifications |
| `OverlayManager.java.j2` | Manages phishing overlay lifecycle |
| `PackageReceiver.java.j2` | Listens for app installs/uninstalls |
| `ReconModule.java.j2` | System info: IMEI, carrier, contacts count, call log |
| `RuntimeModuleLoader.java.j2` | Loads additional capability DEX files at runtime |
| `ScreenRecorder.java.j2` | Continuous screen recording via `MediaProjection` |
| `ScreenStreamModule.java.j2` | Low-latency screen streaming |
| `SelfdestructModule.java.j2` | Wipes app data and uninstalls if triggered |
| `ShellModule.java.j2` | Interactive remote shell |
| `SmsModule.java.j2` | Reads full SMS inbox |
| `SmsReceiver.java.j2` | Intercepts incoming SMS |

### Native C Modules (`android/modules/*.c.j2 + *.h.j2`)

These compile to a `.so` loaded via `NativeBridge`:

| Template | Purpose |
|---|---|
| `mod_clipboard.c/h.j2` | Clipboard monitor via JNI |
| `mod_credentials.c/h.j2` | Native credential harvesting |
| `mod_encrypt.c/h.j2` | On-device file encryption |
| `mod_evasion.c/h.j2` | Native anti-analysis (ptrace checks, timing) |
| `mod_file_exfil.c/h.j2` | Native file upload helper |
| `mod_keylogger.c/h.j2` | Native keylogger supplement |
| `mod_miner.c/h.j2` | RandomX CPU miner |
| `mod_persistence.c/h.j2` | Native persistence helpers |
| `mod_process_inject.c/h.j2` | Process injection for Android |
| `mod_recon.c/h.j2` | Native system enumeration |
| `mod_screenshot.c/h.j2` | Native screenshot via framebuffer |
| `mod_selfdestruct.c/h.j2` | Native self-destruct |
| `mod_shell.c/h.j2` | Native shell execution |
| `mod_watchdog.c/h.j2` | Native watchdog process |

---

## Resource Files (`android/res/`, `android/covers/`)

- `android/res/` — Android XML resources (layouts, strings, drawables) for the generated app
- `android/covers/` — App icon sets for disguise (replaceable per build config)

---

## Template Context Variables

Key variables passed to all Android templates:

| Variable | Type | Notes |
|---|---|---|
| `config` | dict | Full build config |
| `pkg` | str | Java package name (e.g. `com.android.update`) |
| `capabilities` | list | Enabled module list |
| `c2_host` | str | C2 hostname |
| `c2_port` | int | C2 port |
| `transport` | str | `http` / `ws` / `telegram` / `discord` |
| `seal_pubkey_der` | str | Base64 of DER-encoded RSA public key for SEAL |
| `kill_date` | int | Unix timestamp or 0 |
| `disguise` | dict | App name, icon, description overrides |

---

## See Also

- [[android-build]] — full build orchestration (Gradle, APK signing, AAB)
- [[modules]] — Windows/Linux module reference
- [[overview]] — build pipeline overview
