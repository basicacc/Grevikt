<script>
  import { onMount, onDestroy } from 'svelte'
  import { apiJson, api, logout } from '../lib/api.js'
  import { authUser, theme, authToken } from '../lib/stores.js'
  import { get } from 'svelte/store'
  import { fetchDownload } from '../lib/utils.js'

  const THEMES = [
    { id: 'obsidian',  name: 'Obsidian',  dark: true,  bg: '#0a0a0a', accent: '#a82020', text: '#e5e5e5', desc: 'Near-black, crimson red' },
    { id: 'midnight',  name: 'Midnight',  dark: true,  bg: '#07101f', accent: '#3b82f6', text: '#dce8f8', desc: 'Deep navy, electric blue' },
    { id: 'carbon',    name: 'Carbon',    dark: true,  bg: '#111111', accent: '#f97316', text: '#e8e8e8', desc: 'Dark gray, burnt orange' },
    { id: 'forest',    name: 'Forest',    dark: true,  bg: '#080f0a', accent: '#22c55e', text: '#deeee0', desc: 'Dark green, emerald' },
    { id: 'neon',      name: 'Neon',      dark: true,  bg: '#050505', accent: '#06b6d4', text: '#d8f4f8', desc: 'True black, cyan' },
    { id: 'violet',    name: 'Violet',    dark: true,  bg: '#090814', accent: '#8b5cf6', text: '#ede8f8', desc: 'Dark purple, violet' },
    { id: 'amber',     name: 'Amber',     dark: true,  bg: '#0d0900', accent: '#f59e0b', text: '#f5e8c0', desc: 'Warm black, gold' },
    { id: 'rose',      name: 'Rose',      dark: true,  bg: '#0f080c', accent: '#ec4899', text: '#f8e0ee', desc: 'Dark plum, hot pink' },
    { id: 'slate',     name: 'Slate',     dark: true,  bg: '#0b0e14', accent: '#64748b', text: '#e0e8f0', desc: 'Blue-gray, steel' },
    { id: 'terminal',  name: 'Terminal',  dark: true,  bg: '#000000', accent: '#00e532', text: '#00e532', desc: 'True black, phosphor green' },
    { id: 'paper',     name: 'Paper',     dark: false, bg: '#f5f0e6', accent: '#a82020', text: '#1a1510', desc: 'Cream, dark red' },
    { id: 'light',     name: 'Light',     dark: false, bg: '#f8f9fb', accent: '#2563eb', text: '#1a1e2a', desc: 'Clean white, blue' },
    { id: 'ghost',     name: 'Ghost',     dark: true,  bg: '#070709', accent: '#a5b4fc', text: '#c8c4e8', desc: 'Deep violet-black, spectral indigo' },
    { id: 'ember',     name: 'Ember',     dark: true,  bg: '#0c0604', accent: '#f43f5e', text: '#f5ede8', desc: 'Warm black, vivid rose-red' },
  ]

  function setTheme(id) { $theme = id }

  let me = null

  // Email section
  let emailInput = ''
  let emailPassword = ''
  let emailSaving = false
  let emailMsg = ''
  let emailResendLoading = false

  async function saveEmail() {
    if (!emailInput.includes('@')) return
    if (!emailPassword) { emailMsg = 'Password required'; return }
    emailSaving = true; emailMsg = ''
    try {
      const res = await apiJson('/api/auth/email/set', { method: 'POST', body: { email: emailInput, password: emailPassword } })
      me = { ...me, email: res.email, email_verified: 0 }
      emailMsg = res.msg || 'Verification email sent'
      emailPassword = ''
    } catch (e) { emailMsg = e.error || 'Failed' }
    emailSaving = false
  }

  async function resendVerify() {
    emailResendLoading = true; emailMsg = ''
    try {
      const res = await apiJson('/api/auth/email/send-verify', { method: 'POST' })
      emailMsg = res.msg || 'Verification email sent'
    } catch (e) { emailMsg = e.error || 'Failed' }
    emailResendLoading = false
  }

  let discordEnabled = false
  let discordGuildId = ''
  let discordCategoryId = ''
  let discordMemberId = ''
  let telegramEnabled = false
  let telegramChatId = ''
  let relayInfo = { telegram_username: null, discord_invite: null }
  let saving = false
  let saved = ''
  let error = ''
  let customDomain = ''
  let domainMsg = ''
  let domainSaving = false
  let apiKeys = []
  let apiKeyName = ''
  let apiKeyScopes = []
  let apiKeyExpireDays = ''
  let apiKeyCreating = false
  let apiKeyMsg = ''
  let apiKeyErr = ''
  let newKeyValue = ''
  let apiKeysSelected = new Set()
  let apiKeysBulkRunning = false

  const SCOPES = ['sessions', 'builds', 'loot', 'exfil', 'settings']

  let activeTab = 'account'

  async function loadApiKeys() {
    try { apiKeys = await apiJson('/api/settings/api-keys') } catch { apiKeys = [] }
  }

  async function createApiKey() {
    if (!apiKeyName.trim()) { apiKeyErr = 'Name required'; return }
    apiKeyCreating = true; apiKeyMsg = ''; apiKeyErr = ''; newKeyValue = ''
    try {
      const body = { name: apiKeyName.trim(), scopes: apiKeyScopes }
      if (apiKeyExpireDays && parseInt(apiKeyExpireDays) > 0)
        body.expires_days = parseInt(apiKeyExpireDays)
      const res = await apiJson('/api/settings/api-keys', { method: 'POST', body })
      newKeyValue = res.api_key
      apiKeyName = ''; apiKeyScopes = []; apiKeyExpireDays = ''
      await loadApiKeys()
    } catch (e) { apiKeyErr = e.error || 'Failed to create key' }
    apiKeyCreating = false
  }

  async function revokeApiKey(id) {
    try {
      await apiJson(`/api/settings/api-keys/${id}`, { method: 'DELETE' })
      newKeyValue = ''
      await loadApiKeys()
    } catch {}
  }

  async function deleteApiKey(id) {
    if (!confirm('Permanently delete this API key?')) return
    try {
      await apiJson(`/api/settings/api-keys/${id}/permanent`, { method: 'DELETE' })
      newKeyValue = ''
      await loadApiKeys()
    } catch {}
  }

  async function bulkApiKeysAction(action) {
    if (!apiKeysSelected.size) return
    apiKeysBulkRunning = true
    const ids = [...apiKeysSelected]
    for (const id of ids) {
      try {
        if (action === 'revoke') await apiJson(`/api/settings/api-keys/${id}`, { method: 'DELETE' })
        else if (action === 'delete') await apiJson(`/api/settings/api-keys/${id}/permanent`, { method: 'DELETE' })
      } catch {}
    }
    apiKeysSelected = new Set()
    apiKeysBulkRunning = false
    await loadApiKeys()
  }

  let relayOs = 'linux'
  let relayArch = 'amd64'
  let relayPort = 4443
  let relayUpstreamHost = '127.0.0.1'
  let relayUpstreamPort = 443
  let relayHttpPort = 8443
  let relayTransports = ['tcp', 'http']
  let relayDnsPort = 53
  let relaySmbPort = 4455
  let relayIcmp = false
  let relayBuilding = false
  let relayMsg = ''
  let relayWarning = ''
  let relayError = ''
  let relays = []
  let gateNow = Math.floor(Date.now() / 1000)
  let _gateClockTimer = null
  let _gateRefreshTimer = null

  function gateStatus(r) {
    const ls = r.last_seen || 0
    if (!ls) return { label: 'Never connected', cls: 'gate-st-never' }
    const age = gateNow - ls
    if (age <= 90)  return { label: 'Online',   cls: 'gate-st-online' }
    if (age <= 300) return { label: 'Recent',   cls: 'gate-st-recent' }
    return { label: 'Offline',  cls: 'gate-st-offline' }
  }

  $: gateOverall = relays.length === 0 ? null
    : relays.some(r => (gateNow - (r.last_seen || 0)) <= 90) ? 'online'
    : relays.some(r => r.last_seen && (gateNow - r.last_seen) <= 300) ? 'recent'
    : relays.some(r => r.last_seen) ? 'offline'
    : 'never'

  // ── Account quota helpers ──
  function fmtMB(mb) { return mb >= 1024 ? (mb / 1024).toFixed(1) + ' GB' : (mb ?? 0).toFixed(0) + ' MB' }
  function quotaPct(used, max) { return max > 0 ? Math.min(100, Math.round(used / max * 100)) : null }
  function barColor(p) { return p === null ? 'var(--text-3)' : p >= 100 ? 'var(--red)' : p >= 80 ? 'var(--amber)' : 'var(--green)' }

  // ── Change password state ──
  let pwCurrent = ''
  let pwNew = ''
  let pwConfirm = ''
  let pwChanging = false
  let pwMsg = ''
  let pwErr = ''

  async function changePassword() {
    pwErr = ''; pwMsg = ''
    if (!pwCurrent) { pwErr = 'Enter your current password'; return }
    if (!pwNew) { pwErr = 'Enter a new password'; return }
    if (pwNew !== pwConfirm) { pwErr = 'Passwords do not match'; return }
    pwChanging = true
    try {
      await apiJson('/api/auth/password', {
        method: 'POST',
        body: { current_password: pwCurrent, new_password: pwNew }
      })
      pwMsg = 'Password updated. Other sessions will be logged out.'
      pwCurrent = ''; pwNew = ''; pwConfirm = ''
    } catch (e) { pwErr = e.error || 'Failed to change password' }
    pwChanging = false
  }

  // ── 2FA state ──
  let twofa = null         // { enabled, required, backup_codes_remaining }
  let twofaSetupStep = null  // null | 'qr' | 'confirm' | 'backup'
  let twofaSecret = ''
  let twofaQrPng = ''
  let twofaCode = ''
  let twofaPassword = ''
  let twofaBackupCodes = []
  let twofaLoading = false
  let twofaMsg = ''
  let twofaErr = ''
  let twofaRegenCode = ''
  let twofaRegenLoading = false
  let twofaRegenMsg = ''
  let twofaRegenErr = ''
  let twofaDisableCode = ''
  let twofaDisablePassword = ''
  let twofaDisableLoading = false
  let twofaDisableErr = ''
  let twofaDisableExpanded = false

  async function load2fa() {
    try { twofa = await apiJson('/api/auth/totp/status') } catch { twofa = null }
  }

  async function begin2faSetup(reissue = false) {
    twofaLoading = true; twofaErr = ''; twofaMsg = ''
    try {
      // The server keeps a pending enrolment idempotent: calling setup again
      // returns the same secret so an already-scanned QR keeps working. If the
      // operator explicitly wants a brand-new key (phone replaced before
      // confirming), reEnrol2fa() clears the pending row first.
      const r = await apiJson('/api/auth/totp/setup', { method: 'POST', body: {} })
      twofaSecret = r.secret
      twofaQrPng = r.qr_png
      twofaSetupStep = 'qr'
    } catch (e) {
      twofaErr = e.error || 'Setup failed'
      if (e.code === 'totp_already_enabled') await load2fa()
      // A stale pending row from an older version can block setup; show the
      // "start over" button whenever setup fails.
      twofaSetupStep = null
    }
    twofaLoading = false
  }

  async function reEnrol2fa() {
    twofaLoading = true; twofaErr = ''
    try {
      // Requires an active session + current password? The disable/recover path
      // handles that; for a not-yet-enabled pending row we can simply discard it.
      await apiJson('/api/auth/totp/pending', { method: 'DELETE' })
      await load2fa()
      await begin2faSetup()
    } catch (e) { twofaErr = e.error || 'Could not restart setup' }
    twofaLoading = false
  }

  async function confirm2faSetup() {
    if (!twofaCode.trim()) return
    twofaLoading = true; twofaErr = ''
    try {
      const r = await apiJson('/api/auth/totp/enable', { method: 'POST', body: { code: twofaCode.trim() } })
      twofaBackupCodes = r.backup_codes || []
      twofaSetupStep = 'backup'
      twofaCode = ''
      await load2fa()
    } catch (e) { twofaErr = e.error || 'Invalid code' }
    twofaLoading = false
  }

  async function disable2fa() {
    if (!twofaDisableCode.trim() || !twofaDisablePassword.trim()) return
    twofaDisableLoading = true; twofaDisableErr = ''
    try {
      await apiJson('/api/auth/totp/disable', {
        method: 'POST',
        body: { code: twofaDisableCode, password: twofaDisablePassword }
      })
      twofaSetupStep = null
      twofaDisableExpanded = false
      twofaDisableCode = ''
      twofaDisablePassword = ''
      await load2fa()
    } catch (e) { twofaDisableErr = e.error || 'Failed' }
    twofaDisableLoading = false
  }

  async function regen2faCodes() {
    if (!twofaRegenCode.trim()) return
    twofaRegenLoading = true; twofaRegenErr = ''; twofaRegenMsg = ''; twofaBackupCodes = []
    try {
      const r = await apiJson('/api/auth/totp/backup-codes/regenerate', {
        method: 'POST', body: { code: twofaRegenCode }
      })
      twofaBackupCodes = r.backup_codes || []
      twofaRegenCode = ''
      twofaRegenMsg = 'New codes generated. Save them now.'
      await load2fa()
    } catch (e) { twofaRegenErr = e.error || 'Failed' }
    twofaRegenLoading = false
  }

  onMount(async () => {
    try {
      me = await apiJson('/api/auth/me')
      authUser.set(me)
    } catch {}
    await loadNotifConfigs()
    await loadDomain()
    await loadRelays()
    await loadApiKeys()
    await load2fa()
    try { relayInfo = await apiJson('/api/settings/relay-info') } catch {}
    _gateClockTimer = setInterval(() => { gateNow = Math.floor(Date.now() / 1000) }, 15000)
    _gateRefreshTimer = setInterval(loadRelays, 30000)
  })

  onDestroy(() => {
    if (_gateClockTimer) clearInterval(_gateClockTimer)
    if (_gateRefreshTimer) clearInterval(_gateRefreshTimer)
  })

  async function loadDomain() {
    try {
      const d = await apiJson('/api/settings/domain')
      customDomain = d.domain || ''
      if (d.domain) relayUpstreamHost = d.domain
    } catch {}
    if (relayUpstreamHost === '127.0.0.1') {
      try {
        const r = await apiJson('/api/build/restrictions')
        const h = r.default_host || ''
        if (h) relayUpstreamHost = h
      } catch {}
    }
    if (relayUpstreamHost === '127.0.0.1') {
      try {
        const cfg = await apiJson('/api/admin/server-config')
        if (cfg.server_domain) relayUpstreamHost = cfg.server_domain
      } catch {}
    }
  }

  async function saveDomain() {
    domainSaving = true; domainMsg = ''
    try {
      const r = await apiJson('/api/settings/domain', {
        method: 'POST', body: { domain: customDomain }
      })
      domainMsg = r.domain ? `Domain set: ${r.domain}` : 'Domain cleared'
    } catch (e) { domainMsg = e.error || 'Failed' }
    domainSaving = false
  }

  async function loadNotifConfigs() {
    try {
      const res = await api('/api/auth/me')
      if (res.ok) {
        const data = await res.json()
        me = data
        const nc = data.notification_configs || {}
        if (nc.discord) {
          discordEnabled = true
          discordGuildId = nc.discord.guild_id || ''
          discordCategoryId = nc.discord.category_id || ''
          discordMemberId = nc.discord.discord_member_id || ''
        }
        if (nc.telegram) {
          telegramEnabled = true
          telegramChatId = nc.telegram.chat_id || ''
        }
      }
    } catch {}
  }

  async function saveDiscord() {
    saving = true; error = ''; saved = ''
    try {
      if (discordEnabled) {
        await apiJson('/api/settings/notifications', {
          method: 'POST',
          body: { type: 'discord', config: { guild_id: discordGuildId, category_id: discordCategoryId, discord_member_id: discordMemberId, username: me?.username || '' } }
        })
      } else {
        await apiJson('/api/settings/notifications/discord', { method: 'DELETE' })
      }
      saved = 'Discord settings saved'
    } catch (e) { error = e.error || 'Failed to save' }
    saving = false
  }

  async function saveTelegram() {
    saving = true; error = ''; saved = ''
    try {
      if (telegramEnabled) {
        await apiJson('/api/settings/notifications', {
          method: 'POST',
          body: { type: 'telegram', config: { chat_id: telegramChatId } }
        })
      } else {
        await apiJson('/api/settings/notifications/telegram', { method: 'DELETE' })
      }
      saved = 'Telegram settings saved'
    } catch (e) { error = e.error || 'Failed to save' }
    saving = false
  }

  async function loadRelays() {
    try { relays = (await apiJson('/api/relay/list')).relays || [] } catch { relays = [] }
  }

  async function buildRelay() {
    relayBuilding = true; relayMsg = ''; relayError = ''; relayWarning = ''
    try {
      const body = {
        target_os: relayOs, target_arch: relayArch, listen_port: relayPort,
        upstream_port: relayUpstreamPort, http_port: relayHttpPort || 0,
        transports: relayTransports,
        dns_port: relayTransports.includes('dns') ? relayDnsPort : 0,
        smb_port: relayTransports.includes('smb') ? relaySmbPort : 0,
        icmp_enabled: relayTransports.includes('icmp'),
      }
      if (relayUpstreamHost.trim()) body.upstream_host = relayUpstreamHost.trim()
      const res = await apiJson('/api/relay/generate', { method: 'POST', body })
      let portInfo = res.listen_port ? `TCP :${res.listen_port}` : ''
      if (res.http_port) portInfo += `${portInfo ? ', ' : ''}HTTPS :${res.http_port}`
      relayMsg = `Gate built (${(res.size / 1024).toFixed(0)} KB) — ${res.transports.join(', ').toUpperCase()}${portInfo ? ` — ${portInfo}` : ''}`
      if (res.warning) relayWarning = res.warning
      await loadRelays()
    } catch (e) { relayError = e.error || 'Build failed' }
    relayBuilding = false
  }

  async function downloadRelay(r) {
    try {
      await fetchDownload(`/api/relay/download/${r.build_id}/${r.filename}`, r.filename)
    } catch (e) { console.error('Relay download failed', e) }
  }

  async function deleteRelay(r) {
    try {
      await apiJson(`/api/relay/${r.build_id}`, { method: 'DELETE' })
      await loadRelays()
    } catch {}
  }

  // ── Timezone ──
  const TIMEZONES = Intl.supportedValuesOf ? Intl.supportedValuesOf('timeZone') : []
  let userTimezone = localStorage.getItem('grvkt_tz') || Intl.DateTimeFormat().resolvedOptions().timeZone
  function saveTimezone() {
    try { localStorage.setItem('grvkt_tz', userTimezone) } catch {}
    saved = 'Timezone saved — takes effect on next page load.'
    setTimeout(() => saved = '', 3000)
  }

  // ── Active sessions (JWT) ──
  let activeSessions = []
  let activeSessionsLoading = false
  let invalidateAllMsg = ''
  async function loadActiveSessions() {
    activeSessionsLoading = true
    try { activeSessions = await apiJson('/api/auth/sessions') } catch { activeSessions = [] }
    activeSessionsLoading = false
  }
  async function revokeSession(tokenId) {
    try {
      await apiJson(`/api/auth/sessions/${tokenId}`, { method: 'DELETE' })
      activeSessions = activeSessions.filter(s => s.id !== tokenId)
    } catch {}
  }
  async function invalidateAllSessions() {
    if (!confirm('This will log out ALL other sessions. Your current session stays active. Continue?')) return
    try {
      await apiJson('/api/auth/sessions', { method: 'DELETE' })
      invalidateAllMsg = 'All other sessions invalidated.'
      await loadActiveSessions()
      setTimeout(() => invalidateAllMsg = '', 4000)
    } catch (e) { invalidateAllMsg = e?.message || 'Failed' }
  }


</script>


<div class="settings-page">
  <nav class="tab-nav">
    <button class="tab-btn" class:tab-active={activeTab === 'account'}  on:click={() => activeTab = 'account'}>ACCOUNT</button>
    <button class="tab-btn" class:tab-active={activeTab === 'gates'}    on:click={() => activeTab = 'gates'}>GATES</button>
    <button class="tab-btn" class:tab-active={activeTab === 'relays'}   on:click={() => activeTab = 'relays'}>RELAYS</button>
    <button class="tab-btn" class:tab-active={activeTab === 'security'} on:click={() => activeTab = 'security'}>SECURITY</button>
    <button class="tab-btn" class:tab-active={activeTab === 'apikeys'}  on:click={() => activeTab = 'apikeys'}>API KEYS</button>
    <button class="tab-btn" class:tab-active={activeTab === 'sessions'} on:click={() => { activeTab = 'sessions'; loadActiveSessions() }}>SESSIONS</button>
  </nav>

  <div class="settings-content">

    <!-- ═══ ACCOUNT ═══ -->
    {#if activeTab === 'account'}
      {#if me}
        <div class="acct-card">
          <div class="acct-title">ACCOUNT</div>
          <div class="acct-grid">
            <div class="acct-row">
              <span class="acct-label">USERNAME</span>
              <span class="acct-val">{me.username}</span>
            </div>
            <div class="acct-row">
              <span class="acct-label">ROLE</span>
              <span class="acct-val" class:role-admin={me.role !== 'user'}>{me.role.toUpperCase()}</span>
            </div>
            <div class="acct-row">
              <span class="acct-label">LICENSE</span>
              <span class="acct-val">
                {me.license?.tier || 'NONE'}&ensp;<span class="acct-badge" class:acct-badge-ok={me.license_active} class:acct-badge-bad={!me.license_active && !!me.license}>{me.license_active ? 'ACTIVE' : me.license ? (me.license.revoked ? 'REVOKED' : 'EXPIRED') : 'NONE'}</span>
              </span>
            </div>
            {#if me.license?.expires_at}
            <div class="acct-row">
              <span class="acct-label">EXPIRES</span>
              <span class="acct-val">{new Date(me.license.expires_at * 1000).toLocaleDateString()}</span>
            </div>
            {/if}
            {#if me.created_at}
            <div class="acct-row">
              <span class="acct-label">MEMBER SINCE</span>
              <span class="acct-val">{new Date(me.created_at * 1000).toLocaleDateString()}</span>
            </div>
            {/if}
          </div>

          {#if me.quota}
          <div class="acct-quotas">
            <div class="acct-quota-row">
              <span class="acct-label">BUILDS</span>
              <span class="acct-quota-nums">
                {me.quota.builds_used ?? '—'}{me.quota.max_builds ? ` / ${me.quota.max_builds}` : ' (unlimited)'}
              </span>
              {#if quotaPct(me.quota.builds_used, me.quota.max_builds) !== null}
              <div class="acct-bar-wrap"><div class="acct-bar" style="width:{quotaPct(me.quota.builds_used, me.quota.max_builds)}%;background:{barColor(quotaPct(me.quota.builds_used, me.quota.max_builds))}"></div></div>
              {/if}
            </div>
            <div class="acct-quota-row">
              <span class="acct-label">SESSIONS</span>
              <span class="acct-quota-nums">
                {me.quota.sessions_active ?? '—'} active{me.quota.max_sessions ? ` / ${me.quota.max_sessions}` : ' (unlimited)'}
              </span>
              {#if quotaPct(me.quota.sessions_active, me.quota.max_sessions) !== null}
              <div class="acct-bar-wrap"><div class="acct-bar" style="width:{quotaPct(me.quota.sessions_active, me.quota.max_sessions)}%;background:{barColor(quotaPct(me.quota.sessions_active, me.quota.max_sessions))}"></div></div>
              {/if}
            </div>
            {#if me.quota.max_api_calls_per_day > 0}
            <div class="acct-quota-row">
              <span class="acct-label">API / DAY</span>
              <span class="acct-quota-nums">
                {me.quota.api_calls_today ?? '—'} / {me.quota.max_api_calls_per_day}
              </span>
              {#if quotaPct(me.quota.api_calls_today, me.quota.max_api_calls_per_day) !== null}
              <div class="acct-bar-wrap"><div class="acct-bar" style="width:{quotaPct(me.quota.api_calls_today, me.quota.max_api_calls_per_day)}%;background:{barColor(quotaPct(me.quota.api_calls_today, me.quota.max_api_calls_per_day))}"></div></div>
              {/if}
            </div>
            {/if}
          </div>
          {/if}
        </div>
      {/if}

      <!-- Email -->
      <div class="section">
        <h3 class="section-title">EMAIL ADDRESS</h3>
        <p class="section-desc">Used for password reset and optional verification. Not shown to other users.</p>
        {#if me?.email}
          <div class="email-status">
            <span class="email-addr">{me.email}</span>
            {#if me.email_verified}
              <span class="email-badge email-verified">VERIFIED</span>
            {:else}
              <span class="email-badge email-unverified">UNVERIFIED</span>
              <button class="settings-btn" style="margin-left:8px" on:click={resendVerify} disabled={emailResendLoading}>
                {emailResendLoading ? 'Sending…' : 'Resend link'}
              </button>
            {/if}
          </div>
        {/if}
        <div class="pw-form" style="margin-top:{me?.email ? '12px' : '0'}">
          <div class="pw-field">
            <label class="pw-label">{me?.email ? 'Change email' : 'Add email address'}</label>
            <input type="email" class="settings-input" bind:value={emailInput}
              placeholder={me?.email || 'you@example.com'} />
          </div>
          <div class="pw-field">
            <label class="pw-label">Confirm password</label>
            <input type="password" class="settings-input" bind:value={emailPassword}
              placeholder="Your current password" />
          </div>
          <button class="settings-btn" on:click={saveEmail} disabled={emailSaving || !emailInput.includes('@')}>
            {emailSaving ? 'Saving…' : me?.email ? 'UPDATE EMAIL' : 'ADD EMAIL'}
          </button>
        </div>
        {#if emailMsg}<p class="saved-msg">{emailMsg}</p>{/if}
      </div>

      <div class="section">
        <h3 class="section-title">CHANGE PASSWORD</h3>
        <p class="section-desc">Update your password. All other active sessions will be logged out immediately.</p>
        <div class="pw-form">
          <div class="pw-field">
            <label class="pw-label">Current password</label>
            <input type="password" bind:value={pwCurrent} autocomplete="current-password"
              class="settings-input" placeholder="••••••••"
              on:keydown={e => e.key === 'Enter' && changePassword()} />
          </div>
          <div class="pw-field">
            <label class="pw-label">New password</label>
            <input type="password" bind:value={pwNew} autocomplete="new-password"
              class="settings-input" placeholder="••••••••"
              on:keydown={e => e.key === 'Enter' && changePassword()} />
          </div>
          <div class="pw-field">
            <label class="pw-label">Confirm new password</label>
            <input type="password" bind:value={pwConfirm} autocomplete="new-password"
              class="settings-input" class:pw-mismatch={pwConfirm && pwNew !== pwConfirm}
              placeholder="••••••••"
              on:keydown={e => e.key === 'Enter' && changePassword()} />
            {#if pwConfirm && pwNew !== pwConfirm}
              <span class="pw-hint-err">Passwords do not match</span>
            {/if}
          </div>
          <button class="save-btn" disabled={pwChanging || !pwCurrent || !pwNew || !pwConfirm}
            on:click={changePassword}>
            {pwChanging ? 'Updating…' : 'Change Password'}
          </button>
          {#if pwMsg}<p class="pw-success">{pwMsg}</p>{/if}
          {#if pwErr}<p class="pw-error">{pwErr}</p>{/if}
        </div>
      </div>

      <div class="section">
        <h3 class="section-title">THEME</h3>
        <p class="section-desc">Choose your color scheme. Changes apply instantly.</p>
        <div class="theme-grid">
          {#each THEMES as t}
            <button
              class="theme-card"
              class:theme-card-active={$theme === t.id}
              on:click={() => setTheme(t.id)}
              title={t.desc}
            >
              <div class="theme-preview" style="background:{t.bg}">
                <div class="theme-preview-bar" style="background:{t.accent}"></div>
                <div class="theme-preview-dots">
                  <span style="background:{t.text};opacity:0.8"></span>
                  <span style="background:{t.text};opacity:0.45"></span>
                  <span style="background:{t.text};opacity:0.22"></span>
                </div>
                {#if !t.dark}
                  <span class="theme-light-tag">LIGHT</span>
                {/if}
              </div>
              <div class="theme-card-label">
                <span class="theme-name">{t.name}</span>
                {#if $theme === t.id}
                  <span class="theme-active-dot"></span>
                {/if}
              </div>
              <div class="theme-desc">{t.desc}</div>
            </button>
          {/each}
        </div>
      </div>

      <div class="section">
        <h3 class="section-title">TIMEZONE</h3>
        <p class="section-desc">Sets how timestamps are displayed throughout the interface. Stored locally in your browser.</p>
        <div class="field-row" style="align-items:center;gap:0.75rem">
          <label style="min-width:80px;font-family:var(--mono);font-size:0.65rem;color:var(--text-3)">TIMEZONE</label>
          {#if TIMEZONES.length > 0}
            <select bind:value={userTimezone} style="font-family:var(--mono);font-size:0.72rem;background:var(--bg-2);border:1px solid var(--border);border-radius:4px;color:var(--text);padding:0.3rem 0.5rem;max-width:320px">
              {#each TIMEZONES as tz}
                <option value={tz}>{tz}</option>
              {/each}
            </select>
          {:else}
            <input type="text" bind:value={userTimezone} placeholder="e.g. America/New_York" style="font-family:var(--mono);font-size:0.72rem;max-width:280px" />
          {/if}
          <button class="save-btn" style="padding:0.3rem 0.8rem" on:click={saveTimezone}>Save</button>
        </div>
        {#if saved}<div class="save-ok">{saved}</div>{/if}
      </div>

      <div class="section">
        <button class="logout-btn" on:click={logout}>LOGOUT</button>
      </div>
    {/if}

    <!-- ═══ SESSIONS ═══ -->
    {#if activeTab === 'sessions'}
      <div class="section" style="border-top:none;padding-top:0">
        <h3 class="section-title">ACTIVE SESSIONS</h3>
        <p class="section-desc">These are your current login sessions (JWT tokens). Revoke any that look unfamiliar.</p>
        <div style="display:flex;align-items:center;gap:0.75rem;margin-bottom:1rem">
          <button class="save-btn" on:click={loadActiveSessions} disabled={activeSessionsLoading}>
            {activeSessionsLoading ? 'Loading…' : 'Refresh'}
          </button>
          <button class="save-btn tbtn-warn" on:click={invalidateAllSessions}>Invalidate All Other Sessions</button>
          {#if invalidateAllMsg}<span style="font-family:var(--mono);font-size:0.7rem;color:var(--green)">{invalidateAllMsg}</span>{/if}
        </div>
        {#if activeSessions.length === 0 && !activeSessionsLoading}
          <div class="empty-msg padded">No session data. This may require a backend endpoint at /api/auth/sessions.</div>
        {:else}
          <div class="active-sess-list">
            {#each activeSessions as s}
              <div class="active-sess-row">
                <div class="active-sess-info">
                  <span class="active-sess-id">{s.id || s.jti || '—'}</span>
                  <span class="active-sess-meta">
                    {#if s.created_at}Created: {new Date(s.created_at * 1000).toLocaleString()}{/if}
                    {#if s.last_used_at} · Last used: {new Date(s.last_used_at * 1000).toLocaleString()}{/if}
                    {#if s.ip} · IP: {s.ip}{/if}
                    {#if s.current}<span class="active-sess-current">CURRENT</span>{/if}
                  </span>
                </div>
                {#if !s.current}
                  <button class="tbtn-warn tbtn" on:click={() => revokeSession(s.id || s.jti)}>Revoke</button>
                {/if}
              </div>
            {/each}
          </div>
        {/if}
      </div>
    {/if}

    <!-- ═══ GATES ═══ -->
    {#if activeTab === 'gates'}
      <div class="section" style="border-top:none;padding-top:0">
        <h3 class="section-title">CUSTOM DOMAIN</h3>
        <p class="section-desc">Optional. Set a domain that points to your gate. This pre-fills the host field when building implants. For local testing, leave empty and set the host manually in the Build page.</p>
        <div class="field-row">
          <label>Domain or IP (e.g. updates.yourdomain.com or your VPS IP)</label>
          <input type="text" bind:value={customDomain} placeholder="updates.yourdomain.com" />
        </div>
        <div class="domain-steps">
          <p>1. Point your domain to the gate (A record or CNAME via Cloudflare)</p>
          <p>2. Or use your server's public IP directly</p>
          <p>3. This becomes the default host when building implants</p>
          <p>4. You can always override the host in the Build page</p>
        </div>
        <button class="save-btn" on:click={saveDomain} disabled={domainSaving}>
          {domainSaving ? 'SAVING...' : 'SAVE DOMAIN'}
        </button>
        {#if domainMsg}<div class="msg-ok">{domainMsg}</div>{/if}
      </div>

      <div class="section">
        <div class="section-title-row">
          <h3 class="section-title">GATE BINARY</h3>
          {#if gateOverall === 'online'}
            <span class="gate-banner gate-banner-online"><span class="gate-banner-dot"></span>Online</span>
          {:else if gateOverall === 'recent'}
            <span class="gate-banner gate-banner-recent"><span class="gate-banner-dot"></span>Recent</span>
          {:else if gateOverall === 'offline'}
            <span class="gate-banner gate-banner-offline"><span class="gate-banner-dot"></span>Offline</span>
          {:else if gateOverall === 'never'}
            <span class="gate-banner gate-banner-never"><span class="gate-banner-dot"></span>Not connected</span>
          {/if}
        </div>
        <p class="section-desc">Build a gate binary. Implants connect to the gate, which authenticates and forwards traffic to the SaaS backend. For same-server setup, set upstream to 127.0.0.1 and use different listen/upstream ports.</p>

        <div class="relay-form">
          <div class="relay-row">
            <div class="field-row">
              <label>Platform</label>
              <select bind:value={relayOs}>
                <option value="linux">Linux</option>
                <option value="windows">Windows</option>
              </select>
            </div>
            <div class="field-row">
              <label>Arch</label>
              <select bind:value={relayArch}>
                <option value="amd64">x64</option>
                <option value="386">x86</option>
                <option value="arm64">ARM64</option>
              </select>
            </div>
            <div class="field-row">
              <label>TCP listen port</label>
              <input type="number" bind:value={relayPort} min="1" max="65535" style="width:80px" />
            </div>
          </div>
          <div class="relay-row">
            <div class="field-row">
              <label>Upstream host (SaaS address)</label>
              <input type="text" bind:value={relayUpstreamHost} placeholder="127.0.0.1" style="width:160px" />
            </div>
            <div class="field-row">
              <label>Upstream port</label>
              <input type="number" bind:value={relayUpstreamPort} min="1" max="65535" style="width:80px" />
            </div>
            <div class="field-row">
              <label>HTTPS listen port</label>
              <input type="number" bind:value={relayHttpPort} min="0" max="65535" style="width:80px" placeholder="0" />
            </div>
          </div>

          <div class="relay-row">
            <div class="field-row" style="flex:1">
              <label>TRANSPORT MODES</label>
              <div class="multi-row">
                {#each ['tcp', 'http', 'dns', 'icmp', 'smb'] as tr}
                  {@const checked = relayTransports.includes(tr)}
                  <label class="multi-item" class:checked>
                    <input type="checkbox" {checked} on:change={() => {
                      if (checked) relayTransports = relayTransports.filter(t => t !== tr)
                      else relayTransports = [...relayTransports, tr]
                    }} />
                    {tr === 'http' ? 'HTTPS' : tr.toUpperCase()}
                  </label>
                {/each}
              </div>
            </div>
          </div>
          {#if relayTransports.includes('dns')}
          <div class="relay-row">
            <div class="field-row">
              <label>DNS listen port</label>
              <input type="number" bind:value={relayDnsPort} min="1" max="65535" style="width:80px" />
            </div>
          </div>
          {/if}
          {#if relayTransports.includes('smb')}
          <div class="relay-row">
            <div class="field-row">
              <label>SMB listen port</label>
              <input type="number" bind:value={relaySmbPort} min="1" max="65535" style="width:80px" />
            </div>
          </div>
          {/if}

          <p class="relay-hint">TCP listen port is for TCP/ICMP/DNS implants. HTTPS listen port is for HTTPS/WS implants, and it serves TLS (0 = same as TCP port).</p>
          <p class="relay-hint">Upstream = where gate forwards to the SaaS. Local default: 127.0.0.1:8000. For cloudflare tunnels or public domains, set host only — port auto-defaults to 443. ICMP and DNS need root.</p>
          <button class="save-btn" on:click={buildRelay} disabled={relayBuilding}>
            {relayBuilding ? 'BUILDING...' : 'BUILD GATE'}
          </button>
        </div>
        {#if relayMsg}<div class="msg-ok">{relayMsg}</div>{/if}
        {#if relayWarning}<div class="msg-warn">{relayWarning}</div>{/if}
        {#if relayError}<div class="msg-err">{relayError}</div>{/if}

        <div class="relay-steps">
          <p>1. Configure ports and transports, then build the gate</p>
          {#if relayOs === 'windows'}
          <p>2. Run the gate: <code>grevikt-gate.exe</code> — or install as a Windows service (run as Administrator): <code>grevikt-gate.exe --install-service</code> then <code>sc start grevikt-gate</code></p>
          {:else}
          <p>2. Run the gate: <code>chmod +x grevikt-gate && sudo ./grevikt-gate</code> — or install as a systemd service: <code>sudo ./grevikt-gate --install-service</code></p>
          {/if}
          <p>3. In Build page, set gate host to this machine's IP and port to the gate's TCP port and its HTTPS port</p>
          <p>4. Same-server: upstream 127.0.0.1:8000, gate listens on a different port (e.g. 443 or 4443)</p>
        </div>

        {#if relays.length > 0}
          <div class="relay-list">
            {#each relays as r}
              {@const st = gateStatus(r)}
              <div class="relay-item">
                <span class="gate-st-dot {st.cls}" title={st.label}></span>
                <span class="relay-name">{r.filename}</span>
                <span class="relay-size">{(r.size / 1024).toFixed(0)} KB</span>
                <span class="relay-transports">{(r.transports || []).join(', ').toUpperCase()}</span>
                <span class="relay-date">{new Date(r.created_at * 1000).toLocaleDateString()}</span>
                {#if r.gate_token}<span class="relay-token" title="Gate token (truncated)">{r.gate_token}</span>{/if}
                <span class="gate-st-label {st.cls}">{st.label}</span>
                {#if r.last_seen}
                  <span class="gate-st-age" title={new Date(r.last_seen * 1000).toLocaleString()}>
                    {gateNow - r.last_seen < 60 ? 'just now'
                      : gateNow - r.last_seen < 3600 ? Math.floor((gateNow - r.last_seen) / 60) + 'm ago'
                      : Math.floor((gateNow - r.last_seen) / 3600) + 'h ago'}
                  </span>
                {/if}
                <button class="dl-btn" on:click={() => downloadRelay(r)}>DOWNLOAD</button>
                <button class="del-btn" on:click={() => deleteRelay(r)}>X</button>
              </div>
            {/each}
          </div>
        {:else}
          <p class="ak-empty" style="margin-top:0.8rem">No gates built yet.</p>
        {/if}
      </div>
    {/if}

    <!-- ═══ RELAYS ═══ -->
    {#if activeTab === 'relays'}
      <div class="section" style="border-top:none;padding-top:0">
        <h3 class="section-title">DISCORD RELAY</h3>
        <p class="section-desc">Add the Grevikt bot to your own Discord server, then paste your server ID below. Session events, screenshots, credentials, and files will be forwarded to your server automatically.</p>
        {#if relayInfo.discord_invite}
          <a class="relay-invite-link" href={relayInfo.discord_invite} target="_blank" rel="noreferrer">
            + Add bot to your Discord server ↗
          </a>
        {/if}
        <label class="chk">
          <input type="checkbox" bind:checked={discordEnabled} />
          Enable Discord relay
        </label>
        {#if discordEnabled}
          <div class="field-row">
            <label>Server ID (Guild ID) — right-click your server icon → Copy Server ID (leave empty to use the default Grevikt server)</label>
            <input type="text" bind:value={discordGuildId} placeholder="e.g. 1234567890123456789 — empty = default server" />
          </div>
          <div class="field-row">
            <label>Your Discord User ID — right-click your name → Copy User ID (optional, for channel permissions)</label>
            <input type="text" bind:value={discordMemberId} placeholder="e.g. 9876543210987654321" />
          </div>
          <div class="field-row">
            <label>Category ID (optional — bot creates one automatically if empty)</label>
            <input type="text" bind:value={discordCategoryId} placeholder="e.g. 1234567890123456789" />
          </div>
        {/if}
        <button class="save-btn" on:click={saveDiscord} disabled={saving}>SAVE DISCORD</button>
        {#if saved && saved.includes('Discord')}<div class="msg-ok">{saved}</div>{/if}
        {#if error}<div class="msg-err">{error}</div>{/if}
      </div>

      <div class="section">
        <h3 class="section-title">TELEGRAM RELAY</h3>
        <p class="section-desc">Implant data will be forwarded to your Telegram chat.</p>
        {#if relayInfo.telegram_username}
          <p class="relay-bot-hint">
            Message <a href="https://t.me/{relayInfo.telegram_username}" target="_blank" rel="noreferrer">@{relayInfo.telegram_username}</a> on Telegram and send <code>/start</code> — the bot replies with your Chat ID.
          </p>
        {/if}
        <label class="chk">
          <input type="checkbox" bind:checked={telegramEnabled} />
          Enable Telegram relay
        </label>
        {#if telegramEnabled}
          <div class="field-row">
            <label>Chat ID (get it by messaging the bot above with /start)</label>
            <input type="text" bind:value={telegramChatId} placeholder="e.g. -1001234567890" />
          </div>
        {/if}
        <button class="save-btn" on:click={saveTelegram} disabled={saving}>SAVE TELEGRAM</button>
        {#if saved && saved.includes('Telegram')}<div class="msg-ok">{saved}</div>{/if}
        {#if error}<div class="msg-err">{error}</div>{/if}
      </div>
    {/if}

    <!-- ═══ SECURITY ═══ -->
    {#if activeTab === 'security'}
      <div class="section" style="border-top:none;padding-top:0">
        <h3 class="section-title">TWO-FACTOR AUTHENTICATION</h3>
        {#if twofa === null}
          <p class="section-desc">Loading...</p>
        {:else if twofa.required && !twofa.enabled}
          <div class="twofa-required-warn">
            2FA is mandatory for your account role. You will be required to set it up on next login.
          </div>
        {:else if !twofa.enabled}
          <p class="section-desc">Add an extra layer of security to your account with an authenticator app.</p>

          {#if !twofaSetupStep}
            <button class="save-btn" on:click={() => begin2faSetup()} disabled={twofaLoading}>
              {twofaLoading ? 'Loading...' : 'SET UP 2FA'}
            </button>
            {#if twofaErr}
              <div class="twofa-err">{twofaErr}</div>
              <button class="cancel-btn" on:click={reEnrol2fa} disabled={twofaLoading}
                style="margin-top:0.5rem">
                Discard old setup &amp; start over with a new key
              </button>
            {/if}

          {:else if twofaSetupStep === 'qr'}
            <p class="twofa-step-label">Scan this QR code with your authenticator app (Google Authenticator, Authy, etc.).</p>
            <div class="twofa-qr-wrap">
              <img class="twofa-qr" src="data:image/png;base64,{twofaQrPng}" alt="2FA QR code" />
            </div>
            <p class="twofa-manual-label">Manual entry key:</p>
            <code class="twofa-secret">{twofaSecret}</code>
            <button class="save-btn" style="margin-top:1rem" on:click={() => { twofaSetupStep = 'confirm'; twofaCode = '' }}>
              I've scanned it →
            </button>
            <button class="cancel-btn" on:click={() => { twofaSetupStep = null; twofaSecret = ''; twofaQrPng = '' }}>Cancel</button>
            <button class="cancel-btn" on:click={reEnrol2fa} disabled={twofaLoading}>Generate a new key</button>

          {:else if twofaSetupStep === 'confirm'}
            <p class="twofa-step-label">Enter the 6-digit code from your authenticator app to verify and enable 2FA.</p>
            <div class="field-row">
              <label>Authenticator code</label>
              <input type="text" bind:value={twofaCode} placeholder="000000" maxlength="6" autocomplete="one-time-code" spellcheck="false" />
            </div>
            <button class="save-btn" on:click={confirm2faSetup} disabled={twofaLoading || !twofaCode.trim()}>
              {twofaLoading ? 'Confirming...' : 'ENABLE 2FA'}
            </button>
            <button class="cancel-btn" on:click={() => twofaSetupStep = 'qr'}>← Back</button>
            {#if twofaErr}<div class="twofa-err">{twofaErr}</div>{/if}

          {:else if twofaSetupStep === 'backup'}
            <div class="twofa-backup-notice">
              <strong>2FA enabled.</strong> Save these backup codes — each can only be used once and they won't be shown again.
            </div>
            <div class="twofa-backup-grid">
              {#each twofaBackupCodes as c}
                <code class="twofa-backup-code">{c}</code>
              {/each}
            </div>
            <button class="save-btn" on:click={() => { twofaSetupStep = null; twofaBackupCodes = [] }}>
              I've saved my codes — Done
            </button>
          {/if}

        {:else}
          <div class="twofa-enabled-row">
            <span class="twofa-enabled-badge">2FA ENABLED</span>
            <span class="twofa-backup-count">
              {twofa.backup_codes_remaining} backup code{twofa.backup_codes_remaining !== 1 ? 's' : ''} remaining
            </span>
          </div>

          <div class="twofa-subsection">
            <h4 class="twofa-sub-title">Regenerate Backup Codes</h4>
            <p class="section-desc" style="margin-bottom:0.5rem">Old codes are invalidated immediately. Enter your current TOTP code to confirm.</p>
            {#if twofaBackupCodes.length && twofaRegenMsg}
              <div class="twofa-backup-grid" style="margin-bottom:0.5rem">
                {#each twofaBackupCodes as c}
                  <code class="twofa-backup-code">{c}</code>
                {/each}
              </div>
            {/if}
            {#if twofaRegenMsg}<div class="twofa-ok">{twofaRegenMsg}</div>{/if}
            {#if twofaRegenErr}<div class="twofa-err">{twofaRegenErr}</div>{/if}
            <div class="field-row">
              <label>Authenticator code</label>
              <input type="text" bind:value={twofaRegenCode} placeholder="000000" maxlength="6" autocomplete="one-time-code" spellcheck="false" />
            </div>
            <button class="save-btn tbtn-warn" on:click={regen2faCodes}
              disabled={twofaRegenLoading || !twofaRegenCode.trim()}>
              {twofaRegenLoading ? 'Regenerating...' : 'REGENERATE BACKUP CODES'}
            </button>
          </div>

          {#if !twofa.required}
            <div class="twofa-subsection">
              <h4 class="twofa-sub-title">Disable 2FA</h4>
              {#if !twofaDisableExpanded}
                <button class="cancel-btn" on:click={() => twofaDisableExpanded = true}>Disable 2FA</button>
              {:else}
                <p class="section-desc" style="margin-bottom:0.5rem">Enter your TOTP code and password to confirm.</p>
                <div class="field-row">
                  <label>Authenticator code</label>
                  <input type="text" bind:value={twofaDisableCode} placeholder="000000" maxlength="6" autocomplete="one-time-code" spellcheck="false" />
                </div>
                <div class="field-row">
                  <label>Current password</label>
                  <input type="password" bind:value={twofaDisablePassword} autocomplete="current-password" />
                </div>
                {#if twofaDisableErr}<div class="twofa-err">{twofaDisableErr}</div>{/if}
                <div class="twofa-disable-actions">
                  <button class="save-btn tbtn-danger" on:click={disable2fa}
                    disabled={twofaDisableLoading || !twofaDisableCode.trim() || !twofaDisablePassword.trim()}>
                    {twofaDisableLoading ? 'Disabling...' : 'CONFIRM DISABLE 2FA'}
                  </button>
                  <button class="cancel-btn" on:click={() => { twofaDisableExpanded = false; twofaDisableCode = ''; twofaDisablePassword = ''; twofaDisableErr = '' }}>Cancel</button>
                </div>
              {/if}
            </div>
          {/if}
        {/if}
      </div>
    {/if}

    <!-- ═══ TEAM ═══ -->
    <!-- ═══ API KEYS ═══ -->
    {#if activeTab === 'apikeys'}
      <div class="section" style="border-top:none;padding-top:0">
        <h3 class="section-title">API KEYS</h3>
        <p class="section-desc">Create long-lived keys to authenticate API calls without a session. Prefix your HTTP requests with <code class="ic">Authorization: Bearer gvk_...</code>. The key is only shown once — copy it immediately after creation.</p>

        <div class="ak-form">
          <div class="field-row">
            <label>Key name</label>
            <input type="text" bind:value={apiKeyName} placeholder="e.g. automation, ci-script" maxlength="64" />
          </div>
          <div class="field-row">
            <label>Scopes — leave empty to allow all</label>
            <div class="multi-row">
              {#each SCOPES as scope}
                {@const on = apiKeyScopes.includes(scope)}
                <label class="multi-item" class:checked={on}>
                  <input type="checkbox" checked={on} on:change={() => {
                    if (on) apiKeyScopes = apiKeyScopes.filter(s => s !== scope)
                    else apiKeyScopes = [...apiKeyScopes, scope]
                  }} />
                  {scope}
                </label>
              {/each}
            </div>
          </div>
          <div class="field-row">
            <label>Expires in days — leave empty for no expiry</label>
            <input type="number" bind:value={apiKeyExpireDays} placeholder="e.g. 90" min="1" style="width:100px" />
          </div>
          <button class="save-btn" on:click={createApiKey} disabled={apiKeyCreating || !apiKeyName.trim()}>
            {apiKeyCreating ? 'CREATING...' : 'CREATE KEY'}
          </button>
          {#if apiKeyErr}<div class="msg-err">{apiKeyErr}</div>{/if}
        </div>

        {#if newKeyValue}
          <div class="ak-reveal">
            <div class="ak-reveal-label">NEW KEY — copy now, it will not be shown again</div>
            <div class="ak-reveal-key">{newKeyValue}</div>
            <button class="save-btn" on:click={() => { navigator.clipboard?.writeText(newKeyValue); apiKeyMsg = 'Copied!' }}>COPY</button>
            {#if apiKeyMsg}<span class="msg-ok" style="margin-left:0.6rem">{apiKeyMsg}</span>{/if}
          </div>
        {/if}

        {#if apiKeys.length > 0}
          {#if apiKeysSelected.size > 0}
          <div class="ak-bulk-bar">
            <span class="ak-bulk-count">{apiKeysSelected.size} selected</span>
            <button class="del-btn" on:click={() => bulkApiKeysAction('revoke')} disabled={apiKeysBulkRunning}>REVOKE</button>
            <button class="del-btn del-btn-hard" on:click={() => { if(confirm(`Delete ${apiKeysSelected.size} key(s)?`)) bulkApiKeysAction('delete') }} disabled={apiKeysBulkRunning}>DELETE</button>
            <button class="del-btn" on:click={() => apiKeysSelected = new Set()}>CLEAR</button>
          </div>
          {/if}
          <div class="ak-list">
            {#each apiKeys as k}
              <div class="ak-item" class:ak-revoked={k.revoked} class:ak-selected={apiKeysSelected.has(k.id)}>
                <div class="ak-row">
                  <input type="checkbox" checked={apiKeysSelected.has(k.id)} on:change={(e) => { if(e.target.checked) apiKeysSelected.add(k.id); else apiKeysSelected.delete(k.id); apiKeysSelected = apiKeysSelected }} style="cursor:pointer;margin-right:4px" />
                  <span class="ak-name">{k.name}</span>
                  <span class="ak-prefix">{k.prefix}…</span>
                  {#if k.scopes?.length}
                    <span class="ak-scopes">{k.scopes.join(', ')}</span>
                  {:else}
                    <span class="ak-scopes ak-all">all scopes</span>
                  {/if}
                  {#if k.expires_at}
                    <span class="ak-exp" class:ak-exp-soon={k.expires_at - Date.now()/1000 < 86400*7}>
                      exp {new Date(k.expires_at * 1000).toLocaleDateString()}
                    </span>
                  {:else}
                    <span class="ak-exp">no expiry</span>
                  {/if}
                  {#if k.last_used_at}
                    <span class="ak-used">last used {new Date(k.last_used_at * 1000).toLocaleDateString()}</span>
                  {:else}
                    <span class="ak-used">never used</span>
                  {/if}
                  {#if k.revoked}
                    <span class="ak-revoked-badge">REVOKED</span>
                  {:else}
                    <button class="del-btn" on:click={() => revokeApiKey(k.id)}>REVOKE</button>
                  {/if}
                  <button class="del-btn del-btn-hard" on:click={() => deleteApiKey(k.id)}>DELETE</button>
                </div>
              </div>
            {/each}
          </div>
        {:else}
          <p class="ak-empty">No API keys yet.</p>
        {/if}
      </div>
    {/if}

  </div>
</div>

<style>
  .settings-page {
    flex: 1;
    overflow-y: auto;
    display: flex;
    flex-direction: column;
  }
  .tab-nav {
    display: flex;
    gap: 0;
    border-bottom: 1px solid var(--border);
    padding: 0 2rem;
    flex-shrink: 0;
    overflow-x: auto;
  }
  .tab-btn {
    font-family: var(--mono);
    font-size: 0.64rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--text-3);
    background: none;
    border: none;
    border-bottom: 2px solid transparent;
    padding: 0.7rem 1rem;
    cursor: pointer;
    white-space: nowrap;
    transition: color 0.12s, border-color 0.12s;
    margin-bottom: -1px;
  }
  .tab-btn:hover { color: var(--text-2); }
  .tab-active { color: var(--text) !important; border-bottom-color: var(--accent) !important; }
  .settings-content {
    max-width: 600px;
    padding: 1.5rem 2rem;
    flex: 1;
  }
  .acct-card {
    background: var(--bg-3);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 1rem 1.2rem;
    margin-bottom: 1.5rem;
  }
  .acct-title {
    font-family: var(--mono); font-size: 0.6rem; font-weight: 700;
    letter-spacing: 0.12em; color: var(--text-3); margin-bottom: 0.6rem;
  }
  .acct-grid { margin-bottom: 0.8rem }
  .acct-row {
    display: flex; align-items: center; gap: 1rem; padding: 0.2rem 0;
  }
  .acct-label {
    font-family: var(--mono); font-size: 0.62rem; font-weight: 700;
    letter-spacing: 0.08em; color: var(--text-3); width: 100px; flex-shrink: 0;
  }
  .acct-val { font-family: var(--mono); font-size: 0.74rem; color: var(--text) }
  .acct-badge {
    font-size: 0.58rem; font-family: var(--mono); font-weight: 700;
    padding: 1px 6px; border-radius: 3px;
    background: var(--bg-2); border: 1px solid var(--border);
    color: var(--text-3);
  }
  .acct-badge-ok  { color: var(--green); border-color: var(--green) }
  .acct-badge-bad { color: var(--red);   border-color: var(--red) }
  .acct-quotas { border-top: 1px solid var(--border); padding-top: 0.7rem; display: flex; flex-direction: column; gap: 0.45rem }
  .acct-quota-row { display: grid; grid-template-columns: 100px 1fr; align-items: center; gap: 0.5rem }
  .acct-quota-nums { font-family: var(--mono); font-size: 0.68rem; color: var(--text-2); white-space: nowrap }
  .acct-bar-wrap {
    grid-column: 2; height: 4px; background: var(--bg-2);
    border-radius: 2px; overflow: hidden; margin-top: 2px;
  }
  .acct-bar { height: 100%; border-radius: 2px; transition: width 0.3s ease }
  /* legacy selectors still used by 2FA section */
  .info-card {
    background: var(--bg-3); border: 1px solid var(--border);
    border-radius: 8px; padding: 1rem 1.2rem; margin-bottom: 1.5rem;
  }
  .info-row { display: flex; align-items: center; gap: 1rem; padding: 0.3rem 0 }
  .info-label {
    font-family: var(--mono); font-size: 0.65rem; font-weight: 700;
    letter-spacing: 0.1em; color: var(--text-3); width: 80px; flex-shrink: 0;
  }
  .info-val { font-family: var(--mono); font-size: 0.75rem; color: var(--text) }
  .role-admin { color: var(--amber); }
  .active { color: var(--green); }
  .expired { color: var(--red); }
  .pw-form { display: flex; flex-direction: column; gap: 0.75rem; max-width: 360px }
  .pw-field { display: flex; flex-direction: column; gap: 0.25rem }
  .pw-label { font-family: var(--mono); font-size: 0.65rem; color: var(--text-3); font-weight: 700; letter-spacing: 0.06em }
  .settings-input { width: 100% }
  .pw-mismatch { border-color: var(--red) !important }
  .pw-hint-err { font-family: var(--mono); font-size: 0.6rem; color: var(--red) }
  .pw-success { font-family: var(--mono); font-size: 0.68rem; color: var(--green); margin: 0.25rem 0 0 }
  .pw-error { font-family: var(--mono); font-size: 0.68rem; color: var(--red); margin: 0.25rem 0 0 }
  .section {
    margin-bottom: 2rem;
    padding-top: 1rem;
    border-top: 1px solid var(--border);
  }
  .section-title {
    font-family: var(--mono);
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--text-2);
    margin-bottom: 0.4rem;
  }
  .section-desc {
    font-family: var(--mono);
    font-size: 0.68rem;
    color: var(--text-3);
    margin-bottom: 0.8rem;
  }
  .domain-steps {
    margin: 0.6rem 0;
    padding: 0.5rem 0.8rem;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 5px;
  }
  .domain-steps p {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-2);
    padding: 0.15rem 0;
  }
  .field-row {
    margin: 0.6rem 0;
  }
  .field-row label {
    display: block;
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
    margin-bottom: 0.25rem;
    letter-spacing: 0.06em;
  }
  .save-btn {
    margin-top: 0.8rem;
    padding: 0.45rem 1.2rem;
    font-family: var(--mono);
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid var(--border);
    color: var(--text);
    cursor: pointer;
    border-radius: 5px;
    transition: background 0.15s, border-color 0.15s;
  }
  .save-btn:hover:not(:disabled) { background: rgba(255, 255, 255, 0.08); border-color: var(--text-3); }
  .save-btn:disabled { opacity: 0.4; cursor: not-allowed; }
  .logout-btn {
    padding: 0.5rem 1.5rem;
    font-family: var(--mono);
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    background: rgba(192, 64, 64, 0.1);
    border: 1px solid rgba(192, 64, 64, 0.35);
    color: var(--red);
    cursor: pointer;
    border-radius: 5px;
    transition: background 0.15s;
  }
  .logout-btn:hover { background: rgba(192, 64, 64, 0.2); }
  .relay-invite-link {
    display: inline-block;
    font-family: var(--mono);
    font-size: 0.7rem;
    color: var(--accent, #6366f1);
    border: 1px solid rgba(99,102,241,0.35);
    border-radius: 4px;
    padding: 0.3rem 0.75rem;
    margin-bottom: 0.9rem;
    text-decoration: none;
    transition: background 0.12s, border-color 0.12s;
  }
  .relay-invite-link:hover {
    background: rgba(99,102,241,0.1);
    border-color: rgba(99,102,241,0.6);
  }
  .relay-bot-hint {
    font-size: 0.74rem;
    color: var(--text-2);
    margin: 0 0 0.9rem;
    line-height: 1.6;
  }
  .relay-bot-hint a { color: var(--accent, #6366f1); text-decoration: none; }
  .relay-bot-hint a:hover { text-decoration: underline; }
  .relay-bot-hint code {
    background: rgba(255,255,255,0.07);
    padding: 0.1em 0.35em;
    border-radius: 3px;
    font-size: 0.78em;
  }
  .msg-ok {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--green);
    margin-top: 0.5rem;
  }
  .msg-err {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--red);
    margin-top: 0.5rem;
  }
  .msg-warn {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--yellow, #e2b714);
    margin-top: 0.5rem;
  }
  .relay-hint {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-2);
    margin: 0.4rem 0 0.6rem;
  }
  .relay-form { margin: 0.6rem 0; }
  .relay-row {
    display: flex;
    gap: 1rem;
    align-items: flex-end;
    flex-wrap: wrap;
  }
  .relay-steps {
    margin: 0.8rem 0;
    padding: 0.5rem 0.8rem;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 5px;
  }
  .relay-steps p {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-2);
    padding: 0.15rem 0;
  }
  .relay-steps code {
    color: var(--text);
    background: var(--bg-3);
    padding: 0.1rem 0.3rem;
    border-radius: 3px;
    font-size: 0.6rem;
  }
  .relay-list { margin-top: 0.8rem; }
  .relay-item {
    display: flex;
    align-items: center;
    gap: 0.8rem;
    padding: 0.4rem 0.6rem;
    background: var(--bg-3);
    border: 1px solid var(--border);
    border-radius: 5px;
    margin-bottom: 0.3rem;
  }
  .relay-name {
    font-family: var(--mono);
    font-size: 0.7rem;
    color: var(--text);
    flex: 1;
  }
  .section-title-row {
    display: flex;
    align-items: center;
    gap: 0.8rem;
    margin-bottom: 0.1rem;
  }
  .section-title-row .section-title { margin: 0; }
  .gate-banner {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    font-family: var(--mono);
    font-size: 0.65rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    padding: 0.2rem 0.55rem;
    border-radius: 20px;
  }
  .gate-banner-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    flex-shrink: 0;
  }
  .gate-banner-online  { background: rgba(74,222,128,0.12); color: #4ade80; border: 1px solid rgba(74,222,128,0.25); }
  .gate-banner-online  .gate-banner-dot { background: #4ade80; box-shadow: 0 0 4px #4ade80; }
  .gate-banner-recent  { background: rgba(251,191,36,0.10); color: #fbbf24; border: 1px solid rgba(251,191,36,0.25); }
  .gate-banner-recent  .gate-banner-dot { background: #fbbf24; }
  .gate-banner-offline { background: rgba(248,113,113,0.10); color: #f87171; border: 1px solid rgba(248,113,113,0.2); }
  .gate-banner-offline .gate-banner-dot { background: #f87171; }
  .gate-banner-never   { background: var(--bg-3); color: var(--text-3); border: 1px solid var(--border); }
  .gate-banner-never   .gate-banner-dot { background: var(--text-3); }
  .gate-st-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    flex-shrink: 0;
  }
  .gate-st-online  { background: #4ade80; box-shadow: 0 0 4px rgba(74,222,128,0.6); }
  .gate-st-recent  { background: #fbbf24; }
  .gate-st-offline { background: #f87171; }
  .gate-st-never   { background: var(--text-3); }
  .gate-st-label {
    font-family: var(--mono);
    font-size: 0.6rem;
    font-weight: 600;
  }
  .gate-st-label.gate-st-online  { color: #4ade80; }
  .gate-st-label.gate-st-recent  { color: #fbbf24; }
  .gate-st-label.gate-st-offline { color: #f87171; }
  .gate-st-label.gate-st-never   { color: var(--text-3); }
  .gate-st-age {
    font-family: var(--mono);
    font-size: 0.6rem;
    color: var(--text-3);
  }
  .relay-size, .relay-date, .relay-transports, .relay-token {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
  }
  .relay-transports { color: var(--accent, #888); }
  .relay-token {
    padding: 0.1rem 0.3rem;
    background: var(--bg-2, #1a1a1a);
    border-radius: 2px;
    font-size: 0.58rem;
  }
  .multi-row {
    display: flex; gap: 0.5rem; flex-wrap: wrap;
  }
  .multi-item {
    font-family: var(--mono);
    font-size: 0.65rem;
    letter-spacing: 0.06em;
    padding: 0.25rem 0.5rem;
    border: 1px solid var(--border);
    border-radius: 3px;
    cursor: pointer;
    display: flex; align-items: center; gap: 0.3rem;
    transition: border-color 0.15s;
    user-select: none;
  }
  .multi-item.checked { border-color: var(--accent, #888); color: var(--accent, #888); }
  .multi-item input { display: none; }
  .dl-btn {
    font-family: var(--mono);
    font-size: 0.6rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    padding: 0.2rem 0.6rem;
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text);
    cursor: pointer;
    border-radius: 3px;
    transition: border-color 0.15s;
  }
  .dl-btn:hover { border-color: var(--text-3); }
  .del-btn {
    font-family: var(--mono);
    font-size: 0.6rem;
    font-weight: 700;
    padding: 0.2rem 0.45rem;
    background: rgba(192, 64, 64, 0.07);
    border: 1px solid rgba(192, 64, 64, 0.3);
    color: var(--red);
    cursor: pointer;
    border-radius: 3px;
  }
  .del-btn:hover { background: rgba(192, 64, 64, 0.15); }
  .ic {
    font-family: var(--mono);
    font-size: 0.65rem;
    background: var(--bg-3);
    padding: 0.05rem 0.3rem;
    border-radius: 3px;
    color: var(--text);
  }
  .ak-form { margin: 0.6rem 0 1rem; }
  .ak-reveal {
    background: rgba(80, 200, 120, 0.06);
    border: 1px solid rgba(80, 200, 120, 0.3);
    border-radius: 6px;
    padding: 0.8rem 1rem;
    margin: 0.8rem 0;
  }
  .ak-reveal-label {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--green);
    margin-bottom: 0.5rem;
    font-weight: 700;
    letter-spacing: 0.08em;
  }
  .ak-reveal-key {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--text);
    word-break: break-all;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 4px;
    padding: 0.4rem 0.6rem;
    margin-bottom: 0.6rem;
    user-select: all;
  }
  .ak-list { margin-top: 0.8rem; }
  .ak-item {
    background: var(--bg-3);
    border: 1px solid var(--border);
    border-radius: 5px;
    padding: 0.45rem 0.7rem;
    margin-bottom: 0.3rem;
  }
  .ak-item.ak-revoked { opacity: 0.45; }
  .ak-item.ak-selected { border-color: rgba(251,191,36,0.3); background: rgba(251,191,36,0.04); }
  .del-btn-hard { border-color: rgba(239,68,68,0.4); color: #ef4444; }
  .del-btn-hard:hover { background: rgba(239,68,68,0.12); }
  .ak-bulk-bar {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.35rem 0.6rem;
    background: rgba(251,191,36,0.06);
    border: 1px solid rgba(251,191,36,0.2);
    border-radius: 4px;
    margin-bottom: 0.4rem;
  }
  .ak-bulk-count {
    font-family: var(--mono);
    font-size: 0.65rem;
    font-weight: 700;
    color: #fbbf24;
    margin-right: 0.2rem;
  }
  .ak-row {
    display: flex;
    align-items: center;
    gap: 0.8rem;
    flex-wrap: wrap;
  }
  .ak-name {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--text);
    flex: 1;
    min-width: 80px;
  }
  .ak-prefix {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--text-3);
    background: var(--bg);
    padding: 0.1rem 0.35rem;
    border-radius: 3px;
  }
  .ak-scopes {
    font-family: var(--mono);
    font-size: 0.6rem;
    color: var(--accent, #888);
  }
  .ak-scopes.ak-all { color: var(--text-3); font-style: italic; }
  .ak-exp {
    font-family: var(--mono);
    font-size: 0.6rem;
    color: var(--text-3);
  }
  .ak-exp.ak-exp-soon { color: var(--amber, #e2b714); }
  .ak-used {
    font-family: var(--mono);
    font-size: 0.6rem;
    color: var(--text-3);
  }
  .ak-revoked-badge {
    font-family: var(--mono);
    font-size: 0.6rem;
    color: var(--red);
    letter-spacing: 0.08em;
  }
  .ak-empty {
    font-family: var(--mono);
    font-size: 0.68rem;
    color: var(--text-3);
    margin-top: 0.5rem;
  }

  /* ── 2FA styles ── */
  .twofa-required-warn {
    background: rgba(180, 60, 0, 0.15);
    border: 1px solid rgba(180, 60, 0, 0.4);
    border-radius: 6px;
    padding: 0.7rem 1rem;
    color: #f97316;
    font-size: 13px;
  }
  .twofa-enabled-row {
    display: flex;
    align-items: center;
    gap: 1rem;
    margin-bottom: 1rem;
  }
  .twofa-enabled-badge {
    font-family: var(--mono);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: #4ade80;
    border: 1px solid rgba(74,222,128,0.3);
    padding: 3px 10px;
    border-radius: 3px;
  }
  .twofa-backup-count {
    font-size: 12px;
    color: var(--text-3);
  }
  .twofa-step-label {
    font-size: 13px;
    color: var(--text-2);
    margin-bottom: 0.5rem;
  }
  .twofa-manual-label {
    font-size: 11px;
    color: var(--text-3);
    margin-top: 0.5rem;
    margin-bottom: 0.25rem;
  }
  .twofa-secret {
    display: block;
    font-family: var(--mono);
    font-size: 11px;
    color: var(--text-2);
    background: var(--surface-1, #111);
    border: 1px solid var(--border, #282828);
    border-radius: 4px;
    padding: 0.4rem 0.6rem;
    letter-spacing: 0.1em;
    word-break: break-all;
    user-select: all;
  }
  .twofa-qr-wrap { display: flex; justify-content: flex-start; margin: 0.5rem 0 }
  .twofa-qr {
    width: 180px; height: 180px;
    border-radius: 6px;
    border: 2px solid var(--border, #282828);
  }
  .twofa-backup-notice {
    background: rgba(74,222,128,0.07);
    border: 1px solid rgba(74,222,128,0.2);
    border-radius: 6px;
    padding: 0.6rem 0.9rem;
    font-size: 13px;
    color: var(--text-2);
    margin-bottom: 0.75rem;
  }
  .twofa-backup-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 5px;
    background: var(--surface-0, #0d0d0d);
    border: 1px solid var(--border, #282828);
    border-radius: 6px;
    padding: 0.6rem;
    margin-bottom: 0.75rem;
  }
  .twofa-backup-code {
    font-family: var(--mono);
    font-size: 9px;
    color: var(--text-2);
    background: var(--surface-1, #141414);
    border-radius: 3px;
    padding: 3px 5px;
    letter-spacing: 0.05em;
    user-select: all;
    cursor: pointer;
    text-align: center;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }
  .twofa-backup-code:hover { color: var(--text); background: var(--surface-2, #1e1e1e) }
  .twofa-subsection {
    margin-top: 1.5rem;
    padding-top: 1rem;
    border-top: 1px solid var(--border, #222);
  }
  .twofa-sub-title {
    font-family: var(--mono);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: var(--text-2);
    margin: 0 0 0.5rem;
    text-transform: uppercase;
  }
  .twofa-ok {
    font-size: 12px;
    color: #4ade80;
    margin-bottom: 0.5rem;
  }
  .twofa-err {
    font-size: 12px;
    color: #ef4444;
    margin-top: 0.25rem;
  }
  .twofa-disable-actions {
    display: flex;
    gap: 0.5rem;
    flex-wrap: wrap;
    margin-top: 0.5rem;
  }
  .cancel-btn {
    padding: 0.4rem 0.9rem;
    font-family: var(--mono);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.05em;
    background: transparent;
    border: 1px solid var(--border, #333);
    color: var(--text-3);
    border-radius: 4px;
    cursor: pointer;
    transition: all 0.15s;
  }
  .cancel-btn:hover { border-color: var(--text-3); color: var(--text-2) }
  .tbtn-warn { background: #7a3e00 !important; }
  .tbtn-warn:hover:not(:disabled) { background: #a05200 !important }
  .tbtn-danger { background: #7a1a1a !important }
  .tbtn-danger:hover:not(:disabled) { background: #a02020 !important }

  /* ── Theme picker ── */
  .theme-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(130px, 1fr));
    gap: 0.75rem;
    margin-top: 0.8rem;
  }
  .theme-card {
    background: none;
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 0;
    cursor: pointer;
    text-align: left;
    transition: border-color 0.15s, transform 0.12s;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }
  .theme-card:hover { border-color: var(--border-h); transform: translateY(-1px); }
  .theme-card-active { border-color: var(--accent) !important; box-shadow: 0 0 0 1px var(--accent); }
  .theme-preview {
    height: 68px;
    position: relative;
    overflow: hidden;
    flex-shrink: 0;
  }
  .theme-preview-bar {
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 3px;
  }
  .theme-preview-dots {
    position: absolute;
    bottom: 10px;
    left: 10px;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .theme-preview-dots span {
    display: block;
    height: 3px;
    border-radius: 2px;
  }
  .theme-preview-dots span:nth-child(1) { width: 48px; }
  .theme-preview-dots span:nth-child(2) { width: 36px; }
  .theme-preview-dots span:nth-child(3) { width: 24px; }
  .theme-light-tag {
    position: absolute;
    top: 6px;
    right: 7px;
    font-family: var(--mono);
    font-size: 0.5rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: #444;
    background: rgba(0,0,0,0.12);
    padding: 1px 4px;
    border-radius: 3px;
  }
  .theme-card-label {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 6px 8px 2px;
  }
  .theme-name {
    font-family: var(--mono);
    font-size: 0.7rem;
    font-weight: 600;
    color: var(--text);
    letter-spacing: 0.04em;
  }
  .theme-active-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--accent);
    flex-shrink: 0;
  }
  .theme-desc {
    font-family: var(--mono);
    font-size: 0.58rem;
    color: var(--text-3);
    padding: 0 8px 7px;
    line-height: 1.3;
  }

  .active-sess-list { display: flex; flex-direction: column; gap: 0.5rem; }
  .active-sess-row { display: flex; align-items: center; gap: 0.75rem; padding: 0.55rem 0.75rem; background: var(--bg-2); border: 1px solid var(--border); border-radius: 5px; }
  .active-sess-info { flex: 1; min-width: 0; }
  .active-sess-id { font-family: var(--mono); font-size: 0.68rem; color: var(--text); display: block; }
  .active-sess-meta { font-family: var(--mono); font-size: 0.6rem; color: var(--text-3); display: block; margin-top: 2px; }
  .active-sess-current { background: var(--green); color: var(--bg); border-radius: 3px; padding: 0px 5px; font-size: 0.55rem; font-weight: 700; margin-left: 6px; }
  .tbtn-warn { border-color: rgba(239,68,68,0.4) !important; color: var(--red) !important; }
  .tbtn-warn:hover { background: rgba(239,68,68,0.08) !important; }
  .email-status { display: flex; align-items: center; gap: 8px; margin-bottom: 2px; flex-wrap: wrap; }
  .email-addr { font-family: var(--mono); font-size: 0.82rem; color: var(--text-1); }
  .email-badge { font-family: var(--mono); font-size: 0.62rem; letter-spacing: 0.06em; padding: 2px 7px; border-radius: 10px; }
  .email-verified { background: rgba(74,222,128,0.15); color: #4ade80; }
  .email-unverified { background: rgba(251,191,36,0.15); color: #fbbf24; }
</style>
