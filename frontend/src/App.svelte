<script>
  import { onMount, onDestroy } from 'svelte'
  import { sessions, liveEvents, wsLiveStatus, lightbox, shellReadyId, desktopReadyId,
           authToken, authUser, route, onlineOperators, sessionAlert, impersonating,
           announcements, adminNotifCount, userNotifCount, liveNotif, theme,
           msfTunnelEvent, msfEnabledStore, activeCampaign } from './lib/stores.js'
  import { fetchMe, api, logout, clearLegacyTokenStorage } from './lib/api.js'
  import { tagColor, fmtTs, formatBytes } from './lib/utils.js'
  import TopBar from './components/TopBar.svelte'
  import BuildPage from './pages/BuildPage.svelte'
  import C2Page from './pages/C2Page.svelte'
  import BadUSBPage from './pages/BadUSBPage.svelte'
  import SupplyChainPage from './pages/SupplyChainPage.svelte'
  import LoginPage from './pages/LoginPage.svelte'
  import SettingsPage from './pages/SettingsPage.svelte'
  import AdminPage from './pages/AdminPage.svelte'
  import OpsPage from './pages/OpsPage.svelte'
  import HelpPage from './pages/HelpPage.svelte'
  import ApiDocsPage from './pages/ApiDocsPage.svelte'
  import ExploitPage from './pages/ExploitPage.svelte'
  import OnboardingTour from './components/OnboardingTour.svelte'
  import ChatSidebar from './components/ChatSidebar.svelte'

  let showOnboarding = false
  let meData = null
  let chatSidebarRef
  let activeTab = 'BUILD'
  let wsLive = null
  let wsReconnectTimer = null
  let authed = false
  let isAdmin = false
  let authChecked = false
  $: msfEnabled = $msfEnabledStore

  // Email special flows
  let emailRequiredModal = false
  let emailSetAddr = ''
  let emailSetPassword = ''
  let emailSetLoading = false
  let emailSetMsg = ''
  let emailSetDone = false

  async function submitEmailSet() {
    if (!emailSetAddr.trim() || !emailSetAddr.includes('@')) return
    if (!emailSetPassword) { emailSetMsg = 'Password required'; return }
    emailSetLoading = true; emailSetMsg = ''
    try {
      const r = await api('/api/auth/email/set', {
        method: 'POST',
        body: JSON.stringify({ email: emailSetAddr.trim(), password: emailSetPassword }),
        headers: { 'Content-Type': 'application/json' },
      })
      const d = await r.json()
      if (!r.ok) { emailSetMsg = d.error || 'Failed'; emailSetLoading = false; return }
      emailSetDone = true
      emailSetPassword = ''
      emailSetMsg = d.msg || 'Verification email sent — click the link in your inbox.'
    } catch { emailSetMsg = 'Network error' }
    emailSetLoading = false
  }

  function syncHash() {
    const h = window.location.hash || '#/login'
route.set(h)
    if (h.startsWith('#/dashboard')) {
      let tab = h.replace('#/dashboard/', '').replace('#/dashboard', '').toUpperCase()
      if (tab === 'C2') tab = 'SESSIONS'
      // ADMIN used to be sent here by the older top bar; keep it working by
      // moving to the route the admin page actually listens on.
      if (tab === 'ADMIN') { window.location.hash = '#/admin'; return }
      if (['BUILD', 'SESSIONS', 'OPS', 'BADUSB', 'SUPPLY', 'DOCS', 'API', 'EXPLOIT'].includes(tab)) activeTab = tab
    }
  }

  function navigate(tab) {
activeTab = tab
    const slug = tab === 'SESSIONS' ? 'c2' : tab.toLowerCase()
    const h = `#/dashboard/${slug}`
    window.location.hash = h
    route.set(h)
  }

  function connectLiveWs() {
    if (wsLive) return
    const token = $authToken
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    const url = token
      ? `${proto}://${location.host}/ws/live?token=${encodeURIComponent(token)}`
      : `${proto}://${location.host}/ws/live`
    wsLive = new WebSocket(url)
    wsLive.onopen    = () => { wsLiveStatus.set('connected'); loadExistingSessions() }
    wsLive.onmessage = (e) => { try { handleLiveEvent(JSON.parse(e.data)) } catch {} }
    wsLive.onclose   = () => {
      wsLive = null
      wsLiveStatus.set('disconnected')
      if (authed) wsReconnectTimer = setTimeout(connectLiveWs, 3000)
    }
    wsLive.onerror = () => wsLive?.close()
  }

  function handleLiveEvent(ev) {
    if (ev.type === 'session_new') {
      sessions.update(arr => {
        const existing = arr.find(s => s.id === ev.id)
        if (existing) return arr.map(s => s.id === ev.id ? { ...s, active: true } : s)
        return [...arr, { id: ev.id, addr: ev.addr, connected_at: ev.ts, via: ev.via || 'shell', os: ev.os || '', active: true, campaign_id: ev.campaign_id || null }]
      })
    } else if (ev.type === 'shell_ready') {
      shellReadyId.set(ev.id)
      setTimeout(() => shellReadyId.set(null), 200)
    } else if (ev.type === 'desktop_ready') {
      desktopReadyId.set(ev.id)
      setTimeout(() => desktopReadyId.set(null), 500)
    } else if (ev.type === 'session_closed') {
      sessions.update(arr => arr.map(s => s.id === ev.id ? { ...s, active: false } : s))
    } else if (ev.type === 'operators_online') {
      onlineOperators.set(ev.operators || [])
    } else if (ev.type === 'operator_join') {
      onlineOperators.update(arr => {
        if (arr.find(o => o.id === ev.id)) return arr
        return [...arr, { id: ev.id, username: ev.username }]
      })
    } else if (ev.type === 'operator_leave') {
      if (ev.operators) onlineOperators.set(ev.operators)
      else onlineOperators.update(arr => arr.filter(o => o.id !== ev.id))
    } else if (ev.type === 'exfil') {
      liveEvents.update(arr => [ev, ...arr].slice(0, 500))
    } else if (ev.type === 'notif_new') {
      userNotifCount.update(c => c + 1)
      if (ev.notif) liveNotif.set(ev.notif)
    } else if (ev.type === 'admin_notif_new') {
      adminNotifCount.update(c => c + 1)
    } else if (ev.type === 'session_takeover') {
      const me = $authUser
      if (me && ev.original_user_id === me.id) {
        sessionAlert.set({ type: 'takeover', session_id: ev.session_id, admin_id: ev.admin_id })
        setTimeout(() => sessionAlert.set(null), 8000)
      }
    } else if (ev.type === 'session_released') {
      const me = $authUser
      if (me && ev.original_user_id === me.id) {
        sessionAlert.set({ type: 'released', session_id: ev.session_id })
        setTimeout(() => sessionAlert.set(null), 8000)
      }
    } else if (ev.type === 'announcement') {
      announcements.update(arr => {
        if (arr.find(a => a.id === ev.id)) return arr
        return [{ id: ev.id, message: ev.message, ann_type: ev.ann_type, created_at: ev.created_at }, ...arr]
      })
    } else if (ev.type === 'announcement_dismiss') {
      announcements.update(arr => arr.filter(a => a.id !== ev.id))
    } else if (ev.type === 'msf_status') {
      msfTunnelEvent.set(ev)
    } else if (ev.type?.startsWith('chat_')) {
      if (chatSidebarRef) chatSidebarRef.handleChatEvent(ev)
    }
  }

  async function loadExistingSessions() {
    try {
      const r = await api('/api/sessions')
      if (!r.ok) return
      const list = await r.json()
      sessions.update(arr => {
        const byId = new Map(arr.map(s => [s.id, s]))
        for (const s of list) byId.set(s.id, { ...byId.get(s.id), ...s })
        return [...byId.values()]
      })
    } catch {}
  }

  async function loadRecentEvents() {
    try {
      const r = await api('/api/events?limit=200&type=exfil')
      if (r.ok) {
        const events = await r.json()
        liveEvents.set(events)
      }
    } catch {}
  }

  async function loadNotifCount(me) {
    try {
      const endpoint = ['support','operator','admin','owner'].includes(me.role)
        ? '/api/admin/notifications/count'
        : '/api/auth/notifications/count'
      const r = await api(endpoint)
      if (r.ok) {
        const d = await r.json()
        if (['support','operator','admin','owner'].includes(me.role))
          adminNotifCount.set(d.unread || 0)
        else
          userNotifCount.set(d.unread || 0)
      }
    } catch {}
  }

  async function setAuthed(me) {
    authUser.set(me)
    authed = true
    authChecked = true
    isAdmin = ['support','operator','admin','owner'].includes(me.role)
    if (!window.location.hash || window.location.hash === '#/login' || window.location.hash === '#/register') {
      window.location.hash = '#/dashboard'
    }
    connectLiveWs()
    loadExistingSessions()
    loadAnnouncements()
    loadRecentEvents()
    loadNotifCount(me)
    meData = me
    msfEnabledStore.set(me.msf_enabled === true)
    loadActiveCampaign()
    const CURRENT_TOUR_VERSION = 2
    const localKey = `grevikt_tour_v${CURRENT_TOUR_VERSION}`
    if ((me.onboarding_version ?? 0) < CURRENT_TOUR_VERSION && !localStorage.getItem(localKey)) {
      showOnboarding = true
    }
  }

  async function loadAnnouncements() {
    try {
      const r = await api('/api/announcements')
      if (r.ok) announcements.set(await r.json())
    } catch {}
  }

  async function loadActiveCampaign() {
    try {
      const r = await api('/api/campaigns/active')
      if (r.ok) {
        const d = await r.json()
        activeCampaign.set(d.campaign || null)
      }
    } catch {}
  }

  async function dismissAnnouncement(id) {
    announcements.update(arr => arr.filter(a => a.id !== id))
    try { await api(`/api/announcements/${id}/dismiss`, { method: 'POST' }) } catch {}
  }

  async function initAuth() {
    // The session is an HttpOnly cookie: the page cannot ask whether it exists,
    // so it simply asks the server. A stale token from an older build is dropped.
    clearLegacyTokenStorage()
    // Restore of an impersonated session is a server-side cookie swap; only the
    // name to show in the banner is kept locally.
    const impUser = sessionStorage.getItem('grevikt_impersonate_user')
    if (impUser) impersonating.set({ targetUsername: impUser })
    const me = await fetchMe()
    if (me) {
      await setAuthed(me)
      return
    }
    impersonating.set(null)

    const h = window.location.hash
    if (!h || h === '#' || h === '#/') {
      window.location.href = '/landing'
      return
    }
    if (!h.startsWith('#/invite/') && !h.startsWith('#/reset-password/') && !h.startsWith('#/verify-email/')) {
      window.location.hash = '#/login'
    }
    authChecked = true
  }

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

  authUser.subscribe(v => {
    if (v && authChecked) {
      authed = true
      isAdmin = ['support','operator','admin','owner'].includes(v.role)
      if (!wsLive) connectLiveWs()
    } else if (!v && authChecked) {
      authed = false
      isAdmin = false
      if (wsLive) { wsLive.onclose = null; wsLive.close(); wsLive = null }
      sessions.set([])
      liveEvents.set([])
    }
  })

  // Reset password page state
  let resetNewPassword = ''
  let resetConfirmPassword = ''
  let resetLoading = false
  let resetMsg = ''
  let resetDone = false

  async function submitPasswordReset(token) {
    if (resetNewPassword !== resetConfirmPassword) { resetMsg = 'Passwords do not match'; return }
    if (resetNewPassword.length < 8) { resetMsg = 'Minimum 8 characters'; return }
    resetLoading = true; resetMsg = ''
    try {
      const r = await fetch('/api/auth/password-reset/confirm', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token, new_password: resetNewPassword }),
      })
      const d = await r.json()
      if (!r.ok) { resetMsg = d.error || 'Failed'; resetLoading = false; return }
      resetDone = true
    } catch { resetMsg = 'Network error' }
    resetLoading = false
  }

  // Verify email page state
  let verifyEmailLoading = false
  let verifyEmailMsg = ''
  let verifyEmailDone = false

  async function submitEmailVerify(token) {
    if (!token) { verifyEmailMsg = 'Invalid link'; return }
    verifyEmailLoading = true; verifyEmailMsg = ''
    try {
      const r = await fetch('/api/auth/email/confirm', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token }),
      })
      const d = await r.json()
      if (!r.ok) { verifyEmailMsg = d.error || 'Verification failed'; verifyEmailLoading = false; return }
      verifyEmailDone = true
      verifyEmailMsg = 'Email verified! You can now close this tab or go back to the app.'
    } catch { verifyEmailMsg = 'Network error' }
    verifyEmailLoading = false
  }

  function _onEmailRequired() { emailRequiredModal = true }

  // Force password change modal
  let pwChangeModal = false
  let pwChangeCurrent = ''
  let pwChangeNew = ''
  let pwChangeConfirm = ''
  let pwChangeLoading = false
  let pwChangeMsg = ''
  let pwChangeDone = false

  async function submitPwChange() {
    if (!pwChangeCurrent || !pwChangeNew || !pwChangeConfirm) { pwChangeMsg = 'All fields required'; return }
    if (pwChangeNew !== pwChangeConfirm) { pwChangeMsg = 'Passwords do not match'; return }
    pwChangeLoading = true; pwChangeMsg = ''
    try {
      const r = await api('/api/auth/password', {
        method: 'POST',
        body: JSON.stringify({ current_password: pwChangeCurrent, new_password: pwChangeNew }),
        headers: { 'Content-Type': 'application/json' },
      })
      const d = await r.json()
      if (!r.ok) { pwChangeMsg = d.error || 'Failed'; pwChangeLoading = false; return }
      pwChangeDone = true
      pwChangeCurrent = ''; pwChangeNew = ''; pwChangeConfirm = ''
      pwChangeMsg = 'Password updated successfully.'
    } catch { pwChangeMsg = 'Network error' }
    pwChangeLoading = false
  }

  function _onPwChangeRequired() { pwChangeModal = true }

  onMount(() => {
    window.addEventListener('hashchange', syncHash)
    window.addEventListener('grevikt:email_required', _onEmailRequired)
    window.addEventListener('grevikt:pw_change_required', _onPwChangeRequired)
    syncHash()
    initAuth()
  })

  onDestroy(() => {
    window.removeEventListener('hashchange', syncHash)
    window.removeEventListener('grevikt:email_required', _onEmailRequired)
    window.removeEventListener('grevikt:pw_change_required', _onPwChangeRequired)
    clearTimeout(wsReconnectTimer)
    if (wsLive) { wsLive.onclose = null; wsLive.close() }
  })

  $: { document.documentElement.setAttribute('data-theme', $theme); localStorage.setItem('grevikt_theme', $theme) }

  $: isDashboard = $route.startsWith('#/dashboard')
  $: isLoginPage = $route === '#/login'
  $: isRegisterPage = false
  $: isSettingsPage = $route === '#/settings'
  $: isAdminPage = $route === '#/admin' || $route.startsWith('#/admin/')
  let adminMounted = false
  $: if (isAdminPage) adminMounted = true
  $: isInvitePage = $route.startsWith('#/invite/')
  $: inviteCode = isInvitePage ? $route.replace('#/invite/', '') : ''
  $: isResetPasswordPage = $route.startsWith('#/reset-password/')
  $: resetPasswordToken = isResetPasswordPage ? $route.replace('#/reset-password/', '') : ''
  $: isVerifyEmailPage = $route.startsWith('#/verify-email/')
  $: verifyEmailToken = isVerifyEmailPage ? $route.replace('#/verify-email/', '') : ''
  $: if (isVerifyEmailPage && verifyEmailToken && !verifyEmailLoading && !verifyEmailDone && !verifyEmailMsg) {
    submitEmailVerify(verifyEmailToken)
  }

  // ── Global search ──
  let globalSearchOpen = false
  let globalSearchQ = ''
  let globalSearchResults = { sessions: [], loot: [], exfil: [] }
  let globalSearching = false

  function openGlobalSearch() { globalSearchOpen = true; globalSearchQ = ''; globalSearchResults = { sessions: [], loot: [], exfil: [] } }
  function closeGlobalSearch() { globalSearchOpen = false }

  async function runGlobalSearch() {
    if (!globalSearchQ.trim()) { globalSearchResults = { sessions: [], loot: [], exfil: [] }; return }
    globalSearching = true
    const q = globalSearchQ.trim().toLowerCase()
    try {
      const [lootR, exfilR] = await Promise.all([
        api('/api/loot').then(r => r.ok ? r.json() : []).catch(() => []),
        api('/api/exfil/list').then(r => r.ok ? r.json() : []).catch(() => []),
      ])
      const sess = $sessions
      globalSearchResults = {
        sessions: sess.filter(s => s.id.toLowerCase().includes(q) || (s.addr || '').toLowerCase().includes(q) || (s.os || '').toLowerCase().includes(q)).slice(0, 15),
        loot: (Array.isArray(lootR) ? lootR : lootR.loot || []).filter(l => JSON.stringify(l).toLowerCase().includes(q)).slice(0, 15),
        exfil: (Array.isArray(exfilR) ? exfilR : []).filter(f => (f.filename || '').toLowerCase().includes(q) || (f.session || '').toLowerCase().includes(q) || (f.tag || '').toLowerCase().includes(q)).slice(0, 15),
      }
    } catch {}
    globalSearching = false
  }

  function searchKeydown(e) {
    if (e.key === 'Escape') closeGlobalSearch()
    if (e.key === 'Enter') runGlobalSearch()
  }

  function globalKeydown(e) {
    if ((e.ctrlKey || e.metaKey) && e.key === 'k') { e.preventDefault(); openGlobalSearch() }
    if (e.key === 'Escape' && globalSearchOpen) closeGlobalSearch()
  }
</script>

{#if !authChecked}
  <div class="loading-screen"></div>
{:else if isResetPasswordPage}
  <div class="special-page">
    <div class="special-inner">
      <div class="special-brand">GREVIKT</div>
      {#if resetDone}
        <p class="special-ok">Password updated. <a href="#/login">Sign in</a></p>
      {:else}
        <p class="special-title">Set a new password</p>
        <form class="special-form" on:submit|preventDefault={() => submitPasswordReset(resetPasswordToken)}>
          <div class="special-field">
            <label>New password</label>
            <input type="password" bind:value={resetNewPassword} autocomplete="new-password" autofocus />
          </div>
          <div class="special-field">
            <label>Confirm password</label>
            <input type="password" bind:value={resetConfirmPassword} autocomplete="new-password" />
          </div>
          <button class="special-btn" type="submit" disabled={resetLoading || !resetNewPassword}>
            {resetLoading ? 'Saving…' : 'Set password'}
          </button>
          {#if resetMsg}<p class="special-err">{resetMsg}</p>{/if}
        </form>
      {/if}
    </div>
  </div>
{:else if isVerifyEmailPage}
  <div class="special-page">
    <div class="special-inner">
      <div class="special-brand">GREVIKT</div>
      {#if verifyEmailLoading}
        <p class="special-title">Verifying your email…</p>
      {:else if verifyEmailDone}
        <p class="special-ok">{verifyEmailMsg}</p>
        {#if $authUser || $authToken}
          <a href="#/dashboard" class="special-link" on:click={() => window.location.reload()}>Continue to dashboard</a>
        {:else}
          <a href="#/login" class="special-link">Go to login</a>
        {/if}
      {:else}
        <p class="special-err">{verifyEmailMsg}</p>
        {#if $authUser || $authToken}
          <a href="#/dashboard" class="special-link" on:click={() => window.location.reload()}>Go to dashboard</a>
        {:else}
          <a href="#/login" class="special-link">Go to login</a>
        {/if}
      {/if}
    </div>
  </div>
{:else if isInvitePage}
  <LoginPage invite={inviteCode} />
{:else if isLoginPage && !authed}
  <LoginPage />
{:else if authed}
  <div class="app" on:keydown={globalKeydown}>
    <TopBar {activeTab} {isAdmin} {msfEnabled} on:navigate={e => navigate(e.detail)} />

    {#if $impersonating}
      <div class="impersonate-banner">
        VIEWING AS {$impersonating.targetUsername}
        <button class="impersonate-exit" on:click={exitImpersonation}>EXIT</button>
      </div>
    {/if}

    {#if $sessionAlert}
      <div class="session-alert" class:alert-takeover={$sessionAlert.type === 'takeover'}
           class:alert-released={$sessionAlert.type === 'released'}>
        {#if $sessionAlert.type === 'takeover'}
          SESSION {$sessionAlert.session_id.substring(0,16)}… TAKEN OVER BY ADMIN
        {:else}
          SESSION {$sessionAlert.session_id.substring(0,16)}… RELEASED BACK TO YOU
        {/if}
        <button class="alert-dismiss" on:click={() => sessionAlert.set(null)}>x</button>
      </div>
    {/if}

    {#each $announcements as ann (ann.id)}
      <div class="ann-banner ann-{ann.ann_type}">
        <span class="ann-type-badge">{ann.ann_type.toUpperCase()}</span>
        <span class="ann-msg">{ann.message}</span>
        <button class="ann-dismiss" on:click={() => dismissAnnouncement(ann.id)}>x</button>
      </div>
    {/each}

    {#if isDashboard}
      <div class="page-wrap" class:page-hidden={activeTab !== 'BUILD'}>
        <BuildPage />
      </div>
      <div class="page-wrap" class:page-hidden={activeTab !== 'SESSIONS'}>
        <C2Page />
      </div>
      <div class="page-wrap" class:page-hidden={activeTab !== 'OPS'}>
        <OpsPage />
      </div>
      <div class="page-wrap" class:page-hidden={activeTab !== 'BADUSB'}>
        <BadUSBPage />
      </div>
      <div class="page-wrap" class:page-hidden={activeTab !== 'SUPPLY'}>
        {#if activeTab === 'SUPPLY'}<SupplyChainPage />{/if}
      </div>
      <div class="page-wrap" class:page-hidden={activeTab !== 'DOCS'}>
        {#if activeTab === 'DOCS'}<HelpPage />{/if}
      </div>
      <div class="page-wrap" class:page-hidden={activeTab !== 'API'}>
        {#if activeTab === 'API'}<ApiDocsPage />{/if}
      </div>
      <div class="page-wrap" class:page-hidden={activeTab !== 'EXPLOIT'}>
        {#if activeTab === 'EXPLOIT'}<ExploitPage />{/if}
      </div>
    {:else if isSettingsPage}
      <SettingsPage />
    {:else if !isAdminPage}
      <div class="page-wrap">
        <BuildPage />
      </div>
    {/if}

    {#if isAdmin && isAdminPage}
      <AdminPage />
    {/if}
  </div>



{#if showOnboarding}
    <OnboardingTour on:done={() => showOnboarding = false} />
  {/if}

  <ChatSidebar bind:this={chatSidebarRef} />

  <!-- ── Global search ── -->
  {#if globalSearchOpen}
  <div class="gsearch-overlay" on:click={closeGlobalSearch} role="dialog">
    <div class="gsearch-modal" on:click|stopPropagation>
      <div class="gsearch-input-row">
        <span class="gsearch-icon">⌕</span>
        <input class="gsearch-input" type="text" bind:value={globalSearchQ}
          placeholder="Search sessions, loot, exfil… (Enter)" autofocus
          on:keydown={searchKeydown} />
        {#if globalSearching}<span class="gsearch-spin">…</span>{/if}
        <button class="gsearch-close" on:click={closeGlobalSearch}>Esc</button>
      </div>
      {#if globalSearchResults.sessions.length || globalSearchResults.loot.length || globalSearchResults.exfil.length}
      <div class="gsearch-results">
        {#if globalSearchResults.sessions.length}
          <div class="gsearch-section-head">SESSIONS ({globalSearchResults.sessions.length})</div>
          {#each globalSearchResults.sessions as s}
            <div class="gsearch-row" on:click={() => { navigate('SESSIONS'); closeGlobalSearch() }} role="button" tabindex="0">
              <span class="gsearch-tag" style="color:{s.active !== false ? 'var(--green)' : 'var(--text-3)'}">●</span>
              <span class="gsearch-label">{s.id}</span>
              <span class="gsearch-meta">{s.addr} · {s.os || '?'}</span>
            </div>
          {/each}
        {/if}
        {#if globalSearchResults.loot.length}
          <div class="gsearch-section-head">LOOT ({globalSearchResults.loot.length})</div>
          {#each globalSearchResults.loot as l}
            <div class="gsearch-row" on:click={() => { navigate('OPS'); closeGlobalSearch() }} role="button" tabindex="0">
              <span class="gsearch-tag" style="color:var(--amber)">L</span>
              <span class="gsearch-label">{l.type || '?'}</span>
              <span class="gsearch-meta">{l.source || ''}</span>
            </div>
          {/each}
        {/if}
        {#if globalSearchResults.exfil.length}
          <div class="gsearch-section-head">EXFIL ({globalSearchResults.exfil.length})</div>
          {#each globalSearchResults.exfil as f}
            <div class="gsearch-row" on:click={() => { navigate('OPS'); closeGlobalSearch() }} role="button" tabindex="0">
              <span class="gsearch-tag" style="color:{tagColor(f.tag)}">{f.tag}</span>
              <span class="gsearch-label">{f.filename}</span>
              <span class="gsearch-meta">{f.session?.substring(0,20)} · {formatBytes(f.size)}</span>
            </div>
          {/each}
        {/if}
      </div>
      {:else if globalSearchQ && !globalSearching}
        <div class="gsearch-empty">No results for "{globalSearchQ}"</div>
      {:else if !globalSearchQ}
        <div class="gsearch-empty">Type to search sessions, loot, and captured files. Press Enter to run.</div>
      {/if}
    </div>
  </div>
  {/if}

  {#if $lightbox}
    <div class="lightbox" on:click={() => lightbox.set(null)} role="dialog">
      <div class="lb-inner" on:click|stopPropagation>
        <button class="lb-close" on:click={() => lightbox.set(null)}>x</button>
        <p class="lb-name">{$lightbox.name}</p>
        <img src={$lightbox.src} alt={$lightbox.name} />
        <a class="lb-dl" href={$lightbox.src} download={$lightbox.name}>Download</a>
      </div>
    </div>
  {/if}
{:else}
  <LoginPage />
{/if}

<!-- Email required modal -->
{#if emailRequiredModal}
<div class="er-overlay">
  <div class="er-modal">
    <h3 class="er-title">Email verification required</h3>
    {#if emailSetDone}
      <p class="er-msg">Check your inbox and click the verification link to continue. You can close this when done.</p>
      <button class="er-btn" on:click={() => { emailRequiredModal = false; emailSetDone = false; emailSetAddr = ''; emailSetPassword = '' }}>CLOSE</button>
    {:else}
      <p class="er-msg">Your account needs a verified email address before you can use the platform.</p>
      <div style="display:flex;flex-direction:column;gap:8px;margin:12px 0">
        <div style="display:flex;flex-direction:column;gap:4px">
          <label style="font-size:11px;color:#9ca3af;font-family:monospace;letter-spacing:.04em">EMAIL ADDRESS</label>
          <input class="er-input" type="email" bind:value={emailSetAddr} placeholder="you@example.com" />
        </div>
        <div style="display:flex;flex-direction:column;gap:4px">
          <label style="font-size:11px;color:#9ca3af;font-family:monospace;letter-spacing:.04em">CONFIRM PASSWORD</label>
          <input class="er-input" type="password" bind:value={emailSetPassword} placeholder="Your current password" />
        </div>
      </div>
      {#if emailSetMsg}<p class="er-err">{emailSetMsg}</p>{/if}
      <div style="display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap">
        <button class="er-btn er-btn-sec" on:click={logout}>LOG OUT</button>
        <button class="er-btn" on:click={submitEmailSet} disabled={emailSetLoading || !emailSetAddr.includes('@')}>
          {emailSetLoading ? 'SAVING…' : 'ADD EMAIL'}
        </button>
      </div>
    {/if}
  </div>
</div>
{/if}

<!-- Force password change modal -->
{#if pwChangeModal}
<div class="er-overlay">
  <div class="er-modal">
    <h3 class="er-title">Password change required</h3>
    {#if pwChangeDone}
      <p class="er-msg" style="color:#4ade80">{pwChangeMsg}</p>
      <div style="display:flex;justify-content:flex-end;margin-top:12px">
        <button class="er-btn" on:click={() => { pwChangeModal = false; pwChangeDone = false }}>CONTINUE</button>
      </div>
    {:else}
      <p class="er-msg">Your account requires a password change before you can continue.</p>
      <div style="display:flex;flex-direction:column;gap:8px;margin:12px 0">
        <div style="display:flex;flex-direction:column;gap:4px">
          <label style="font-size:11px;color:#9ca3af;font-family:monospace;letter-spacing:.04em">CURRENT PASSWORD</label>
          <input class="er-input" type="password" bind:value={pwChangeCurrent} placeholder="Current password" />
        </div>
        <div style="display:flex;flex-direction:column;gap:4px">
          <label style="font-size:11px;color:#9ca3af;font-family:monospace;letter-spacing:.04em">NEW PASSWORD</label>
          <input class="er-input" type="password" bind:value={pwChangeNew} placeholder="New password" />
        </div>
        <div style="display:flex;flex-direction:column;gap:4px">
          <label style="font-size:11px;color:#9ca3af;font-family:monospace;letter-spacing:.04em">CONFIRM NEW PASSWORD</label>
          <input class="er-input" type="password" bind:value={pwChangeConfirm} placeholder="Confirm new password" />
        </div>
      </div>
      {#if pwChangeMsg}<p class="er-err">{pwChangeMsg}</p>{/if}
      <div style="display:flex;justify-content:flex-end">
        <button class="er-btn" on:click={submitPwChange} disabled={pwChangeLoading}>
          {pwChangeLoading ? 'SAVING…' : 'CHANGE PASSWORD'}
        </button>
      </div>
    {/if}
  </div>
</div>
{/if}

<style>
  :global(*, *::before, *::after) { box-sizing: border-box; margin: 0; padding: 0 }

  :global(:root), :global([data-theme="obsidian"]) {
    --bg:         #0a0a0a;
    --bg-1:       #0a0a0a;
    --bg-2:       #141414;
    --bg-3:       #1e1e1e;
    --border:     #282828;
    --border-h:   #383838;
    --accent:     #a82020;
    --accent-dim: rgba(168,32,32,0.12);
    --green:      #4ade80;
    --amber:      #facc15;
    --red:        #ef4444;
    --text:       #e5e5e5;
    --text-1:     #e5e5e5;
    --text-2:     #888888;
    --text-3:     #484848;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #e5e5e5;
    --btn-text:   #0a0a0a;
    --radius:     5px;
    --shadow:     0 4px 24px rgba(0,0,0,0.5);
  }
  :global([data-theme="midnight"]) {
    --bg:         #07101f;
    --bg-1:       #07101f;
    --bg-2:       #0e1c33;
    --bg-3:       #152645;
    --border:     #1e3355;
    --border-h:   #2a4d78;
    --accent:     #3b82f6;
    --accent-dim: rgba(59,130,246,0.13);
    --green:      #34d399;
    --amber:      #fbbf24;
    --red:        #f87171;
    --text:       #dce8f8;
    --text-1:     #dce8f8;
    --text-2:     #6888b8;
    --text-3:     #334d70;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #dce8f8;
    --btn-text:   #07101f;
    --radius:     5px;
    --shadow:     0 4px 24px rgba(0,0,0,0.6);
  }
  :global([data-theme="carbon"]) {
    --bg:         #111111;
    --bg-1:       #111111;
    --bg-2:       #1a1a1a;
    --bg-3:       #222222;
    --border:     #2e2e2e;
    --border-h:   #3e3e3e;
    --accent:     #f97316;
    --accent-dim: rgba(249,115,22,0.12);
    --green:      #4ade80;
    --amber:      #facc15;
    --red:        #ef4444;
    --text:       #e8e8e8;
    --text-1:     #e8e8e8;
    --text-2:     #888888;
    --text-3:     #4a4a4a;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #e8e8e8;
    --btn-text:   #111111;
    --radius:     5px;
    --shadow:     0 4px 24px rgba(0,0,0,0.5);
  }
  :global([data-theme="forest"]) {
    --bg:         #080f0a;
    --bg-1:       #080f0a;
    --bg-2:       #0e1a11;
    --bg-3:       #152218;
    --border:     #1e3323;
    --border-h:   #2d4a33;
    --accent:     #22c55e;
    --accent-dim: rgba(34,197,94,0.12);
    --green:      #4ade80;
    --amber:      #facc15;
    --red:        #f87171;
    --text:       #deeee0;
    --text-1:     #deeee0;
    --text-2:     #5d8a68;
    --text-3:     #334d3a;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #deeee0;
    --btn-text:   #080f0a;
    --radius:     5px;
    --shadow:     0 4px 24px rgba(0,0,0,0.5);
  }
  :global([data-theme="neon"]) {
    --bg:         #050505;
    --bg-1:       #050505;
    --bg-2:       #0a0a0a;
    --bg-3:       #101010;
    --border:     #162525;
    --border-h:   #223d3d;
    --accent:     #06b6d4;
    --accent-dim: rgba(6,182,212,0.12);
    --green:      #4ade80;
    --amber:      #fbbf24;
    --red:        #f87171;
    --text:       #d8f4f8;
    --text-1:     #d8f4f8;
    --text-2:     #4d8fa0;
    --text-3:     #2a5560;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #d8f4f8;
    --btn-text:   #050505;
    --radius:     5px;
    --shadow:     0 4px 24px rgba(0,0,0,0.7);
  }
  :global([data-theme="violet"]) {
    --bg:         #090814;
    --bg-1:       #090814;
    --bg-2:       #120f22;
    --bg-3:       #1a1530;
    --border:     #28213e;
    --border-h:   #3d3260;
    --accent:     #8b5cf6;
    --accent-dim: rgba(139,92,246,0.13);
    --green:      #34d399;
    --amber:      #fbbf24;
    --red:        #f87171;
    --text:       #ede8f8;
    --text-1:     #ede8f8;
    --text-2:     #7060b0;
    --text-3:     #3a2e60;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #ede8f8;
    --btn-text:   #090814;
    --radius:     5px;
    --shadow:     0 4px 24px rgba(0,0,0,0.6);
  }
  :global([data-theme="amber"]) {
    --bg:         #0d0900;
    --bg-1:       #0d0900;
    --bg-2:       #1a1100;
    --bg-3:       #241800;
    --border:     #382400;
    --border-h:   #4e3300;
    --accent:     #f59e0b;
    --accent-dim: rgba(245,158,11,0.13);
    --green:      #4ade80;
    --amber:      #fbbf24;
    --red:        #ef4444;
    --text:       #f5e8c0;
    --text-1:     #f5e8c0;
    --text-2:     #a07838;
    --text-3:     #604a18;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #f5e8c0;
    --btn-text:   #0d0900;
    --radius:     5px;
    --shadow:     0 4px 24px rgba(0,0,0,0.6);
  }
  :global([data-theme="rose"]) {
    --bg:         #0f080c;
    --bg-1:       #0f080c;
    --bg-2:       #1a0f16;
    --bg-3:       #221520;
    --border:     #3a1e2e;
    --border-h:   #522840;
    --accent:     #ec4899;
    --accent-dim: rgba(236,72,153,0.12);
    --green:      #34d399;
    --amber:      #fbbf24;
    --red:        #f87171;
    --text:       #f8e0ee;
    --text-1:     #f8e0ee;
    --text-2:     #9a5070;
    --text-3:     #602840;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #f8e0ee;
    --btn-text:   #0f080c;
    --radius:     5px;
    --shadow:     0 4px 24px rgba(0,0,0,0.6);
  }
  :global([data-theme="slate"]) {
    --bg:         #0b0e14;
    --bg-1:       #0b0e14;
    --bg-2:       #131829;
    --bg-3:       #1a2038;
    --border:     #243050;
    --border-h:   #334560;
    --accent:     #64748b;
    --accent-dim: rgba(100,116,139,0.15);
    --green:      #34d399;
    --amber:      #fbbf24;
    --red:        #f87171;
    --text:       #e0e8f0;
    --text-1:     #e0e8f0;
    --text-2:     #607090;
    --text-3:     #3a5068;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #e0e8f0;
    --btn-text:   #0b0e14;
    --radius:     5px;
    --shadow:     0 4px 24px rgba(0,0,0,0.6);
  }
  :global([data-theme="terminal"]) {
    --bg:         #000000;
    --bg-1:       #000000;
    --bg-2:       #080808;
    --bg-3:       #0f0f0f;
    --border:     #0f2a0f;
    --border-h:   #1a4a1a;
    --accent:     #00e532;
    --accent-dim: rgba(0,229,50,0.10);
    --green:      #00e532;
    --amber:      #e5a000;
    --red:        #e52222;
    --text:       #00e532;
    --text-1:     #00e532;
    --text-2:     #00a824;
    --text-3:     #006616;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #001a00;
    --btn-text:   #00e532;
    --radius:     0px;
    --shadow:     0 4px 24px rgba(0,0,0,0.8);
  }
  :global([data-theme="paper"]) {
    --bg:         #f5f0e6;
    --bg-1:       #f5f0e6;
    --bg-2:       #ece5d5;
    --bg-3:       #e2d8c4;
    --border:     #c8bea8;
    --border-h:   #b0a490;
    --accent:     #a82020;
    --accent-dim: rgba(168,32,32,0.10);
    --green:      #16a34a;
    --amber:      #b45309;
    --red:        #dc2626;
    --text:       #1a1510;
    --text-1:     #1a1510;
    --text-2:     #5a5040;
    --text-3:     #9a8e78;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #1a1510;
    --btn-text:   #f5f0e6;
    --radius:     4px;
    --shadow:     0 2px 12px rgba(0,0,0,0.12);
  }
  :global([data-theme="light"]) {
    --bg:         #f8f9fb;
    --bg-1:       #f8f9fb;
    --bg-2:       #eef0f5;
    --bg-3:       #e4e6ed;
    --border:     #d0d4e0;
    --border-h:   #b8bece;
    --accent:     #2563eb;
    --accent-dim: rgba(37,99,235,0.10);
    --green:      #16a34a;
    --amber:      #d97706;
    --red:        #dc2626;
    --text:       #1a1e2a;
    --text-1:     #1a1e2a;
    --text-2:     #5a6070;
    --text-3:     #9aa0b0;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #1a1e2a;
    --btn-text:   #f8f9fb;
    --radius:     6px;
    --shadow:     0 2px 12px rgba(0,0,0,0.10);
  }
  :global([data-theme="ghost"]) {
    --bg:         #070709;
    --bg-1:       #070709;
    --bg-2:       #0f0e14;
    --bg-3:       #16141f;
    --border:     #211e2e;
    --border-h:   #312d44;
    --accent:     #a5b4fc;
    --accent-dim: rgba(165,180,252,0.10);
    --green:      #86efac;
    --amber:      #fde68a;
    --red:        #fca5a5;
    --text:       #c8c4e8;
    --text-1:     #c8c4e8;
    --text-2:     #6258a8;
    --text-3:     #3a3460;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #c8c4e8;
    --btn-text:   #070709;
    --radius:     5px;
    --shadow:     0 4px 24px rgba(0,0,0,0.65);
  }
  :global([data-theme="ember"]) {
    --bg:         #0c0604;
    --bg-1:       #0c0604;
    --bg-2:       #160d08;
    --bg-3:       #1f1208;
    --border:     #2e1a0e;
    --border-h:   #3e2412;
    --accent:     #f43f5e;
    --accent-dim: rgba(244,63,94,0.12);
    --green:      #4ade80;
    --amber:      #fbbf24;
    --red:        #fb7185;
    --text:       #f5ede8;
    --text-1:     #f5ede8;
    --text-2:     #a04030;
    --text-3:     #602818;
    --mono:       'JetBrains Mono','SF Mono','Consolas',monospace;
    --btn-bg:     #f5ede8;
    --btn-text:   #0c0604;
    --radius:     5px;
    --shadow:     0 4px 24px rgba(0,0,0,0.65);
  }

  :global(body) {
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, 'Segoe UI', system-ui, sans-serif;
    font-size: 14px;
    height: 100vh;
    overflow: hidden;
  }

  :global(::-webkit-scrollbar) { width: 4px; height: 4px }
  :global(::-webkit-scrollbar-track) { background: transparent }
  :global(::-webkit-scrollbar-thumb) { background: var(--border); border-radius: 2px }
  :global(::-webkit-scrollbar-thumb:hover) { background: var(--border-h) }

  @keyframes pulse-ring { 0% { opacity: 1 } 50% { opacity: 0.3 } 100% { opacity: 1 } }
  @keyframes fade-up { from { opacity: 0; transform: translateY(6px) } to { opacity: 1; transform: translateY(0) } }
  @keyframes slide-in { from { opacity: 0; transform: translateX(-10px) } to { opacity: 1; transform: translateX(0) } }
  @keyframes spin { to { transform: rotate(360deg) } }

  :global(input:not([type=checkbox]):not([type=file]):not([type=radio]), select, textarea) {
    background: var(--bg-3);
    border: 1px solid var(--border);
    color: var(--text);
    font-family: var(--mono);
    font-size: 0.8rem;
    padding: 0.35rem 0.6rem;
    border-radius: 5px;
    outline: none;
    transition: border-color 0.15s;
    width: 100%;
  }
  :global(input:focus, select:focus, textarea:focus) { border-color: var(--text); }
  :global(input[type=checkbox]) { accent-color: var(--accent) }
  :global(select option) { background: var(--bg-2) }

  :global(.badge) { background: rgba(74,222,128,0.12); color: var(--green); font-size: 0.6rem; font-weight: 700; padding: 1px 5px; border-radius: 10px; min-width: 16px; text-align: center; font-family: var(--mono); }
  :global(.spin) { display: inline-block; animation: spin 0.75s linear infinite }

  :global(.build-btn) { width: 100%; padding: 0; height: 36px; font-family: -apple-system, 'Segoe UI', system-ui, sans-serif; font-size: 0.8rem; font-weight: 500; background: var(--btn-bg); border: none; color: var(--btn-text); cursor: pointer; border-radius: 6px; transition: background 0.15s; margin-bottom: 0.8rem; display: flex; align-items: center; justify-content: center; gap: 0.5rem; }
  :global(.build-btn:hover:not(:disabled)) { opacity: 0.88; }
  :global(.build-btn:disabled) { opacity: 0.4; cursor: not-allowed }

  :global(.section-head) { display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.7rem; }
  :global(.section-title) { font-family: -apple-system, 'Segoe UI', system-ui, sans-serif; font-size: 0.68rem; font-weight: 700; letter-spacing: 0.14em; color: var(--text-3); }

  :global(.tg-row) { display: flex; align-items: center; gap: 0.6rem; margin-bottom: 0.4rem; }
  :global(.tg-label) { font-family: var(--mono); font-size: 0.68rem; color: var(--text-3); letter-spacing: 0.06em; text-transform: uppercase; width: 90px; flex-shrink: 0; }
  :global(.tg-input) { flex: 1 }
  :global(.tg-select) { flex: 1 }
  :global(.tg-note) { font-size: 0.72rem; color: var(--text-2); background: var(--bg-3); border: 1px solid var(--border); border-radius: 5px; padding: 0.4rem 0.7rem; margin-top: 0.3rem; font-family: var(--mono); }

  :global(.chk) { display: flex; align-items: center; gap: 0.4rem; cursor: pointer; font-family: var(--mono); font-size: 0.75rem; color: var(--text-2); user-select: none; }
  :global(.empty-msg) { font-family: var(--mono); font-size: 0.78rem; color: var(--text-3); }
  :global(.empty-msg.padded) { padding: 2rem 1rem }
  :global(.ok-badge) { font-family: var(--mono); font-size: 0.72rem; color: var(--green) }

  :global(.icon-btn) { padding: 2px 7px; background: transparent; border: 1px solid var(--border); color: var(--text-3); font-family: var(--mono); font-size: 0.75rem; cursor: pointer; border-radius: 4px; text-decoration: none; transition: border-color 0.12s, color 0.12s; display: inline-flex; align-items: center; }
  :global(.icon-btn:hover) { border-color: var(--text-2); color: var(--text-2) }

  :global(.tbtn) { padding: 0.3rem 0.75rem; background: transparent; border: 1px solid var(--border); color: var(--text-2); font-family: var(--mono); font-size: 0.75rem; cursor: pointer; border-radius: 5px; transition: border-color 0.12s, color 0.12s, background 0.12s; white-space: nowrap; }
  :global(.tbtn:hover:not(:disabled)) { border-color: var(--text-3); color: var(--text); }
  :global(.tbtn:disabled) { opacity: 0.4; cursor: not-allowed }
  :global(.tbtn-active) { border-color: var(--accent) !important; color: var(--accent) !important; background: var(--accent-dim) !important; }

  :global(.info-txt) { font-family: var(--mono); font-size: 0.7rem; color: var(--text-3) }
  :global(.ml-auto) { margin-left: auto }

  :global(.del-btn-sm) { background: transparent; border: none; color: var(--text-3); cursor: pointer; font-size: 0.8rem; padding: 2px 4px; transition: color 0.12s; margin-left: auto; }
  :global(.del-btn-sm:hover) { color: var(--red) }

  .loading-screen { height: 100vh; background: var(--bg); }
  .app { display: flex; flex-direction: column; height: 100vh; overflow: hidden; }
  .page-wrap { flex: 1; overflow: hidden; display: flex; flex-direction: column; animation: fade-up 0.18s ease; }
  .page-hidden { display: none }

  .lightbox { position: fixed; inset: 0; background: rgba(0, 0, 0, 0.92); display: flex; align-items: center; justify-content: center; z-index: 1000; animation: fade-up 0.15s ease; }
  .lb-inner { background: var(--bg-2); border: 1px solid var(--border); border-radius: 10px; padding: 1.2rem; max-width: 90vw; max-height: 90vh; display: flex; flex-direction: column; align-items: center; gap: 0.6rem; box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5); }
  .lb-close { align-self: flex-end; background: transparent; border: none; color: var(--text-3); cursor: pointer; font-size: 1.1rem; padding: 0.2rem 0.4rem; transition: color 0.12s; font-family: var(--mono); }
  .lb-close:hover { color: var(--red) }
  .lb-name { font-family: var(--mono); font-size: 0.72rem; color: var(--text-3) }
  .lb-inner img { max-width: 80vw; max-height: 70vh; object-fit: contain; border-radius: 6px }
  .lb-dl { font-family: var(--mono); font-size: 0.72rem; color: var(--text); text-decoration: none; padding: 0.3rem 0.9rem; border: 1px solid var(--border); border-radius: 5px; transition: border-color 0.12s; }
  .lb-dl:hover { border-color: var(--text-2) }

  .session-alert {
    position: fixed; top: 48px; left: 50%; transform: translateX(-50%); z-index: 9999;
    padding: 8px 24px; border-radius: 4px; font-family: var(--mono); font-size: 12px;
    font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px;
    display: flex; align-items: center; gap: 12px;
    animation: alertSlide 0.3s ease-out;
  }
  .alert-takeover { background: rgba(239,68,68,0.15); border: 1px solid rgba(239,68,68,0.4); color: #ef4444; }
  .alert-released { background: rgba(52,211,153,0.15); border: 1px solid rgba(52,211,153,0.4); color: #34d399; }
  .alert-dismiss {
    background: none; border: none; color: inherit; cursor: pointer; font-size: 14px;
    opacity: 0.6; padding: 0 4px;
  }
  .alert-dismiss:hover { opacity: 1; }
  @keyframes alertSlide { from { opacity: 0; transform: translateX(-50%) translateY(-10px); } to { opacity: 1; transform: translateX(-50%) translateY(0); } }

  .impersonate-banner {
    background: rgba(251,191,36,0.12); border-bottom: 1px solid rgba(251,191,36,0.3);
    color: #fbbf24; text-align: center; padding: 6px 16px;
    font-family: var(--mono); font-size: 12px; font-weight: 600;
    text-transform: uppercase; letter-spacing: 0.5px;
    display: flex; align-items: center; justify-content: center; gap: 16px;
  }
  .impersonate-exit {
    background: rgba(251,191,36,0.15); border: 1px solid rgba(251,191,36,0.4);
    color: #fbbf24; cursor: pointer; font-family: var(--mono); font-size: 11px;
    font-weight: 700; padding: 3px 12px; border-radius: 3px; text-transform: uppercase;
  }
  .impersonate-exit:hover { background: rgba(251,191,36,0.25); }

  .ann-banner {
    display: flex; align-items: center; gap: 12px; padding: 6px 16px;
    font-family: var(--mono); font-size: 12px; font-weight: 500;
    border-bottom: 1px solid transparent;
    animation: fade-up 0.2s ease;
  }
  .ann-info {
    background: rgba(59,130,246,0.1); border-color: rgba(59,130,246,0.25); color: #60a5fa;
  }
  .ann-warning {
    background: rgba(251,191,36,0.1); border-color: rgba(251,191,36,0.25); color: #fbbf24;
  }
  .ann-critical {
    background: rgba(239,68,68,0.12); border-color: rgba(239,68,68,0.3); color: #ef4444;
  }
  .ann-type-badge {
    font-size: 9px; font-weight: 700; letter-spacing: 0.12em;
    padding: 2px 8px; border: 1px solid currentColor; border-radius: 2px;
    opacity: 0.8; flex-shrink: 0;
  }
  .ann-msg { flex: 1; }
  .ann-dismiss {
    background: none; border: none; color: inherit; cursor: pointer;
    font-size: 14px; opacity: 0.5; padding: 0 4px; flex-shrink: 0;
  }
  .ann-dismiss:hover { opacity: 1; }

  /* ── Global search ── */
  .gsearch-overlay {
    position: fixed; inset: 0; background: rgba(0,0,0,0.6); z-index: 900;
    display: flex; align-items: flex-start; justify-content: center; padding-top: 8vh;
  }
  .gsearch-modal {
    background: var(--bg-2); border: 1px solid var(--border); border-radius: 8px;
    width: 600px; max-width: 95vw; box-shadow: 0 8px 40px rgba(0,0,0,0.5); overflow: hidden;
  }
  .gsearch-input-row { display: flex; align-items: center; padding: 0.6rem 0.85rem; gap: 0.5rem; border-bottom: 1px solid var(--border); }
  .gsearch-icon { font-size: 1rem; color: var(--text-3); flex-shrink: 0; }
  .gsearch-input { flex: 1; background: none; border: none; outline: none; font-family: var(--mono); font-size: 0.85rem; color: var(--text); }
  .gsearch-spin { color: var(--text-3); font-family: var(--mono); font-size: 0.7rem; }
  .gsearch-close { background: none; border: 1px solid var(--border); border-radius: 3px; color: var(--text-3); cursor: pointer; font-family: var(--mono); font-size: 0.6rem; padding: 1px 5px; }
  .gsearch-results { max-height: 400px; overflow-y: auto; }
  .gsearch-section-head { font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); padding: 0.4rem 0.85rem 0.2rem; text-transform: uppercase; }
  .gsearch-row { display: flex; align-items: center; gap: 0.5rem; padding: 0.35rem 0.85rem; cursor: pointer; transition: background 0.1s; }
  .gsearch-row:hover { background: var(--bg-3); }
  .gsearch-tag { font-family: var(--mono); font-size: 0.62rem; font-weight: 700; width: 64px; flex-shrink: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .gsearch-label { font-family: var(--mono); font-size: 0.7rem; color: var(--text); flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .gsearch-meta { font-family: var(--mono); font-size: 0.6rem; color: var(--text-3); flex-shrink: 0; }
  .gsearch-empty { padding: 1.5rem 0.85rem; font-family: var(--mono); font-size: 0.7rem; color: var(--text-3); }

  /* Special pages: reset-password, verify-email */
  .special-page { display:flex; align-items:center; justify-content:center; min-height:100vh; background:#0a0a0a; }
  .special-inner { width:100%; max-width:340px; padding:0 1rem; }
  .special-brand { font-family:var(--mono); font-size:1.4rem; font-weight:700; letter-spacing:.2em; color:#e5e5e5; margin-bottom:1.5rem; text-align:center; }
  .special-title { font-family:var(--mono); font-size:.9rem; color:#e5e5e5; margin-bottom:1rem; }
  .special-ok { color:#4ade80; font-size:.85rem; margin-bottom:1rem; }
  .special-err { color:#f87171; font-size:.8rem; margin-top:.5rem; }
  .special-link { color:#60a5fa; font-size:.82rem; }
  .special-form { display:flex; flex-direction:column; gap:12px; }
  .special-field { display:flex; flex-direction:column; gap:4px; }
  .special-field label { font-size:.72rem; color:#9ca3af; font-family:var(--mono); letter-spacing:.04em; }
  .special-field input { background:#111; border:1px solid #2d2d2d; border-radius:4px; padding:8px 10px; color:#e5e5e5; font-size:.85rem; }
  .special-btn { background:#2563eb; color:#fff; border:none; border-radius:4px; padding:9px 18px; font-family:var(--mono); font-size:.75rem; letter-spacing:.06em; cursor:pointer; margin-top:4px; }
  .special-btn:disabled { opacity:.5; cursor:not-allowed; }

  /* Email required modal */
  .er-overlay { position:fixed; inset:0; z-index:10000; background:rgba(0,0,0,.7); backdrop-filter:blur(2px); display:flex; align-items:center; justify-content:center; }
  .er-modal { background:#161b22; border:1px solid rgba(255,255,255,.1); border-radius:8px; padding:1.5rem 1.75rem; max-width:420px; width:90%; box-shadow:0 8px 40px rgba(0,0,0,.6); }
  .er-title { font-family:var(--mono); font-size:.85rem; letter-spacing:.06em; color:#e5e5e5; margin-bottom:.6rem; }
  .er-msg { font-size:.82rem; color:#9ca3af; line-height:1.5; }
  .er-input { width:100%; background:#0d1117; border:1px solid rgba(255,255,255,.12); border-radius:4px; padding:8px 10px; color:#e5e5e5; font-size:.84rem; box-sizing:border-box; }
  .er-err { color:#f87171; font-size:.75rem; margin-top:4px; }
  .er-btn { background:#2563eb; color:#fff; border:none; border-radius:4px; padding:7px 16px; font-family:var(--mono); font-size:.72rem; letter-spacing:.06em; cursor:pointer; }
  .er-btn:disabled { opacity:.5; cursor:not-allowed; }
  .er-btn-sec { background:transparent; color:#9ca3af; border:1px solid rgba(255,255,255,.12); border-radius:4px; padding:7px 16px; font-family:var(--mono); font-size:.72rem; letter-spacing:.06em; cursor:pointer; }
</style>
