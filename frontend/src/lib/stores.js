import { writable, derived } from 'svelte/store'

export const sessions     = writable([])
export const liveEvents   = writable([])
export const wsLiveStatus = writable('disconnected')
export const lightbox     = writable(null)
function _persistedBuild() {
  try { const v = localStorage.getItem('grevikt_last_build'); return v ? JSON.parse(v) : null } catch { return null }
}
export const lastBuild = writable(_persistedBuild())
lastBuild.subscribe(v => { try { if (v) localStorage.setItem('grevikt_last_build', JSON.stringify(v)); else localStorage.removeItem('grevikt_last_build') } catch {} })
export const shellReadyId = writable(null)
export const desktopReadyId = writable(null)
export const msfTunnelEvent = writable(null)

export const onlineOperators = writable([])
export const sessionAlert = writable(null)

// Never read from disk: the JWT arrives in the login response and lives only in
// memory, because WebSocket URLs need it as ?token=. A reload re-derives it from
// the HttpOnly cookie via fetchMe()/refresh.
export const authToken = writable(null)
export const authUser  = writable(null)
export const route     = writable(window.location.hash || '#/login')

export const impersonating = writable(null)
export const announcements = writable([])
export const adminNotifCount = writable(0)
export const userNotifCount  = writable(0)
export const liveNotif       = writable(null)
export const theme           = writable(localStorage.getItem('grevikt_theme') || 'obsidian')

export const chatOpen   = writable(false)
export const chatUnread = writable(0)

export const msfEnabledStore = writable(false)

// Active campaign — null means "all" (no filter)
export const activeCampaign = writable(null) // { id, name, description, my_role } | null

// Derived view: sessions filtered by active campaign (all when no campaign set)
// Unassigned sessions (campaign_id = null) are always visible
export const visibleSessions = derived(
  [sessions, activeCampaign],
  ([$sessions, $activeCampaign]) => {
    if (!$activeCampaign) return $sessions
    return $sessions.filter(s => !s.campaign_id || s.campaign_id === $activeCampaign.id)
  }
)

