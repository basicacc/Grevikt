# Chat

Grevikt has a built-in chat system for operator communication. It's accessible from any page via the **✉** button in the top bar. Click it to open the floating sidebar on the right; click it again (or the × inside) to close.

---

## Room types

| Type | What it is |
|------|-----------|
| **Direct** | 1:1 private message with another user |
| **Group** | Named channel with multiple members |
| **Support** | A ticket opened by a user. Visible to all support, operator, admin, and owner roles. |

---

## Starting a conversation

Use the buttons in the chat header:

- **DM** — enter a username and press Enter or click Open. If a DM with that user already exists, it reopens the existing room rather than creating a duplicate.
- **GRP** — enter a group name and optionally a comma-separated list of usernames to add as initial members. You can add more members later.
- **SUP** — opens a support ticket. Enter an optional subject. The ticket immediately becomes visible to all support and operator roles.

---

## Sending messages

Select a room from the left panel. Type in the compose box at the bottom.

- **Enter** — send
- **Shift+Enter** — newline within the message
- **📎 button** — attach a file or image. Images are displayed inline in the thread; other files appear as download chips.

Multiple files can be attached to a single message.

---

## Message actions

Hover over any message to reveal action buttons:

| Button | What it does |
|--------|-------------|
| **☺** | Open the emoji picker to add a reaction |
| **✎** | Edit your own message in-place. Press Enter to save, Esc to cancel. |
| **✕** | Delete the message. Deleted messages show as `[deleted]` (the placeholder is preserved so thread continuity is maintained). Admins can delete any message; others can only delete their own. |

---

## Reactions

Click any emoji in the picker to add your reaction to a message. Click an existing reaction chip to toggle it on or off. The count on each chip shows how many users reacted with that emoji. Your own reactions are highlighted in blue.

---

## File attachments

Images display inline with a click-to-open link. Any other file type appears as a labelled download chip. Files are stored on the server — they persist across sessions.

---

## Support tickets

When a user opens a support ticket (**SUP**), it appears in the **SUPPORT** section of the room list for all operator, support, admin, and owner roles. They can reply directly in the ticket room. The user who opened it sees replies in real time.

Support ticket rooms are never private — any operator or above can always see and reply to any open ticket.

---

## Real-time delivery

All messages, reactions, edits, and deletions are delivered in real time over the existing WebSocket connection. No polling or refresh needed. Unread message counts appear on the ✉ button badge and per-room in the sidebar.

When you open a room its unread count resets immediately.

---

## Group member management

Expand a group room's header and click 👥 to reveal the **Add member** field. Enter a username and press Enter to add them to the group. Added members immediately see the room in their sidebar.
