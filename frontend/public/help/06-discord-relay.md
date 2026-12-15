# Discord Relay

The Discord relay sends real-time session events to a Discord channel — new check-ins, collected data notifications, and alerts. Useful for staying notified without having the UI open.

---

## Setup

1. Go to **Settings → DISCORD RELAY**
2. Enable the relay toggle
3. Configure:
   - **Category ID**: Discord category ID where the bot will create per-session channels (right-click a category in Discord → Copy ID, requires Developer Mode enabled in Discord settings)
   - **Member ID**: Your Discord user ID for @mention notifications on high-priority events (right-click your username → Copy ID)
4. Click **Save**

The relay uses the backend's built-in Discord bot — no separate bot token setup is required.

---

## What gets relayed

- New session check-ins
- Screenshots and webcam captures (image attachments)
- Keystroke log summaries
- Credential dumps
- File exfil notifications
- Audio recording notifications

---

## Notes

- The relay routes through the Grevikt backend, not directly from the implant
- Disable the relay at any time from Settings without affecting active sessions
- Per-session Discord channels are created automatically under the configured category when a new session appears
