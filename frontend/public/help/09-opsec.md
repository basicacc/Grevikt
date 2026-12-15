# OpSec

Operational security practices for running Grevikt engagements.

---

## Infrastructure

**Always use a Gate.** Never point implants at the Grevikt backend directly. The Gate is your burn layer — if it gets flagged, you replace it without rebuilding anything. The backend stays clean.

**Use multiple Gates.** One Gate per engagement or target group. Compromise of one Gate's address does not affect others.

**Use dedicated VPS per engagement.** Don't reuse infrastructure across unrelated operations. A burned IP from one engagement shouldn't affect another.

**Use a domain, not a raw IP.** Domains are easier to rotate (update DNS) than implant configs. A bare IP in an implant is harder to update if it changes. Use PATCH to update the gate address if needed.

**Rotate Gates if burned.** If a Gate IP is sinkholed, blocked, or burned:
1. Deploy a new Gate on fresh infrastructure
2. PATCH running sessions to the new gate address
3. Rebuild future implants with the new address

---

## Implant configuration

**Always set a kill date.** Orphaned implants that check in months after an operation are a liability. Set a kill date a few days past the end of your planned operation.

**Use realistic sleep intervals.** A 500ms beacon is extremely noisy and will show up immediately in network monitoring. For long-term persistence: 60,000–300,000ms (1–5 minutes). For interactive sessions: 5,000–10,000ms. Always use at least 10% jitter.

**Enable offline buffer carefully.** Buffering exfil to disk is useful but means sensitive data sits on the target's disk. Set a reasonable max size and ensure self-destruct clears it.

**Don't add unnecessary modules.** Each module adds binary size, permissions requests, and detection surface. Only compile in what you need for the specific operation.

**Use obfuscation appropriate to the target.** Against enterprise EDR: enable PE Crypter (Hell's Gate or Zig loader), API Hashing, LLVM obfuscation. Against basic AV: PE Crypter Basic loader may be sufficient. Against no AV: obfuscation optional.

---

## Delivery

**Never reuse lure URLs.** Each build gets a unique lure token. If a URL is shared in a phishing report or sandboxed, that token is traceable to the build. Delete the build to revoke the token.

**Use the staged dropper option.** With PE Crypter staged mode, nothing meaningful lands on disk — the tiny stub downloads the payload in memory at runtime. The file submitted to sandboxes contains no implant code.

**Use short-lived paste hosting.** paste.rs and litterbox links expire. After delivery, the payload URL becomes dead, limiting post-delivery analysis.

---

## Session management

**Lock sessions during active work.** If multiple operators are online, lock the session before tasking it to prevent conflicting commands.

**Use the command queue for offline sessions.** Don't wait for a session to come online — queue commands and they execute on next check-in.

**Minimise dwell.** Collect what you need, then reduce the beacon rate or go dormant. Active high-frequency beaconing over long periods increases detection probability.

---

## Cleanup

**Use antiforensics before exiting.** The antiforensics module cleans command history, logs, prefetch, and other artifacts. Run it before self-destruct.

**Self-destruct, don't just exit.** A self-destruct removes the binary, persistence mechanisms, and cleans traces. A simple exit leaves the binary and persistence in place.

**Clean up Gates.** After an operation, terminate and delete Gate servers. Don't leave running services on VPS that you're no longer billing for or actively monitoring.

---

## Account security

**Enable 2FA.** Set it up in Settings → TWO-FACTOR AUTHENTICATION. Use a TOTP app (Aegis, Google Authenticator). Save the backup codes in a secure location.

**Use scoped API keys.** If you're using the API for automation, create keys with only the scopes needed. Don't use full-access keys in scripts.

**Don't share operator accounts.** Each operator should have their own account. Shared accounts make audit logs useless and prevent proper session locking.
