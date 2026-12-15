# Telegram Relay

The Telegram relay sends session events to a Telegram chat — new sessions, collected data, and alerts.

---

## Setup

1. Go to **Settings → TELEGRAM RELAY**
2. Enable the relay toggle
3. Enter your **Telegram Chat ID**:
   - Start a chat with `@userinfobot` on Telegram to get your chat ID
   - Or use a group chat ID for team notifications (add the bot to the group first)
4. Click **Save**

The relay uses the backend's built-in Telegram bot — no separate bot token setup is required on your side.

---

## What gets relayed

- New session check-ins
- Screenshot and webcam capture notifications
- Credential dump notifications
- File exfil notifications
- Audio recording notifications

---

## Notes

- The relay routes through the Grevikt backend, not directly from the implant
- Disable at any time from Settings without affecting active sessions
- For team setups, use a group chat ID so all operators see the same notifications
