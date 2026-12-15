# Relays

Relays push real-time session notifications to Discord or Telegram — new check-ins, collected data, and alerts. Useful when you don't have the UI open but want instant awareness.

Relays route through the Grevikt backend — implants never contact Discord or Telegram directly.

---

## Discord

### Setup

1. Go to **Settings → DISCORD RELAY** — click the **Add bot to your Discord server** link and authorize it for your server
2. Enable the relay toggle
3. Configure:

| Field | How to get it | Required |
|-------|--------------|----------|
| **Server ID** | Right-click your server icon → **Copy Server ID** (requires Developer Mode: User Settings → Advanced). Leave empty to use the default Grevikt server. | Optional |
| **Your User ID** | Right-click your username → **Copy User ID** | Optional |
| **Category ID** | Right-click an existing category → **Copy ID** — if empty, the bot creates one | Optional |

4. Click **Save**

![Screenshot: Discord relay settings panel](img/settings-relay-discord.png)

The bot creates a separate sub-category per session with channels for screenshots, text data, and files. Each operator uses their own server — data never mixes between accounts.

### What gets relayed

| Event | What you see |
|-------|-------------|
| New session check-in | Embed with implant name, OS, user, hostname |
| Screenshot / webcam capture | Image attachment inline |
| Keystroke log | Summary with active window context |
| Credential dump | Text embed with count and types found |
| File exfil | Notification with filename and size |
| Audio recording | Notification with duration |
| Session disconnect | Status embed |

---

## Telegram

### Setup

1. Go to **Settings → TELEGRAM RELAY**
2. The settings panel shows a link to the Grevikt bot — click it or search the bot name on Telegram
3. Send `/start` — the bot replies with your Chat ID if it doesn't recognise you yet
4. Copy the Chat ID and paste it into the **Chat ID** field
5. Enable the toggle and click **Save**

For team setups, create a Telegram group, add the bot to it, then use the group's chat ID — everyone in the group gets every notification.

![Screenshot: Telegram relay settings panel](img/settings-relay-telegram.png)

### What gets relayed

Same events as Discord — new sessions, screenshots, credentials, file exfil, audio, and disconnects — as formatted Telegram messages. Images are sent as photo attachments.

---

## Choosing between Discord and Telegram

| | Discord | Telegram |
|-|---------|----------|
| Per-session channels | Yes — auto-created | No — single chat |
| Image attachments | Yes | Yes |
| Team notifications | @mention one member | Group chat |
| Setup complexity | Need Developer Mode + Category | Just Chat ID |
| Mobile push | Discord app | Telegram app |

You can enable both simultaneously — every event is forwarded to both.

---

## Notes

- Disabling a relay in Settings takes effect immediately — no sessions are affected
- The relay only forwards to one Discord category / one Telegram chat per account; use separate accounts for per-operator routing
- Relay configuration is per-account — each operator has their own webhook settings
