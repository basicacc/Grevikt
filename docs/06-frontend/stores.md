---
tags: [grevikt, frontend, svelte]
---

# Svelte Stores

`frontend/src/lib/stores.js`

All global reactive state lives here.

---

## Authentication

```javascript
export const authToken = writable(localStorage.getItem('grevikt_token') || null)
export const authUser  = writable(null)
export const impersonating = writable(null)
```

- `authToken` — JWT access token, persisted to `localStorage`
- `authUser` — current user object from `/api/auth/me`
- `impersonating` — when admin uses impersonate, stores the target user; API calls use impersonation token

---

## Sessions

```javascript
export const sessions     = writable([])
export const visibleSessions = derived(
  [sessions, activeCampaign],
  ([$sessions, $activeCampaign]) => {
    if (!$activeCampaign) return $sessions
    return $sessions.filter(s => !s.campaign_id || s.campaign_id === $activeCampaign.id)
  }
)
```

`sessions` is populated by `GET /api/sessions` on load and updated in real-time from the live WebSocket:
- `session_new` event → push to array
- `session_close` event → remove by ID
- `session_update` event → merge fields

`visibleSessions` is what the UI renders. Non-campaign sessions (`campaign_id = null`) are always shown.

---

## Live WebSocket

```javascript
export const liveEvents   = writable([])
export const wsLiveStatus = writable('disconnected')
```

`liveEvents` stores recent events received from `/ws/live`. Used for the notification feed and live updates.

`wsLiveStatus` drives the connection indicator in the nav bar.

---

## Campaigns

```javascript
export const activeCampaign = writable(null)
// null = show all sessions
// {id, name, description, my_role} = filter to this campaign
```

Persisted to `sessionStorage` (resets on tab close). Set via the campaign picker in the nav bar.

---

## Notifications

```javascript
export const adminNotifCount = writable(0)
export const userNotifCount  = writable(0)
export const liveNotif       = writable(null)
export const announcements   = writable([])
```

- `adminNotifCount` / `userNotifCount` — badge counts on the notification bell
- `liveNotif` — a single notification object that auto-dismisses (toast popup)
- `announcements` — system-wide announcements from admin

---

## UI State

```javascript
export const theme    = writable(localStorage.getItem('grevikt_theme') || 'obsidian')
export const lightbox = writable(null)
export const route    = writable(window.location.hash || '#/login')
```

- `theme` — color theme name, persisted to `localStorage`
- `lightbox` — image shown in fullscreen overlay (`{src, alt}` or null)
- `route` — current page hash

---

## Build

```javascript
export const lastBuild = writable(_persistedBuild())
```

Saves the last submitted build config to `localStorage` as `grevikt_last_build`. Pre-fills the build form on next visit.

---

## Real-time Session Events

```javascript
export const shellReadyId    = writable(null)
export const desktopReadyId  = writable(null)
export const msfTunnelEvent  = writable(null)
```

- `shellReadyId` — set when a shell WebSocket connection is ready for a session; triggers auto-open of terminal
- `desktopReadyId` — same for desktop (screen share/shadow)
- `msfTunnelEvent` — MSF tunnel status updates

---

## Chat

```javascript
export const chatOpen   = writable(false)
export const chatUnread = writable(0)
```

`chatOpen` toggles the chat panel. `chatUnread` drives the badge count on the chat button.

---

## Operators

```javascript
export const onlineOperators = writable([])
export const sessionAlert    = writable(null)
```

- `onlineOperators` — list of currently connected operator users (from `online_operators` WS event)
- `sessionAlert` — banner warning for suspicious session activity

---

## How Stores Are Used

Stores are imported directly in Svelte components:

```svelte
<script>
  import { sessions, activeCampaign, visibleSessions } from '../lib/stores.js'

  // Reactive: re-renders whenever sessions changes
  $: count = $visibleSessions.length
</script>

<p>{count} sessions visible</p>
```

The `$` prefix auto-subscribes and auto-unsubscribes.
