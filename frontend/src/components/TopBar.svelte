<script>
  import { createEventDispatcher, onMount, onDestroy } from 'svelte'
  import { sessions, wsLiveStatus, authUser, route, adminNotifCount, userNotifCount, liveNotif, impersonating, authToken, chatOpen, chatUnread, theme, activeCampaign } from '../lib/stores.js'
  import { logout, apiJson, api } from '../lib/api.js'

  export let activeTab
  export let isAdmin = false
  export let msfEnabled = false

  const dispatch = createEventDispatcher()
  const baseTabs = ['BUILD', 'SESSIONS', 'OPS', 'BADUSB', 'SUPPLY', 'DOCS', 'API']
  const tabLabels = { BUILD: 'Build', SESSIONS: 'Sessions', OPS: 'Ops', BADUSB: 'BadUSB', SUPPLY: 'Supply', DOCS: 'Docs', API: 'API', EXPLOIT: 'Exploit' }

  $: tabs = (['operator','admin','owner'].includes(userRole) || msfEnabled)
    ? ['BUILD', 'SESSIONS', 'EXPLOIT', 'OPS', 'BADUSB', 'SUPPLY', 'DOCS', 'API']
    : baseTabs

  $: sessionCount = $sessions.filter(s => s.active !== false).length
  $: isLive = $wsLiveStatus === 'connected'
  $: username = $authUser?.username || ''
  $: userRole = $authUser?.role || 'user'
  $: isDashboard = $route.startsWith('#/dashboard')
  $: isSettings = $route === '#/settings'
  $: isAdminPage = $route === '#/admin'

  // ── Campaign switcher ──
  let campOpen = false
  let campList = []
  let campLoading = false

  async function openCampPicker() {
    campOpen = !campOpen
    if (campOpen && campList.length === 0) {
      campLoading = true
      try { campList = await apiJson('/api/campaigns') } catch { campList = [] }
      campLoading = false
    }
  }

  async function selectCampaign(c) {
    campOpen = false
    try {
      await api('/api/campaigns/active', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ campaign_id: c ? c.id : null })
      })
      activeCampaign.set(c ? { ...c, my_role: null } : null)
      // reload campaigns list next open
      campList = []
    } catch {}
  }

  function handleCampClickOutside(e) {
    if (campOpen && !e.target.closest('.camp-switcher')) campOpen = false
  }

  function normalizeNotification(n) {
    const raw = n?.created_at ?? n?.ts ?? 0
    let sec = Number(raw)
    if (!Number.isFinite(sec) || sec <= 0) {
      const parsed = raw ? new Date(raw) : null
      sec = parsed && !Number.isNaN(parsed.getTime()) ? parsed.getTime() / 1000 : 0
    } else if (sec > 1e12) {
      sec = sec / 1000
    }
    return {
      ...n,
      title: n?.title || n?.message || 'Notification',
      body: n?.body || '',
      category: n?.category || 'info',
      created_at: sec,
      read: n?.read === true || n?.read === 1 || n?.read === '1'
    }
  }

  function formatNotificationTime(n) {
    if (!n.created_at) return ''
    const d = new Date(n.created_at * 1000)
    return Number.isNaN(d.getTime()) ? '' : d.toLocaleString()
  }

  let bellOpen = false
  let notifications = []
  let notifLoading = false
  let pollTimer
  let bellPulse = false
  let _prevCount = 0

  $: notifCount = isAdmin ? $adminNotifCount : $userNotifCount
  $: notifEndpoint = isAdmin ? '/api/admin/notifications' : '/api/auth/notifications'
  $: notifCountEndpoint = isAdmin ? '/api/admin/notifications/count' : '/api/auth/notifications/count'

  // Pulse badge when count increases
  $: if (notifCount > _prevCount) {
    _prevCount = notifCount
    bellPulse = true
    setTimeout(() => { bellPulse = false }, 600)
  } else {
    _prevCount = notifCount
  }

  // Inject live user notification into open dropdown
  let _seenLiveId = null
  $: if (!isAdmin && $liveNotif && $liveNotif.id !== _seenLiveId) {
    _seenLiveId = $liveNotif.id
    if (bellOpen) notifications = [normalizeNotification($liveNotif), ...notifications.filter(n => n.id !== $liveNotif.id)]
  }

  function notifIcon(category) {
    if (category === 'session') return '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/></svg>'
    if (category === 'exfil')   return '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>'
    return '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>'
  }

  function goSettings() { window.location.hash = '#/settings'; route.set('#/settings') }
  function goAdmin() { window.location.hash = '#/admin'; route.set('#/admin') }
  function goDashboard() { window.location.hash = '#/dashboard'; route.set('#/dashboard') }

  async function exitImpersonation() {
    if (!sessionStorage.getItem('grevikt_impersonate_user')) return
    try {
      // The server restores the admin's own session cookie from the
      // `impersonated_by` claim inside the impersonated token.
      const res = await api('/api/admin/impersonate/stop', { method: 'POST' })
      if (!res.ok) return
      const data = await res.json()
      authToken.set(data.access_token || null)
    } catch { return }
    sessionStorage.removeItem('grevikt_impersonate_user')
    sessionStorage.removeItem('grevikt_impersonate_id')
    impersonating.set(null)
    window.location.hash = '#/dashboard/admin'
    window.location.reload()
  }

  async function pollNotifCount() {
    try {
      const res = await apiJson(notifCountEndpoint)
      if (isAdmin) adminNotifCount.set(res.unread || 0)
      else userNotifCount.set(res.unread || 0)
    } catch {}
  }

  async function toggleBell() {
    bellOpen = !bellOpen
    if (bellOpen) {
      notifLoading = true
      try {
        const data = await apiJson(notifEndpoint)
        notifications = (Array.isArray(data) ? data : (data.notifications || [])).map(normalizeNotification)
      } catch { notifications = [] }
      notifLoading = false
    }
  }

  async function markRead(id) {
    try {
      await apiJson(`${notifEndpoint}/${id}/read`, { method: 'POST' })
      notifications = notifications.map(n => n.id === id ? { ...n, read: 1 } : n)
      if (isAdmin) adminNotifCount.update(c => Math.max(0, c - 1))
      else userNotifCount.update(c => Math.max(0, c - 1))
    } catch {}
  }

  async function markAllRead() {
    try {
      await apiJson(`${notifEndpoint}/read-all`, { method: 'POST' })
      notifications = notifications.map(n => ({ ...n, read: 1 }))
      if (isAdmin) adminNotifCount.set(0)
      else userNotifCount.set(0)
    } catch {}
  }

  function handleClickOutside(e) {
    if (bellOpen && !e.target.closest('.bell-area')) bellOpen = false
  }

  onMount(() => {
    pollNotifCount()
    pollTimer = setInterval(pollNotifCount, 30000)
    document.addEventListener('click', handleClickOutside)
    document.addEventListener('click', handleCampClickOutside)
  })

  onDestroy(() => {
    if (pollTimer) clearInterval(pollTimer)
    document.removeEventListener('click', handleClickOutside)
    document.removeEventListener('click', handleCampClickOutside)
  })
</script>

<header class="topbar">
  <button class="logo" on:click={goDashboard}>
    <img class="logo-mark" src="/logo.png" alt="" class:logo-invert={!['paper','light'].includes($theme)} />
    <span class="logo-text">GREVIKT</span>
  </button>

  <nav class="nav">
    {#each tabs as tab}
      <button
        id="tour-tab-{tab.toLowerCase()}"
        class="nav-tab"
        class:active={isDashboard && activeTab === tab}
        on:click={() => { if (!isDashboard) goDashboard(); dispatch('navigate', tab) }}
      >
        {tabLabels[tab]}
      </button>
    {/each}
  </nav>

  <!-- Campaign switcher -->
  <div class="camp-switcher">
    <button class="camp-pill" class:camp-active={!!$activeCampaign} on:click|stopPropagation={openCampPicker}>
      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M3 7h18M3 12h18M3 17h18"/></svg>
      <span class="camp-pill-label">{$activeCampaign ? $activeCampaign.name : 'All'}</span>
      <svg width="9" height="9" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="6 9 12 15 18 9"/></svg>
    </button>
    {#if campOpen}
      <div class="camp-dropdown">
        <div class="camp-dd-head">Campaign</div>
        {#if campLoading}
          <div class="camp-dd-empty">Loading…</div>
        {:else}
          <button class="camp-dd-item" class:camp-dd-selected={!$activeCampaign} on:click={() => selectCampaign(null)}>
            <span class="camp-dd-name">All campaigns</span>
            {#if !$activeCampaign}<span class="camp-dd-check">✓</span>{/if}
          </button>
          {#each campList as c (c.id)}
            <button class="camp-dd-item" class:camp-dd-selected={$activeCampaign?.id === c.id}
              on:click={() => selectCampaign(c)}>
              <span class="camp-dd-name">{c.name}</span>
              {#if $activeCampaign?.id === c.id}<span class="camp-dd-check">✓</span>{/if}
            </button>
          {/each}
          {#if campList.length === 0}
            <div class="camp-dd-empty">No campaigns yet</div>
          {/if}
        {/if}
      </div>
    {/if}
  </div>

  <div class="right-area">
    {#if $impersonating}
      <button class="impersonate-exit-btn" on:click={exitImpersonation}>
        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
        END IMPERSONATION
      </button>
    {/if}
    <span class="ws-dot" class:live={isLive}></span>
    <span class="sess-count">{sessionCount} online</span>

    <button class="chat-toggle-btn" on:click={() => chatOpen.update(v => !v)} title="Chat">
      ✉
      {#if $chatUnread > 0}<span class="chat-badge">{$chatUnread > 9 ? '9+' : $chatUnread}</span>{/if}
    </button>

    <div class="bell-area">
      <button class="bell-btn" class:bell-pulse={bellPulse} on:click|stopPropagation={toggleBell}>
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>
        {#if notifCount > 0}
          <span class="bell-badge">{notifCount > 99 ? '99+' : notifCount}</span>
        {/if}
      </button>
      {#if bellOpen}
        <div class="bell-dropdown">
          <div class="bell-header">
            <span>Notifications</span>
            {#if notifications.some(n => !n.read)}
              <button class="bell-mark-all" on:click={markAllRead}>Mark all read</button>
            {/if}
          </div>
          {#if notifLoading}
            <div class="bell-empty">Loading…</div>
          {:else if notifications.length === 0}
            <div class="bell-empty">No notifications</div>
          {:else}
            <div class="bell-list">
              {#each notifications as n}
                <button class="bell-item" class:bell-unread={!n.read}
                  on:click={() => { if (!n.read) markRead(n.id); if (n.link) { window.location.hash = n.link; bellOpen = false } }}>
                  <div class="bell-item-hdr">
                    <span class="bell-cat-icon bell-cat-{n.category || 'info'}">{@html notifIcon(n.category)}</span>
                    <span class="bell-item-title">{n.title}</span>
                  </div>
                  {#if n.body}<div class="bell-item-body">{n.body}</div>{/if}
                  <div class="bell-item-time">{formatNotificationTime(n)}</div>
                </button>
              {/each}
            </div>
          {/if}
        </div>
      {/if}
    </div>

    <div class="user-area">
      <span class="user-name">{username}</span>
      {#if isAdmin}
        <button class="text-link" class:active={isAdminPage} on:click={goAdmin}>Admin</button>
        <span class="sep">/</span>
      {/if}
      <button id="tour-settings" class="text-link" class:active={isSettings} on:click={goSettings}>Settings</button>
      <span class="sep">/</span>
      <button class="text-link" on:click={logout}>Out</button>
    </div>
  </div>
</header>

<style>
  .topbar {
    display: flex;
    align-items: center;
    height: 52px;
    padding: 0 1.25rem;
    background: var(--bg-2);
    border-bottom: 1px solid var(--border);
    gap: 1.2rem;
    flex-shrink: 0;
    position: relative;
    z-index: 10;
  }
  .logo {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    flex-shrink: 0;
    background: none;
    border: none;
    cursor: pointer;
    padding: 0;
  }
  .logo-mark {
    width: 22px;
    height: 22px;
    object-fit: contain;
    opacity: 0.8;
    transition: opacity 0.15s;
    flex-shrink: 0;
  }
  .logo-mark.logo-invert { filter: invert(1); }
  .logo:hover .logo-mark { opacity: 1; }
  .logo-text {
    font-family: var(--mono);
    font-weight: 700;
    font-size: 13px;
    letter-spacing: 0.18em;
    color: var(--text-1);
    transition: color 0.15s;
  }
  .logo:hover .logo-text { color: var(--accent); }
  .nav { display: flex; gap: 0.2rem; flex: 1; }
  .nav-tab {
    position: relative;
    background: none;
    border: none;
    border-bottom: 2px solid transparent;
    color: var(--text-3);
    font-family: -apple-system, 'Segoe UI', system-ui, sans-serif;
    font-size: 13px;
    font-weight: 500;
    padding: 0.4rem 1rem;
    cursor: pointer;
    transition: color 0.15s;
    display: flex;
    align-items: center;
    gap: 0.4rem;
    outline: none;
    box-shadow: none;
    -webkit-tap-highlight-color: transparent;
  }
  .nav-tab:focus, .nav-tab:focus-visible, .nav-tab:active { outline: none; box-shadow: none; }
  .nav-tab:hover { color: var(--text-2); }
  .nav-tab.active { color: var(--text); border-bottom-color: var(--accent); }
  .right-area {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    flex-shrink: 0;
  }
  .ws-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--text-3);
    transition: background 0.3s;
    flex-shrink: 0;
  }
  .ws-dot.live { background: var(--green); }
  .sess-count {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--text-2);
  }
  .user-area {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    margin-left: 0.5rem;
    padding-left: 0.8rem;
    border-left: 1px solid var(--border);
  }
  .user-name {
    font-family: -apple-system, 'Segoe UI', system-ui, sans-serif;
    font-size: 13px;
    color: var(--text-2);
  }
  .text-link {
    background: none;
    border: none;
    color: var(--text-3);
    font-family: -apple-system, 'Segoe UI', system-ui, sans-serif;
    font-size: 13px;
    cursor: pointer;
    padding: 0;
    transition: color 0.12s;
  }
  .text-link:hover { color: var(--text); }
  .text-link.active { color: var(--accent); }
  .sep {
    color: var(--text-3);
    font-size: 13px;
    user-select: none;
  }
  .bell-area { position: relative; }
  .bell-btn {
    position: relative;
    background: none; border: none; color: var(--text-3);
    cursor: pointer; padding: 4px; display: flex; align-items: center;
    transition: color 0.12s;
  }
  .bell-btn:hover { color: var(--text); }
  .bell-badge {
    position: absolute; top: -2px; right: -4px;
    background: var(--accent); color: #fff;
    font-size: 9px; font-weight: 700; font-family: var(--mono);
    min-width: 14px; height: 14px; border-radius: 7px;
    display: flex; align-items: center; justify-content: center;
    padding: 0 3px; line-height: 1;
  }
  .bell-dropdown {
    position: absolute; top: 100%; right: 0; margin-top: 8px;
    width: 340px; max-height: 420px;
    background: var(--bg-2); border: 1px solid var(--border);
    border-radius: 6px; box-shadow: 0 8px 24px rgba(0,0,0,0.3);
    z-index: 100; display: flex; flex-direction: column;
    overflow: hidden;
  }
  .bell-header {
    display: flex; justify-content: space-between; align-items: center;
    padding: 10px 12px; border-bottom: 1px solid var(--border);
    font-size: 12px; font-weight: 600; color: var(--text-2);
  }
  .bell-mark-all {
    background: none; border: none; color: var(--accent);
    font-size: 11px; cursor: pointer; padding: 0;
  }
  .bell-mark-all:hover { text-decoration: underline; }
  .bell-list { overflow-y: auto; max-height: 360px; }
  .bell-btn.bell-pulse { animation: bell-pop 0.5s ease; }
  @keyframes bell-pop {
    0%   { transform: scale(1); }
    30%  { transform: scale(1.28); }
    60%  { transform: scale(0.92); }
    100% { transform: scale(1); }
  }
  .bell-item {
    display: block; width: 100%; text-align: left;
    padding: 10px 12px; border: none; border-bottom: 1px solid var(--border);
    background: transparent; cursor: pointer; transition: background 0.1s;
  }
  .bell-item:hover { background: rgba(255,255,255,0.03); }
  .bell-unread { border-left: 3px solid var(--accent); }
  .bell-item-hdr {
    display: flex; align-items: center; gap: 6px; margin-bottom: 2px;
  }
  .bell-cat-icon {
    display: flex; align-items: center; flex-shrink: 0; opacity: 0.7;
  }
  .bell-cat-session { color: #60a5fa; }
  .bell-cat-exfil   { color: #34d399; }
  .bell-cat-info, .bell-cat-admin { color: var(--text-3); }
  .bell-item-title {
    font-size: 12px; font-weight: 600; color: var(--text);
  }
  .bell-item-body {
    font-size: 11px; color: var(--text-3); margin-bottom: 2px;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .bell-item-time {
    font-size: 10px; color: var(--text-3); font-family: var(--mono);
  }
  .bell-empty {
    padding: 24px 12px; text-align: center;
    font-size: 12px; color: var(--text-3);
  }
  .impersonate-exit-btn {
    display: flex;
    align-items: center;
    gap: 5px;
    padding: 4px 10px;
    font-family: var(--mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
    background: rgba(251, 191, 36, 0.12);
    border: 1px solid rgba(251, 191, 36, 0.4);
    color: #fbbf24;
    border-radius: 4px;
    cursor: pointer;
    transition: background 0.15s, border-color 0.15s;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .impersonate-exit-btn:hover {
    background: rgba(251, 191, 36, 0.22);
    border-color: rgba(251, 191, 36, 0.7);
  }
  /* Campaign switcher */
  .camp-switcher { position: relative; flex-shrink: 0; }
  .camp-pill {
    display: flex; align-items: center; gap: 5px;
    background: var(--bg-3, rgba(255,255,255,0.04));
    border: 1px solid var(--border);
    border-radius: 5px;
    color: var(--text-3);
    font-family: var(--mono);
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.03em;
    padding: 4px 9px;
    cursor: pointer;
    transition: color 0.12s, border-color 0.12s;
    white-space: nowrap;
    max-width: 160px;
  }
  .camp-pill:hover { color: var(--text-2); border-color: var(--text-3); }
  .camp-pill.camp-active { color: var(--accent); border-color: var(--accent); }
  .camp-pill-label {
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 110px;
  }
  .camp-dropdown {
    position: absolute; top: calc(100% + 6px); left: 0;
    min-width: 200px; max-width: 280px;
    background: var(--bg-2); border: 1px solid var(--border);
    border-radius: 6px; box-shadow: 0 8px 24px rgba(0,0,0,0.3);
    z-index: 100; overflow: hidden;
  }
  .camp-dd-head {
    font-family: var(--mono); font-size: 10px; font-weight: 700;
    letter-spacing: 0.12em; text-transform: uppercase;
    color: var(--text-3); padding: 8px 12px 6px;
    border-bottom: 1px solid var(--border);
  }
  .camp-dd-item {
    display: flex; align-items: center; justify-content: space-between;
    width: 100%; text-align: left; padding: 8px 12px;
    border: none; border-bottom: 1px solid var(--border);
    background: transparent; cursor: pointer; transition: background 0.1s;
  }
  .camp-dd-item:last-child { border-bottom: none; }
  .camp-dd-item:hover { background: rgba(255,255,255,0.04); }
  .camp-dd-selected { background: var(--accent-dim, rgba(91,142,240,0.08)); }
  .camp-dd-name {
    font-size: 12px; color: var(--text-2);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .camp-dd-check {
    font-size: 11px; color: var(--accent); flex-shrink: 0; margin-left: 8px;
  }
  .camp-dd-empty {
    padding: 12px; text-align: center;
    font-size: 12px; color: var(--text-3);
  }

  .chat-toggle-btn {
    position: relative;
    background: none; border: 1px solid var(--border); color: var(--text-3);
    border-radius: 4px; padding: 4px 8px; cursor: pointer; font-size: 0.85rem;
    flex-shrink: 0;
  }
  .chat-toggle-btn:hover { color: var(--text-1); border-color: var(--text-3) }
  .chat-badge {
    position: absolute; top: -5px; right: -5px;
    background: var(--accent); color: #fff;
    border-radius: 8px; font-size: 0.58rem; padding: 0 4px; min-width: 14px;
    text-align: center; line-height: 1.5; pointer-events: none;
  }
</style>
