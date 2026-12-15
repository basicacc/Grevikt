<script>
  import { onMount, onDestroy } from 'svelte'
  import { api, apiJson, mediaUrl, thumbUrl } from '../lib/api.js'
  import { sessions, authUser, lightbox, activeCampaign } from '../lib/stores.js'
  import { fmtTs, sessionLabel, formatBytes } from '../lib/utils.js'

  let opsTab = 'CAMPAIGNS'

  // ── Campaigns ──
  let campaigns = []
  let campaignsLoading = false
  let campMsg = ''
  let campStats = {}     // { [id]: {sessions, builds, members, loot} }
  let campStatsLoading = {}

  // Create modal
  let showCreateModal = false
  let newCampName = ''
  let newCampDesc = ''
  let campCreating = false

  // Legacy compat (kept for member management)
  let expandedCamp = null
  let campMembers = []
  let campMemberUserId = ''
  let campMemberRole = 'operator'
  let campMemberSearch = ''
  let campMemberMatches = []
  let _campSearchTimer = null
  let assignSessionId = ''
  let assignBuildId = ''

  // ── Loot ──
  let loot = []
  let lootLoading = false
  let lootTypeFilter = ''
  let lootSessionFilter = ''
  let lootCampaignFilter = $activeCampaign?.id || ''
  $: { lootCampaignFilter = $activeCampaign?.id || ''; if (opsTab === 'LOOT') loadLoot() }
  let lootExpanded = {}

  let credResults = []
  let credSearching = false
  let credUsername = ''
  let credDomain = ''
  let credMode = 'browse'

  // ── Timeline ──
  let timeline = []
  let timelineLoading = false
  let timelineSessionFilter = ''
  let timelineTypeFilter = ''
  let timelineDateFrom = ''
  let timelineDateTo = ''

  // ── Exfil ──
  let exfilFiles = []
  let exfilLoading = false
  let exfilTagFilter = ''
  let exfilSessionFilter = ''
  let spokesMap = {} // spoke_id → public_url

  // ── Bulk Commands ──
  let bulkMode = 'select'
  let bulkSelectedSessions = new Set()
  let bulkCmd = ''
  let bulkArg = ''
  let bulkFilterTag = ''
  let bulkFilterOs = ''
  let bulkResults = null
  let bulkSending = false

  // ── Schedules ──
  let schedules = []
  let schedLoading = false
  let schedSessionId = ''
  let schedCmd = ''
  let schedArg = ''
  let schedCron = ''
  let schedCreating = false

  // ── Playbooks ──
  let playbooks = []
  let pbLoading = false
  let pbExamples = []
  let pbName = ''
  let pbDesc = ''
  let pbTrigger = 'manual'
  let pbTriggerConfig = ''
  let pbSteps = [{ type: 'cmd', command: '', arg: '', wait_seconds: 0 }]
  let pbCreating = false
  let pbExpanded = {}
  let pbRunSession = ''
  let pbRunLog = {}

  $: isAdmin = ['support','operator','admin','owner'].includes($authUser?.role)

  let _pollInterval = null

  function _pollTick() {
    if (opsTab === 'TIMELINE') loadTimeline()
    else if (opsTab === 'EXFIL') loadExfil()
  }

  onMount(() => {
    loadCampaigns()
    _pollInterval = setInterval(_pollTick, 1000)
  })

  onDestroy(() => {
    clearInterval(_pollInterval)
  })

  async function loadCampaigns() {
    if (campaignsLoading) return
    campaignsLoading = true
    try {
      campaigns = await apiJson('/api/campaigns')
      // Load stats for each campaign (fire and don't await all at once)
      for (const c of campaigns) loadCampStats(c.id)
    }
    catch (e) { campMsg = e.error || 'Failed to load' }
    campaignsLoading = false
  }

  async function loadCampStats(id) {
    campStatsLoading = { ...campStatsLoading, [id]: true }
    try {
      const s = await apiJson(`/api/campaigns/${id}/stats`)
      campStats = { ...campStats, [id]: s }
    } catch {}
    campStatsLoading = { ...campStatsLoading, [id]: false }
  }

  async function switchActiveCampaign(c) {
    try {
      await api('/api/campaigns/active', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ campaign_id: c ? c.id : null })
      })
      activeCampaign.set(c ? { ...c } : null)
    } catch {}
  }

  async function createCampaign() {
    if (!newCampName.trim()) return
    campCreating = true; campMsg = ''
    try {
      await apiJson('/api/campaigns', { method: 'POST', body: { name: newCampName.trim(), description: newCampDesc.trim() } })
      newCampName = ''; newCampDesc = ''
      showCreateModal = false
      campaignsLoading = false
      await loadCampaigns()
      campMsg = 'Campaign created'
      setTimeout(() => campMsg = '', 3000)
    } catch (e) { campMsg = e.error || 'Failed' }
    campCreating = false
  }

  async function deleteCampaign(id) {
    if (!confirm('Delete this campaign?')) return
    try {
      await apiJson(`/api/campaigns/${id}`, { method: 'DELETE' })
      if (expandedCamp === id) expandedCamp = null
      await loadCampaigns()
    } catch (e) { campMsg = e.error || 'Failed' }
  }

  async function toggleCampExpand(id) {
    if (expandedCamp === id) { expandedCamp = null; return }
    expandedCamp = id
    try { campMembers = await apiJson(`/api/campaigns/${id}/members`) }
    catch { campMembers = [] }
  }

  function searchMemberDebounced(q) {
    clearTimeout(_campSearchTimer)
    campMemberUserId = ''
    if (!q.trim()) { campMemberMatches = []; return }
    _campSearchTimer = setTimeout(async () => {
      try {
        campMemberMatches = await apiJson(`/api/auth/users/search?q=${encodeURIComponent(q)}`)
      } catch { campMemberMatches = [] }
    }, 250)
  }

  function selectMember(u) {
    campMemberUserId = u.id
    campMemberSearch = u.username
    campMemberMatches = []
  }

  async function addMember() {
    if (!expandedCamp || !campMemberUserId.trim()) return
    try {
      await apiJson(`/api/campaigns/${expandedCamp}/members`, {
        method: 'POST', body: { user_id: campMemberUserId.trim(), role: campMemberRole }
      })
      campMemberUserId = ''
      campMemberSearch = ''
      campMemberMatches = []
      campMembers = await apiJson(`/api/campaigns/${expandedCamp}/members`)
    } catch (e) { campMsg = e.error || 'Failed' }
  }

  async function removeMember(uid) {
    if (!expandedCamp) return
    try {
      await apiJson(`/api/campaigns/${expandedCamp}/members/${uid}`, { method: 'DELETE' })
      campMembers = await apiJson(`/api/campaigns/${expandedCamp}/members`)
    } catch (e) { campMsg = e.error || 'Failed' }
  }

  async function assignSession() {
    if (!expandedCamp || !assignSessionId.trim()) return
    try {
      await apiJson(`/api/campaigns/${expandedCamp}/assign_session/${assignSessionId.trim()}`, { method: 'POST' })
      // Update local session store so the sidebar reflects the change immediately
      sessions.update(arr => arr.map(s => s.id === assignSessionId.trim() ? { ...s, campaign_id: expandedCamp } : s))
      assignSessionId = ''
      campMsg = 'Session assigned'
      const stats = await apiJson(`/api/campaigns/${expandedCamp}/stats`)
      campStats = { ...campStats, [expandedCamp]: stats }
    } catch (e) { campMsg = e.error || 'Failed' }
  }

  async function assignBuild() {
    if (!expandedCamp || !assignBuildId.trim()) return
    try {
      await apiJson(`/api/campaigns/${expandedCamp}/assign_build/${assignBuildId.trim()}`, { method: 'POST' })
      assignBuildId = ''
      campMsg = 'Build assigned'
      const stats = await apiJson(`/api/campaigns/${expandedCamp}/stats`)
      campStats = { ...campStats, [expandedCamp]: stats }
    } catch (e) { campMsg = e.error || 'Failed' }
  }

  async function loadLoot() {
    lootLoading = true
    try {
      const params = new URLSearchParams()
      if (lootTypeFilter) params.set('type', lootTypeFilter)
      if (lootSessionFilter) params.set('session_id', lootSessionFilter)
      if (lootCampaignFilter) params.set('campaign_id', lootCampaignFilter)
      params.set('limit', '200')
      loot = await apiJson(`/api/loot?${params}`)
    } catch { loot = [] }
    lootLoading = false
  }

  async function searchCreds() {
    credSearching = true
    try {
      const params = new URLSearchParams()
      if (credUsername.trim()) params.set('username', credUsername.trim())
      if (credDomain.trim()) params.set('domain', credDomain.trim())
      params.set('limit', '200')
      credResults = await apiJson(`/api/loot/credentials/search?${params}`)
    } catch { credResults = [] }
    credSearching = false
  }

  function exportLootCSV() {
    const rows = [['type','source','session_id','date']]
    loot.forEach(l => rows.push([l.type||'', l.source||'', l.session_id||'', l.created_at||'']))
    _dlCSV(rows, 'loot.csv')
  }

  function exportCredsCSV() {
    const rows = [['username','password_or_hash','domain','source','date']]
    credResults.forEach(r => rows.push([r.username||'', r.password_or_hash||'', r.domain||'', r.source||'', r.created_at||'']))
    _dlCSV(rows, 'credentials.csv')
  }

  function _dlCSV(rows, filename) {
    const csv = rows.map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(',')).join('\n')
    const blob = new Blob([csv], { type: 'text/csv' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url; a.download = filename; a.click()
    URL.revokeObjectURL(url)
  }

  function switchTab(t) {
    opsTab = t
    if (t === 'LOOT' && !loot.length && !lootLoading) loadLoot()
    if (t === 'TIMELINE' && !timeline.length && !timelineLoading) loadTimeline()
    if (t === 'EXFIL' && !exfilFiles.length && !exfilLoading) loadExfil()
    if (t === 'SCHEDULE' && !schedules.length && !schedLoading) loadSchedules()
    if (t === 'PLAYBOOKS' && !playbooks.length && !pbLoading) loadPlaybooks()
  }

  function parseLootData(raw) {
    if (!raw) return null
    try { return JSON.parse(raw) } catch { return raw }
  }

  function lootTypeLabel(t) {
    const map = { chromium_creds: 'Chromium', firefox_creds: 'Firefox', wifi_profiles: 'WiFi', hash_dump: 'Hashes', generic_creds: 'Credentials', unknown: 'Raw' }
    return map[t] || t || 'Unknown'
  }

  function lootTypeColor(t) {
    const map = { chromium_creds: '#ef4444', firefox_creds: '#f97316', wifi_profiles: '#3b82f6', hash_dump: '#a855f7', generic_creds: '#ef4444' }
    return map[t] || '#888'
  }

  // ── Timeline ──
  async function loadTimeline() {
    if (timelineLoading) return
    timelineLoading = true
    try {
      const params = new URLSearchParams()
      if (timelineSessionFilter) params.set('session_id', timelineSessionFilter)
      if (timelineTypeFilter) params.set('action', timelineTypeFilter)
      params.set('limit', '500')
      timeline = await apiJson(`/api/audit/timeline?${params}`)
    } catch { timeline = [] }
    timelineLoading = false
  }

  function timelineColor(ev) {
    if (ev.type === 'session') return '#3b82f6'
    if (ev.type === 'exfil') {
      const tag = ev.detail?.tag || ''
      if (tag === 'CREDS' || tag === 'COOKIES') return '#ef4444'
      if (tag === 'SCREENSHOT' || tag === 'WEBCAM') return '#8b5cf6'
      if (tag === 'FILE') return '#f59e0b'
      return '#10b981'
    }
    const a = ev.action || ''
    if (a.includes('delete') || a.includes('wiper') || a.includes('destruct')) return '#ef4444'
    if (a.includes('build') || a.includes('create')) return '#10b981'
    if (a.includes('command') || a.includes('trigger')) return '#f59e0b'
    return '#6b7280'
  }

  function timelineIcon(ev) {
    if (ev.type === 'session') return 'S'
    if (ev.type === 'exfil') return 'E'
    return 'A'
  }

  function timelineLabel(ev) {
    if (ev.type === 'session') return `Session: ${ev.session?.substring(0, 24) || '?'}`
    if (ev.type === 'exfil') return `${ev.detail?.tag || 'DATA'}: ${ev.detail?.filename || ''}`
    return ev.action || 'audit'
  }

  $: filteredTimeline = timeline.filter(ev => {
    if (timelineDateFrom && ev.ts < timelineDateFrom) return false
    if (timelineDateTo && ev.ts > timelineDateTo + 'T23:59:59') return false
    return true
  })

  const TL_BUCKETS = 32
  $: timelineChart = (() => {
    if (!filteredTimeline.length) return { bars: [], labels: [] }
    const sorted = [...filteredTimeline].sort((a, b) => a.ts - b.ts)
    const t0 = sorted[0].ts
    const t1 = sorted[sorted.length - 1].ts
    const span = Math.max(t1 - t0, 1)
    const counts = new Array(TL_BUCKETS).fill(0)
    const typeSplit = {}
    for (const ev of sorted) {
      const idx = Math.min(Math.floor(((ev.ts - t0) / span) * TL_BUCKETS), TL_BUCKETS - 1)
      counts[idx]++
      if (!typeSplit[ev.type]) typeSplit[ev.type] = new Array(TL_BUCKETS).fill(0)
      typeSplit[ev.type][idx]++
    }
    const maxCount = Math.max(...counts, 1)
    const bars = counts.map((c, i) => ({ c, h: Math.round((c / maxCount) * 52), i }))
    const labelIdxs = [0, Math.floor(TL_BUCKETS / 3), Math.floor(2 * TL_BUCKETS / 3), TL_BUCKETS - 1]
    const labels = labelIdxs.map(i => {
      const ts = t0 + (i / TL_BUCKETS) * span
      return new Date(ts * 1000).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
    })
    return { bars, labels, maxCount }
  })()

  function tlDaySep(ev, idx) {
    if (idx === 0) return null
    const prev = filteredTimeline[idx - 1]
    const d = new Date(ev.ts * 1000).toDateString()
    const pd = new Date(prev.ts * 1000).toDateString()
    return d !== pd ? d : null
  }

  // ── Exfil ──
  async function loadExfil() {
    if (exfilLoading) return
    exfilLoading = true
    try {
      const [files, spokes] = await Promise.all([
        apiJson('/api/exfil/list'),
        apiJson('/api/spokes').catch(() => [])
      ])
      exfilFiles = files
      spokesMap = {}
      for (const sp of spokes) spokesMap[sp.id] = sp.public_url || ''
    } catch { exfilFiles = [] }
    exfilLoading = false
  }

  function exfilFileUrl(f) {
    if (f.spoke_id && f.spoke_token && spokesMap[f.spoke_id]) {
      return `${spokesMap[f.spoke_id]}/api/exfil/spoke-file/${f.rel_path}?token=${f.spoke_token}`
    }
    return mediaUrl(`/api/exfil/file/${f.rel_path}`)
  }

  $: filteredExfil = exfilFiles.filter(f => {
    if (exfilTagFilter && f.tag !== exfilTagFilter) return false
    if (exfilSessionFilter && f.session !== exfilSessionFilter) return false
    return true
  })

  $: exfilSessions = [...new Set(exfilFiles.map(f => f.session))].sort()
  $: exfilTags    = [...new Set(exfilFiles.map(f => f.tag).filter(Boolean))].sort()

  function isImgTag(tag) {
    return ['SCREENSHOT', 'WEBCAM', 'CLIPBOARD_IMG'].includes(tag)
  }

  function exfilTagColor(tag) {
    const m = { SCREENSHOT:'#8b5cf6', WEBCAM:'#a78bfa', CLIPBOARD_IMG:'#6d28d9',
                KEYLOG:'#ef4444', RECON:'#3b82f6', AUDIO:'#f97316',
                CREDS:'#ef4444', COOKIES:'#f59e0b', FILE:'#6b7280' }
    return m[tag] || '#6b7280'
  }

  // ── Bulk Commands ──
  function toggleBulkSession(sid) {
    const next = new Set(bulkSelectedSessions)
    if (next.has(sid)) next.delete(sid)
    else next.add(sid)
    bulkSelectedSessions = next
  }

  function selectAllSessions() {
    bulkSelectedSessions = new Set($sessions.map(s => s.id))
  }

  function clearBulkSelection() {
    bulkSelectedSessions = new Set()
  }

  $: bulkFilterPreview = bulkMode === 'filter'
    ? $sessions.filter(s => {
        if (bulkFilterOs && (s.os || '').toLowerCase() !== bulkFilterOs.toLowerCase()) return false
        return true
      }).length
    : 0

  async function sendBulkCommand() {
    if (!bulkCmd.trim()) return
    const targetCount = bulkMode === 'select' ? bulkSelectedSessions.size : bulkFilterPreview
    const targetDesc = bulkMode === 'select'
      ? `${targetCount} selected session(s)`
      : `${targetCount} session(s) matching filters`
    const argDesc = bulkArg.trim() ? ` ${bulkArg.trim()}` : ''
    if (!confirm(`Send "${bulkCmd.trim()}${argDesc}" to ${targetDesc}?\n\nThis will execute immediately on all matching sessions.`)) return
    bulkSending = true
    bulkResults = null
    try {
      const body = { cmd: bulkCmd.trim(), arg: bulkArg.trim() }
      if (bulkMode === 'select') {
        body.session_ids = [...bulkSelectedSessions]
      } else {
        if (bulkFilterTag) body.filter_tag = bulkFilterTag
        if (bulkFilterOs) body.filter_os = bulkFilterOs
      }
      bulkResults = await apiJson('/api/sessions/bulk/command', {
        method: 'POST', body
      })
    } catch (e) { bulkResults = { error: e.error || 'Failed' } }
    bulkSending = false
  }

  // ── Schedules ──
  /* ── cron builder helpers ── */
  const CRON_PRESETS = [
    { label: 'Every 5 min',   value: '*/5 * * * *' },
    { label: 'Every 15 min',  value: '*/15 * * * *' },
    { label: 'Every 30 min',  value: '*/30 * * * *' },
    { label: 'Every hour',    value: '0 * * * *' },
    { label: 'Every 6 h',     value: '0 */6 * * *' },
    { label: 'Daily 3am',     value: '0 3 * * *' },
    { label: 'Daily midnight',value: '0 0 * * *' },
    { label: 'Mon 9am',       value: '0 9 * * 1' },
    { label: 'Weekdays 9am',  value: '0 9 * * 1-5' },
  ]

  function validateCron(expr) {
    if (!expr || !expr.trim()) return false
    const parts = expr.trim().split(/\s+/)
    if (parts.length !== 5) return false
    const ranges = [[0,59],[0,23],[1,31],[1,12],[0,7]]
    for (let i = 0; i < 5; i++) {
      const p = parts[i]
      if (p === '*') continue
      const sub = p.split(',')
      for (const s of sub) {
        if (s.startsWith('*/')) {
          const n = parseInt(s.slice(2), 10)
          if (isNaN(n) || n < 1) return false
          continue
        }
        const dash = s.split('-')
        if (dash.length === 2) {
          const [a, b] = dash.map(Number)
          if (isNaN(a) || isNaN(b) || a > b || a < ranges[i][0] || b > ranges[i][1]) return false
          continue
        }
        const n = parseInt(s, 10)
        if (isNaN(n) || n < ranges[i][0] || n > ranges[i][1]) return false
      }
    }
    return true
  }

  function parseCronHuman(expr) {
    if (!expr || !validateCron(expr)) return ''
    const [min, hr, dom, mon, dow] = expr.trim().split(/\s+/)
    const dowNames = ['Sun','Mon','Tue','Wed','Thu','Fri','Sat']
    const monNames = ['','Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
    const fmtTime = (h, m) => `${h.toString().padStart(2,'0')}:${m.toString().padStart(2,'0')}`

    if (min === '*' && hr === '*' && dom === '*' && mon === '*' && dow === '*')
      return 'Every minute'

    if (min.startsWith('*/') && hr === '*' && dom === '*' && mon === '*' && dow === '*')
      return `Every ${min.slice(2)} minutes`

    if (min === '0' && hr.startsWith('*/') && dom === '*' && mon === '*' && dow === '*')
      return `Every ${hr.slice(2)} hours`

    if (hr === '*' && dom === '*' && mon === '*' && dow === '*') {
      if (min.startsWith('*/')) return `Every ${min.slice(2)} minutes`
      return `Every hour at :${min.padStart(2,'0')}`
    }

    if (dom === '*' && mon === '*' && dow === '*') {
      const h = parseInt(hr, 10), m = parseInt(min, 10)
      if (!isNaN(h) && !isNaN(m)) return `Daily at ${fmtTime(h, m)}`
    }

    if (dom === '*' && mon === '*' && dow !== '*') {
      const h = parseInt(hr, 10), m = parseInt(min, 10)
      const time = (!isNaN(h) && !isNaN(m)) ? ` at ${fmtTime(h, m)}` : ''
      if (dow.includes('-')) {
        const [da, db] = dow.split('-').map(Number)
        return `${dowNames[da]}–${dowNames[db]}${time}`
      }
      const d = parseInt(dow, 10)
      return !isNaN(d) ? `Every ${dowNames[d] || 'Sun'}${time}` : `Weekday ${dow}${time}`
    }

    if (dom !== '*' && mon === '*' && dow === '*') {
      const h = parseInt(hr, 10), m = parseInt(min, 10)
      return `Day ${dom} of each month at ${fmtTime(h, m)}`
    }

    if (dom !== '*' && mon !== '*' && dow === '*') {
      const h = parseInt(hr, 10), m = parseInt(min, 10)
      const mo = parseInt(mon, 10)
      return `${monNames[mo] || mon} ${dom} at ${fmtTime(h, m)}`
    }

    return 'Custom schedule'
  }

  $: cronValid = !schedCron.trim() || validateCron(schedCron)
  $: cronHuman = parseCronHuman(schedCron)

  async function loadSchedules() {
    schedLoading = true
    try { schedules = await apiJson('/api/schedules') }
    catch { schedules = [] }
    schedLoading = false
  }

  async function createSchedule() {
    if (!schedSessionId || !schedCmd.trim() || !schedCron.trim()) return
    schedCreating = true
    try {
      await apiJson('/api/schedules', {
        method: 'POST',
        body: {
          session_id: schedSessionId,
          command: schedCmd.trim(),
          arg: schedArg.trim(),
          cron: schedCron.trim(),
        }
      })
      schedCmd = ''; schedArg = ''; schedCron = ''
      await loadSchedules()
    } catch (e) { alert(e.error || 'Failed to create schedule') }
    schedCreating = false
  }

  async function deleteSchedule(id) {
    try {
      await apiJson(`/api/schedules/${id}`, { method: 'DELETE' })
      await loadSchedules()
    } catch {}
  }

  async function toggleSchedule(id) {
    try {
      await apiJson(`/api/schedules/${id}/toggle`, { method: 'POST' })
      await loadSchedules()
    } catch {}
  }

  // ── Playbooks ──
  async function loadPlaybooks() {
    pbLoading = true
    try {
      playbooks = await apiJson('/api/playbooks')
      pbExamples = await apiJson('/api/playbooks/examples')
    } catch { playbooks = [] }
    pbLoading = false
  }

  function addStep() {
    pbSteps = [...pbSteps, { type: 'cmd', command: '', arg: '', wait_seconds: 0 }]
  }

  function onStepTypeChange(step) {
    if (step.type === 'sleep') {
      step.duration_seconds = step.duration_seconds || 5
    } else if (step.type === 'wait_exfil') {
      step.tag_name = step.tag_name || ''
      step.timeout_seconds = step.timeout_seconds || 60
    } else if (step.type === 'msf_tunnel') {
      step.timeout = step.timeout || 60
    } else if (step.type === 'msf_module') {
      step.module = step.module || ''
      step.module_type = step.module_type || 'post'
      step.wait_seconds = step.wait_seconds || 10
    } else if (step.type === 'condition') {
      step.check = step.check || 'os_contains'
      step.value = step.value || ''
      step.then_step = step.then_step ?? null
      step.else_step = step.else_step ?? null
    }
    pbSteps = [...pbSteps]
  }

  function removeStep(i) {
    pbSteps = pbSteps.filter((_, idx) => idx !== i)
  }

  async function createPlaybook() {
    if (!pbName.trim() || pbSteps.length === 0) return
    pbCreating = true
    try {
      await apiJson('/api/playbooks', {
        method: 'POST',
        body: {
          name: pbName.trim(),
          description: pbDesc.trim(),
          trigger_type: pbTrigger,
          trigger_config: pbTriggerConfig.trim(),
          steps: pbSteps.filter(s => s.type !== 'cmd' || s.command?.trim()),
        }
      })
      pbName = ''; pbDesc = ''; pbTrigger = 'manual'; pbTriggerConfig = ''
      pbSteps = [{ type: 'cmd', command: '', arg: '', wait_seconds: 0 }]
      pbSteps = pbSteps
      await loadPlaybooks()
    } catch (e) { alert(e.error || 'Failed') }
    pbCreating = false
  }

  async function deletePlaybook(id) {
    if (!confirm('Delete this playbook?')) return
    try {
      await apiJson(`/api/playbooks/${id}`, { method: 'DELETE' })
      await loadPlaybooks()
    } catch {}
  }

  async function togglePlaybook(id) {
    try {
      await apiJson(`/api/playbooks/${id}/toggle`, { method: 'POST' })
      await loadPlaybooks()
    } catch {}
  }

  async function runPlaybook(pbId, sessionId) {
    if (!sessionId) return
    const entry = { ts: new Date().toISOString(), session: sessionId, ok: false, error: '' }
    try {
      await apiJson(`/api/playbooks/${pbId}/run/${sessionId}`, { method: 'POST' })
      entry.ok = true
    } catch (e) { entry.error = e.error || 'Failed' }
    pbRunLog = { ...pbRunLog, [pbId]: [...(pbRunLog[pbId] || []).slice(-9), entry] }
  }

  function loadExample(ex) {
    pbName = ex.name
    pbDesc = ex.description
    pbTrigger = ex.trigger_type
    pbSteps = ex.steps.map(s => ({ ...s }))
  }

  function parseSteps(json) {
    try { return JSON.parse(json) } catch { return [] }
  }
</script>

<div class="ops-layout">
  <div class="ops-tabs">
    {#each ['CAMPAIGNS', 'LOOT', 'TIMELINE', 'EXFIL', 'BULK', 'SCHEDULE', 'PLAYBOOKS'] as t}
      <button class="stab" class:active={opsTab === t}
        on:click={() => switchTab(t)}>{t}</button>
    {/each}
  </div>

  <div class="ops-content">

    {#if opsTab === 'CAMPAIGNS'}
    <div class="camp-hub">

      <!-- Header bar -->
      <div class="camp-hub-header">
        <div class="camp-hub-title-row">
          <span class="camp-hub-title">CAMPAIGNS</span>
          {#if $activeCampaign}
            <span class="camp-active-badge">
              <span class="camp-active-dot"></span>
              {$activeCampaign.name}
            </span>
          {:else}
            <span class="camp-all-badge">Viewing all</span>
          {/if}
        </div>
        <div class="camp-hub-actions">
          <button class="tbtn" on:click={() => { showCreateModal = true }}>+ New Campaign</button>
          <button class="tbtn tbtn-ghost" on:click={loadCampaigns}>↺</button>
        </div>
      </div>

      {#if campMsg}<div class="camp-msg">{campMsg}</div>{/if}

      <!-- Create modal -->
      {#if showCreateModal}
        <div class="camp-modal-backdrop" on:click|self={() => showCreateModal = false}>
          <div class="camp-modal">
            <div class="camp-modal-head">
              <span class="camp-modal-title">New Campaign</span>
              <button class="camp-modal-close" on:click={() => showCreateModal = false}>✕</button>
            </div>
            <div class="camp-modal-body">
              <label class="camp-modal-label">Name</label>
              <input type="text" bind:value={newCampName} placeholder="e.g. Acme Corp — Q4 2025" class="sm-input" style="width:100%" />
              <label class="camp-modal-label" style="margin-top:12px">Description <span style="opacity:.5">(optional)</span></label>
              <input type="text" bind:value={newCampDesc} placeholder="Brief description of scope" class="sm-input" style="width:100%" />
            </div>
            <div class="camp-modal-foot">
              <button class="tbtn" style="margin-left:auto" on:click={createCampaign}
                disabled={campCreating || !newCampName.trim()}>
                {campCreating ? 'Creating…' : 'Create'}
              </button>
            </div>
          </div>
        </div>
      {/if}

      <!-- Cards grid -->
      {#if campaignsLoading}
        <div class="empty-msg padded">Loading…</div>
      {:else if campaigns.length === 0}
        <div class="camp-empty-state">
          <div class="camp-empty-icon">
            <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.3"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>
          </div>
          <div class="camp-empty-text">No campaigns yet</div>
          <div class="camp-empty-sub">Create your first campaign to organize operations, scope sessions, and manage team access.</div>
          <button class="tbtn" on:click={() => showCreateModal = true}>+ New Campaign</button>
        </div>
      {:else}
        <div class="camp-grid">
          {#each campaigns as c (c.id)}
            {@const stats = campStats[c.id]}
            {@const isActive = $activeCampaign?.id === c.id}
            <div class="camp-card-v2" class:camp-card-active={isActive}>
              <div class="camp-card-top">
                <div class="camp-card-name-row">
                  <span class="camp-card-name">{c.name}</span>
                  {#if isActive}<span class="camp-card-active-pill">ACTIVE</span>{/if}
                </div>
                {#if c.description}
                  <div class="camp-card-desc">{c.description}</div>
                {/if}
              </div>

              <div class="camp-card-stats">
                <div class="camp-stat">
                  <span class="camp-stat-val">{stats ? stats.sessions : '—'}</span>
                  <span class="camp-stat-label">sessions</span>
                </div>
                <div class="camp-stat">
                  <span class="camp-stat-val">{stats ? stats.builds : '—'}</span>
                  <span class="camp-stat-label">builds</span>
                </div>
                <div class="camp-stat">
                  <span class="camp-stat-val">{stats ? stats.members : '—'}</span>
                  <span class="camp-stat-label">members</span>
                </div>
                <div class="camp-stat">
                  <span class="camp-stat-val">{stats ? stats.loot : '—'}</span>
                  <span class="camp-stat-label">loot</span>
                </div>
              </div>

              <div class="camp-card-meta">
                <span class="camp-card-date">{fmtTs(c.created_at)}</span>
              </div>

              <div class="camp-card-actions">
                {#if isActive}
                  <button class="camp-btn camp-btn-deactivate" on:click={() => switchActiveCampaign(null)}>
                    Deactivate
                  </button>
                {:else}
                  <button class="camp-btn camp-btn-activate" on:click={() => switchActiveCampaign(c)}>
                    Set Active
                  </button>
                {/if}
                <button class="camp-btn" class:camp-btn-members-open={expandedCamp === c.id}
                  on:click={() => toggleCampExpand(c.id)}>
                  Members {expandedCamp === c.id ? '▲' : '▼'}
                </button>
                <button class="camp-btn camp-btn-del" on:click={() => deleteCampaign(c.id)}>Delete</button>
              </div>

              {#if expandedCamp === c.id}
                <div class="camp-members-panel">
                  {#if campMembers.length === 0}
                    <div class="camp-members-empty">No members yet</div>
                  {:else}
                    <div class="camp-member-list">
                      {#each campMembers as m}
                        <div class="camp-member-row">
                          <span class="camp-member-name">{m.username}</span>
                          <span class="camp-member-badge camp-role-{m.role}">{m.role}</span>
                          <button class="camp-member-remove" on:click={() => removeMember(m.user_id)} title="Remove">×</button>
                        </div>
                      {/each}
                    </div>
                  {/if}

                  <div class="camp-add-member">
                    <div class="camp-member-search-wrap">
                      <input type="text" class="camp-member-input" bind:value={campMemberSearch}
                        placeholder="Search username to add…" autocomplete="off"
                        on:input={e => searchMemberDebounced(e.target.value)}
                        on:keydown={e => { if (e.key === 'Escape') campMemberMatches = [] }} />
                      {#if campMemberMatches.length > 0}
                        <div class="camp-member-dd">
                          {#each campMemberMatches as u}
                            <button class="camp-member-dd-item" on:click={() => selectMember(u)}>{u.username}</button>
                          {/each}
                        </div>
                      {/if}
                    </div>
                    <div class="camp-add-bottom">
                      <select class="camp-role-sel" bind:value={campMemberRole} style="flex:1">
                        <option value="readonly">readonly</option>
                        <option value="operator">operator</option>
                        <option value="admin">admin</option>
                      </select>
                      <button class="camp-btn camp-btn-activate" style="padding:4px 14px;flex:0 0 auto"
                        on:click={addMember} disabled={!campMemberUserId}>Add</button>
                    </div>
                  </div>

                  <!-- Assign sessions / builds -->
                  <div class="camp-assign-section">
                    <div class="camp-assign-title">ASSIGN</div>

                    <div class="camp-assign-row">
                      <select class="camp-member-input" bind:value={assignSessionId} style="flex:1;min-width:0">
                        <option value="">— pick session —</option>
                        {#each $sessions.filter(s => !s.campaign_id || s.campaign_id !== c.id) as s}
                          <option value={s.id}>{s.addr} {s.os ? '· ' + s.os : ''}</option>
                        {/each}
                      </select>
                      <button class="camp-btn camp-btn-activate camp-assign-btn"
                        on:click={assignSession} disabled={!assignSessionId}>
                        Assign session
                      </button>
                    </div>

                    <div class="camp-assign-row">
                      <input type="text" class="camp-member-input" bind:value={assignBuildId}
                        placeholder="Build ID…" style="flex:1;min-width:0" autocomplete="off" />
                      <button class="camp-btn camp-btn-activate camp-assign-btn"
                        on:click={assignBuild} disabled={!assignBuildId.trim()}>
                        Assign build
                      </button>
                    </div>
                  </div>
                </div>
              {/if}
            </div>
          {/each}
        </div>
      {/if}
    </div>
    {/if}

    {#if opsTab === 'LOOT'}
    <div class="loot-wrap">
      <div class="loot-mode-bar">
        <button class="stab" class:active={credMode === 'browse'} on:click={() => credMode = 'browse'}>Browse</button>
        <button class="stab" class:active={credMode === 'search'} on:click={() => credMode = 'search'}>Credential Search</button>
      </div>

      {#if credMode === 'browse'}
      <div class="toolbar">
        <select bind:value={lootTypeFilter} class="sm-select" on:change={loadLoot}>
          <option value="">All Types</option>
          <option value="chromium_creds">Chromium</option>
          <option value="firefox_creds">Firefox</option>
          <option value="wifi_profiles">WiFi</option>
          <option value="hash_dump">Hashes</option>
          <option value="generic_creds">Generic</option>
        </select>
        <input type="text" bind:value={lootSessionFilter} placeholder="Session ID filter" class="sm-input" style="max-width:200px" />
        <button class="tbtn" on:click={loadLoot}>Search</button>
        <span class="info-txt ml-auto">{loot.length} result(s)</span>
        {#if loot.length > 0}<button class="tbtn" on:click={exportLootCSV}>Export CSV</button>{/if}
      </div>

      <div class="loot-table">
        {#if lootLoading}
          <div class="empty-msg padded">Loading...</div>
        {:else if loot.length === 0}
          <div class="empty-msg padded">No loot data. Parsed loot appears here when exfil data contains credentials, WiFi profiles, or hashes.</div>
        {:else}
          {#each loot as l (l.id)}
            <div class="loot-item">
              <div class="loot-row" on:click={() => lootExpanded = {...lootExpanded, [l.id]: !lootExpanded[l.id]}}
                role="button" tabindex="0">
                <span class="loot-type" style="color:{lootTypeColor(l.type)}">{lootTypeLabel(l.type)}</span>
                <span class="loot-source">{l.source || '—'}</span>
                <span class="loot-session">{l.session_id ? l.session_id.substring(0, 16) + '...' : '—'}</span>
                <span class="loot-ts">{fmtTs(l.created_at)}</span>
                <span class="toggle-icon">{lootExpanded[l.id] ? '▼' : '▶'}</span>
              </div>
              {#if lootExpanded[l.id]}
                <pre class="loot-data">{JSON.stringify(parseLootData(l.parsed_data || l.raw_data), null, 2)}</pre>
              {/if}
            </div>
          {/each}
        {/if}
      </div>
      {/if}

      {#if credMode === 'search'}
      <div class="toolbar">
        <input type="text" bind:value={credUsername} placeholder="Username" class="sm-input" style="max-width:180px"
          on:keydown={e => e.key === 'Enter' && searchCreds()} />
        <input type="text" bind:value={credDomain} placeholder="Domain" class="sm-input" style="max-width:180px"
          on:keydown={e => e.key === 'Enter' && searchCreds()} />
        <button class="tbtn" on:click={searchCreds} disabled={credSearching}>
          {credSearching ? 'Searching...' : 'Search'}
        </button>
        <span class="info-txt ml-auto">{credResults.length} result(s)</span>
        {#if credResults.length > 0}<button class="tbtn" on:click={exportCredsCSV}>Export CSV</button>{/if}
      </div>

      <div class="cred-table">
        {#if credResults.length === 0 && !credSearching}
          <div class="empty-msg padded">Search by username, domain, or both. Leave fields empty to list all.</div>
        {:else}
          <div class="cred-header">
            <span class="cred-col-user">USERNAME</span>
            <span class="cred-col-pass">PASSWORD/HASH</span>
            <span class="cred-col-domain">DOMAIN</span>
            <span class="cred-col-source">SOURCE</span>
            <span class="cred-col-ts">DATE</span>
          </div>
          {#each credResults as cr}
            <div class="cred-row">
              <span class="cred-col-user cred-val">{cr.username || '—'}</span>
              <span class="cred-col-pass cred-val cred-pass">
                {cr.password_or_hash || '—'}
                {#if cr.password_or_hash}
                  <button class="cred-copy-btn" title="Copy password/hash"
                    on:click={() => navigator.clipboard.writeText(cr.password_or_hash)}>⎘</button>
                {/if}
              </span>
              <span class="cred-col-domain cred-val">{cr.domain || '—'}</span>
              <span class="cred-col-source cred-val">{cr.source || '—'}</span>
              <span class="cred-col-ts cred-val">{fmtTs(cr.created_at)}</span>
              <button class="cred-copy-btn" title="Copy row"
                on:click={() => navigator.clipboard.writeText(`${cr.username || ''}\t${cr.password_or_hash || ''}\t${cr.domain || ''}`)}
                style="margin-left:auto">copy</button>
            </div>
          {/each}
        {/if}
      </div>
      {/if}
    </div>
    {/if}

    {#if opsTab === 'TIMELINE'}
    <div class="timeline-wrap">
      <div class="toolbar">
        <input type="text" bind:value={timelineSessionFilter} placeholder="Session filter..." class="sm-input" style="max-width:180px" />
        <select bind:value={timelineTypeFilter} class="sm-select">
          <option value="">All types</option>
          <option value="session_new">Sessions</option>
          <option value="command">Commands</option>
          <option value="build">Builds</option>
        </select>
        <input type="date" bind:value={timelineDateFrom} class="sm-input" title="From" style="max-width:140px" />
        <input type="date" bind:value={timelineDateTo}   class="sm-input" title="To"   style="max-width:140px" />
        <button class="tbtn" on:click={loadTimeline} disabled={timelineLoading}>
          {timelineLoading ? 'Loading...' : 'Refresh'}
        </button>
        <span class="info-txt ml-auto">{filteredTimeline.length}{filteredTimeline.length !== timeline.length ? `/${timeline.length}` : ''} events</span>
      </div>

      {#if filteredTimeline.length > 1}
        <div class="tl-chart">
          <svg class="tl-chart-svg" viewBox="0 0 {TL_BUCKETS * 6} 64" preserveAspectRatio="none">
            {#each timelineChart.bars as bar}
              <rect
                x={bar.i * 6 + 1} y={64 - bar.h - 4} width="5" height={bar.h}
                fill={bar.c > 0 ? 'var(--accent)' : 'var(--border)'}
                opacity={bar.c > 0 ? 0.8 : 0.3}
              />
            {/each}
          </svg>
          <div class="tl-chart-labels">
            {#each timelineChart.labels as lbl}
              <span class="tl-chart-label">{lbl}</span>
            {/each}
          </div>
        </div>
      {/if}

      <div class="timeline-list">
        {#if timeline.length === 0 && !timelineLoading}
          <div class="empty-msg padded">No timeline events yet.</div>
        {:else if filteredTimeline.length === 0}
          <div class="empty-msg padded">No events match the current filters.</div>
        {:else}
          {#each filteredTimeline as ev, idx}
            {@const daySep = tlDaySep(ev, idx)}
            {#if daySep}
              <div class="tl-day-sep"><span>{daySep}</span></div>
            {/if}
            <div class="tl-row">
              <div class="tl-dot-col">
                <span class="tl-dot" style="background:{timelineColor(ev)}">{timelineIcon(ev)}</span>
                <span class="tl-line"></span>
              </div>
              <div class="tl-content">
                <div class="tl-header">
                  <span class="tl-ts">{fmtTs(ev.ts)}</span>
                  <span class="tl-type" style="color:{timelineColor(ev)}">{ev.type.toUpperCase()}</span>
                  {#if ev.session}<span class="tl-session">{ev.session.substring(0, 20)}</span>{/if}
                  {#if ev.user}<span class="tl-user">{ev.user.substring(0, 8)}</span>{/if}
                  {#if ev.ip}<span class="tl-ip">{ev.ip}</span>{/if}
                </div>
                <div class="tl-body">{timelineLabel(ev)}</div>
              </div>
            </div>
          {/each}
        {/if}
      </div>
    </div>
    {/if}

    {#if opsTab === 'EXFIL'}
    <div class="exfil-wrap">
      <div class="toolbar">
        <select bind:value={exfilTagFilter} class="sm-select">
          <option value="">All Tags</option>
          {#each exfilTags as t}
            <option value={t}>{t}</option>
          {/each}
        </select>
        <select bind:value={exfilSessionFilter} class="sm-select" style="max-width:200px">
          <option value="">All Sessions</option>
          {#each exfilSessions as s}
            <option value={s}>{s.substring(0, 28)}</option>
          {/each}
        </select>
        <button class="tbtn" on:click={loadExfil} disabled={exfilLoading}>
          {exfilLoading ? 'Loading...' : 'Refresh'}
        </button>
        <span class="info-txt ml-auto">{filteredExfil.length} file(s)</span>
      </div>

      <div class="exfil-table">
        {#if filteredExfil.length === 0 && !exfilLoading}
          <div class="empty-msg padded">No exfil files yet.</div>
        {:else}
          <div class="exfil-header">
            <span class="exfil-col-tag">TAG</span>
            <span class="exfil-col-name">FILENAME</span>
            <span class="exfil-col-session">SESSION</span>
            <span class="exfil-col-size">SIZE</span>
            <span class="exfil-col-ts">DATE</span>
            <span class="exfil-col-dl">DL</span>
          </div>
          {#each filteredExfil as f}
            <div class="exfil-row">
              <span class="exfil-col-tag">
                <span class="exfil-pill" style="color:{exfilTagColor(f.tag)};border-color:{exfilTagColor(f.tag)}33">{f.tag || '?'}</span>
              </span>
              <span class="exfil-col-name">
                {#if isImgTag(f.tag)}
                  <button class="exfil-img-btn" on:click={() => lightbox.set({ src: exfilFileUrl(f), name: f.filename })}>
                    {#if !f.spoke_id}<img src={thumbUrl(f.rel_path)} alt={f.filename} class="exfil-thumb"
                      on:error={(e) => (e.currentTarget.style.display = 'none')} />{/if}
                    <span class="exfil-fname">{f.filename}</span>
                  </button>
                {:else}
                  <span class="exfil-fname">{f.filename}</span>
                {/if}
                {#if f.spoke_id}<span class="exfil-spoke-badge" title="Spoke: {f.spoke_id}">{f.spoke_id}</span>{/if}
              </span>
              <span class="exfil-col-session">{f.session?.substring(0, 18) || '—'}</span>
              <span class="exfil-col-size">{formatBytes(f.size)}</span>
              <span class="exfil-col-ts">{fmtTs(f.ts)}</span>
              <span class="exfil-col-dl">
                {#if f.spoke_id && !spokesMap[f.spoke_id]}
                  <span class="exfil-dl exfil-dl-offline" title="Spoke offline">—</span>
                {:else}
                  <a href={exfilFileUrl(f)} download={f.filename} class="exfil-dl" title="Download">↓</a>
                {/if}
              </span>
            </div>
          {/each}
        {/if}
      </div>
    </div>
    {/if}

    {#if opsTab === 'BULK'}
    <div class="bulk-wrap">
      <div class="toolbar">
        <button class="stab" class:active={bulkMode === 'select'} on:click={() => bulkMode = 'select'}>Select Sessions</button>
        <button class="stab" class:active={bulkMode === 'filter'} on:click={() => bulkMode = 'filter'}>Filter</button>
      </div>

      {#if bulkMode === 'select'}
      <div class="bulk-sessions">
        <div class="bulk-actions-bar">
          <button class="tbtn" on:click={selectAllSessions}>Select All</button>
          <button class="tbtn" on:click={clearBulkSelection}>Clear</button>
          <span class="info-txt">{bulkSelectedSessions.size} selected</span>
        </div>
        <div class="bulk-session-list">
          {#each $sessions as s}
            <label class="bulk-session-item">
              <input type="checkbox" checked={bulkSelectedSessions.has(s.id)}
                on:change={() => toggleBulkSession(s.id)} />
              <span class="bulk-sid">{sessionLabel(s)}</span>
              <span class="bulk-addr">{s.addr}</span>
              <span class="bulk-os">{s.os || '?'}</span>
            </label>
          {/each}
          {#if $sessions.length === 0}
            <div class="empty-msg padded">No active sessions.</div>
          {/if}
        </div>
      </div>
      {:else}
      <div class="toolbar" style="border-top:none;padding-top:0">
        <input type="text" bind:value={bulkFilterTag} placeholder="Tag filter" class="sm-input" style="max-width:150px" />
        <input type="text" bind:value={bulkFilterOs} placeholder="OS (e.g. windows)" class="sm-input" style="max-width:150px" />
        <span class="info-txt" style="color:{bulkFilterPreview > 0 ? 'var(--green)' : 'var(--text-3)'}">{bulkFilterPreview} match</span>
      </div>
      {/if}

      <div class="toolbar">
        <input type="text" bind:value={bulkCmd} placeholder="Command (e.g. recon)" class="sm-input" style="max-width:160px"
          on:keydown={e => e.key === 'Enter' && sendBulkCommand()} />
        <input type="text" bind:value={bulkArg} placeholder="Arguments (optional)" class="sm-input" style="flex:1;max-width:300px" />
        <button class="tbtn" on:click={sendBulkCommand}
          disabled={bulkSending || !bulkCmd.trim() || (bulkMode === 'select' && bulkSelectedSessions.size === 0)}>
          {bulkSending ? 'Sending...' : 'Send to All'}
        </button>
      </div>

      {#if bulkResults}
      <div class="bulk-results">
        {#if bulkResults.error}
          <div class="empty-msg padded" style="color:var(--red)">{bulkResults.error}</div>
        {:else}
          <div class="bulk-summary">Sent to {bulkResults.sent} session(s)</div>
          {#each bulkResults.results || [] as r}
            <div class="bulk-result-row">
              <span class="bulk-sid">{r.session?.substring(0, 24)}</span>
              <span class="bulk-status" style="color:{r.ok ? 'var(--green)' : 'var(--red)'}">{r.ok ? 'OK' : r.error || 'Failed'}</span>
            </div>
          {/each}
        {/if}
      </div>
      {/if}
    </div>
    {/if}

    {#if opsTab === 'SCHEDULE'}
    <div class="sched-wrap">
      <div class="toolbar">
        <select bind:value={schedSessionId} class="sm-select" style="max-width:220px">
          <option value="">Select session...</option>
          {#each $sessions as s}
            <option value={s.id}>{sessionLabel(s)} ({s.addr})</option>
          {/each}
        </select>
        <input type="text" bind:value={schedCmd} placeholder="Command" class="sm-input" style="max-width:120px" />
        <input type="text" bind:value={schedArg} placeholder="Arg" class="sm-input" style="max-width:120px" />
        <input type="text" bind:value={schedCron} placeholder="*/30 * * * *" class="sm-input"
          class:cron-invalid={schedCron.trim() && !cronValid}
          style="max-width:180px"
          on:keydown={e => e.key === 'Enter' && cronValid && createSchedule()} />
        <button class="tbtn" on:click={createSchedule}
          disabled={schedCreating || !schedSessionId || !schedCmd.trim() || !schedCron.trim() || !cronValid}>
          {schedCreating ? 'Creating...' : 'Add Schedule'}
        </button>
        <button class="tbtn ml-auto" on:click={loadSchedules}>Refresh</button>
      </div>

      <div class="sched-help">
        <div class="cron-chips">
          {#each CRON_PRESETS as p}
          <button class="cron-chip" class:cron-chip-active={schedCron === p.value}
            on:click={() => schedCron = p.value}>{p.label}</button>
          {/each}
        </div>
        <div class="cron-feedback">
          {#if schedCron.trim() && !cronValid}
            <span class="cron-err">Invalid cron expression — must be 5 fields: minute hour day month weekday</span>
          {:else if cronHuman}
            <span class="cron-human">{cronHuman}</span>
          {:else}
            <span class="info-txt" style="font-size:0.65rem">Format: minute hour day month weekday &nbsp;·&nbsp; e.g. <code>0 3 * * *</code> = daily 3am</span>
          {/if}
        </div>
      </div>

      <div class="sched-table">
        {#if schedules.length === 0 && !schedLoading}
          <div class="empty-msg padded">No scheduled commands yet.</div>
        {:else}
          <div class="sched-header">
            <span class="sched-col-session">SESSION</span>
            <span class="sched-col-cmd">COMMAND</span>
            <span class="sched-col-cron">CRON</span>
            <span class="sched-col-next">NEXT RUN</span>
            <span class="sched-col-last">LAST RUN</span>
            <span class="sched-col-status">STATUS</span>
            <span class="sched-col-actions">ACTIONS</span>
          </div>
          {#each schedules as sc}
            <div class="sched-row">
              <span class="sched-col-session">{sc.session_id?.substring(0, 20) || '?'}</span>
              <span class="sched-col-cmd">{sc.command}{sc.arg ? `:${sc.arg}` : ''}</span>
              <span class="sched-col-cron"><code>{sc.schedule_cron}</code></span>
              <span class="sched-col-next">{fmtTs(sc.next_run)}</span>
              <span class="sched-col-last">{sc.last_run ? fmtTs(sc.last_run) : '—'}</span>
              <span class="sched-col-status" style="color:{sc.enabled ? 'var(--green)' : 'var(--text-3)'}">
                {sc.enabled ? 'ACTIVE' : 'PAUSED'}
              </span>
              <span class="sched-col-actions">
                <button class="tbtn" style="font-size:0.6rem;padding:2px 6px" on:click={() => toggleSchedule(sc.id)}>
                  {sc.enabled ? 'Pause' : 'Enable'}
                </button>
                <button class="del-btn-sm" on:click={() => deleteSchedule(sc.id)}>x</button>
              </span>
            </div>
          {/each}
        {/if}
      </div>
    </div>
    {/if}

    {#if opsTab === 'PLAYBOOKS'}
    <div class="pb-wrap">
      <div class="toolbar">
        <span class="section-title" style="font-size:0.65rem">CREATE PLAYBOOK</span>
        <button class="tbtn ml-auto" on:click={loadPlaybooks}>Refresh</button>
      </div>

      {#if pbExamples.length > 0}
      <div class="pb-examples">
        <span class="info-txt">Load from example:</span>
        {#each pbExamples as ex}
          <button class="tbtn" style="font-size:0.62rem" on:click={() => loadExample(ex)}>{ex.name}</button>
        {/each}
      </div>
      {/if}

      <div class="pb-form">
        <div class="pb-form-row">
          <input type="text" bind:value={pbName} placeholder="Playbook name" class="sm-input" style="flex:1;max-width:220px" />
          <input type="text" bind:value={pbDesc} placeholder="Description" class="sm-input" style="flex:2;max-width:400px" />
          <select bind:value={pbTrigger} class="sm-select">
            <option value="manual">Manual</option>
            <option value="on_session_new">On New Session</option>
            <option value="on_schedule">On Schedule</option>
          </select>
          {#if pbTrigger !== 'manual'}
            <input type="text" bind:value={pbTriggerConfig} placeholder='Config JSON (e.g. {"{"}\"os_filter\":\"windows\"{"}"})' class="sm-input" style="max-width:250px" />
          {/if}
        </div>

        <div class="pb-steps-label">Steps:</div>
        {#each pbSteps as step, i}
          <div class="pb-step-block">
            <div class="pb-step-row">
              <span class="pb-step-num">{i + 1}.</span>
              <select bind:value={step.type} class="sm-select" style="width:120px"
                on:change={() => onStepTypeChange(step)}>
                <option value="cmd">Command</option>
                <option value="sleep">Sleep</option>
                <option value="wait_exfil">Wait for exfil</option>
                <option value="msf_tunnel">MSF Tunnel</option>
                <option value="msf_module">MSF Module</option>
                <option value="condition">Condition</option>
              </select>

              {#if step.type === 'cmd'}
                <input type="text" bind:value={step.command} placeholder="command" class="sm-input" style="max-width:130px" />
                <input type="text" bind:value={step.arg} placeholder="arg (optional)" class="sm-input" style="max-width:130px" />
                <label class="pb-wait-lbl">
                  then wait
                  <input type="number" bind:value={step.wait_seconds} min="0" max="300" class="sm-input" style="width:46px" />
                  s
                </label>
              {:else if step.type === 'sleep'}
                <label class="pb-wait-lbl">
                  Duration:
                  <input type="number" bind:value={step.duration_seconds} min="1" max="300" class="sm-input" style="width:56px" />
                  s
                </label>
              {:else if step.type === 'wait_exfil'}
                <label class="pb-wait-lbl">
                  Tag:
                  <input type="text" bind:value={step.tag_name} placeholder="e.g. RECON" class="sm-input" style="width:90px;text-transform:uppercase" />
                </label>
                <label class="pb-wait-lbl">
                  Timeout:
                  <input type="number" bind:value={step.timeout_seconds} min="5" max="600" class="sm-input" style="width:52px" />
                  s
                </label>
              {:else if step.type === 'msf_tunnel'}
                <label class="pb-wait-lbl">
                  Timeout:
                  <input type="number" bind:value={step.timeout} min="10" max="300" class="sm-input" style="width:52px" />
                  s
                </label>
              {:else if step.type === 'msf_module'}
                <input type="text" bind:value={step.module} placeholder="post/multi/recon/local_exploit_suggester" class="sm-input" style="max-width:260px" />
                <select bind:value={step.module_type} class="sm-select" style="width:80px">
                  <option value="post">post</option>
                  <option value="exploit">exploit</option>
                  <option value="auxiliary">auxiliary</option>
                </select>
                <label class="pb-wait-lbl">
                  wait
                  <input type="number" bind:value={step.wait_seconds} min="0" max="300" class="sm-input" style="width:46px" />
                  s
                </label>
              {:else if step.type === 'condition'}
                <select bind:value={step.check} class="sm-select" style="width:140px">
                  <option value="os_contains">OS contains</option>
                  <option value="exfil_contains">Exfil contains</option>
                  <option value="has_msf_tunnel">Has MSF tunnel</option>
                  <option value="has_priv">Has priv</option>
                </select>
                <input type="text" bind:value={step.value} placeholder="value" class="sm-input" style="width:80px" />
                <label class="pb-wait-lbl">
                  then→
                  <input type="number" bind:value={step.then_step} min="0" class="sm-input" style="width:36px" title="Step index (0-based) to jump to if true" />
                </label>
                <label class="pb-wait-lbl">
                  else→
                  <input type="number" bind:value={step.else_step} min="0" class="sm-input" style="width:36px" title="Step index (0-based) to jump to if false" />
                </label>
              {/if}
              <button class="del-btn-sm" on:click={() => removeStep(i)}>x</button>
            </div>
            <div class="pb-step-hint">
              {#if step.type === 'cmd'}
                Send a command to the implant, then optionally wait before the next step.
              {:else if step.type === 'sleep'}
                Pause execution for a fixed number of seconds before the next step.
              {:else if step.type === 'wait_exfil'}
                Pause and wait until an exfil file with the given tag arrives (or timeout expires).
              {:else if step.type === 'msf_tunnel'}
                Establish a Meterpreter tunnel for this session, then wait until running.
              {:else if step.type === 'msf_module'}
                Run an MSF post/exploit/auxiliary module. SESSION is auto-set from the active tunnel.
              {:else if step.type === 'condition'}
                Branch the playbook. then→ / else→ are 0-based step indices to jump to.
              {/if}
            </div>
          </div>
        {/each}
        <div class="pb-step-actions">
          <button class="tbtn" on:click={addStep}>+ Add Step</button>
          <button class="tbtn" on:click={createPlaybook}
            disabled={pbCreating || !pbName.trim() || pbSteps.length === 0}>
            {pbCreating ? 'Creating...' : 'Create Playbook'}
          </button>
        </div>
      </div>

      <div class="pb-list-section">
        <div class="section-head" style="margin-top:0.5rem">
          <span class="section-title">PLAYBOOKS ({playbooks.length})</span>
        </div>

        {#if playbooks.length === 0 && !pbLoading}
          <div class="empty-msg padded">No playbooks yet. Create one above or load an example.</div>
        {:else}
          {#each playbooks as pb (pb.id)}
            <div class="pb-card">
              <div class="pb-card-row" on:click={() => pbExpanded = {...pbExpanded, [pb.id]: !pbExpanded[pb.id]}}
                role="button" tabindex="0">
                <span class="toggle-icon">{pbExpanded[pb.id] ? '▼' : '▶'}</span>
                <span class="pb-card-name">{pb.name}</span>
                <span class="pb-card-trigger" style="color:{pb.trigger_type === 'manual' ? 'var(--text-3)' : 'var(--amber)'}">
                  {pb.trigger_type}
                </span>
                <span class="pb-card-status" style="color:{pb.enabled ? 'var(--green)' : 'var(--text-3)'}">
                  {pb.enabled ? 'ON' : 'OFF'}
                </span>
                <span class="pb-card-ts">{fmtTs(pb.created_at)}</span>
                <button class="tbtn" style="font-size:0.6rem;padding:2px 6px" on:click|stopPropagation={() => togglePlaybook(pb.id)}>
                  {pb.enabled ? 'Disable' : 'Enable'}
                </button>
                <button class="del-btn-sm" on:click|stopPropagation={() => deletePlaybook(pb.id)}>x</button>
              </div>

              {#if pbExpanded[pb.id]}
              <div class="pb-card-detail">
                {#if pb.description}<div class="pb-card-desc">{pb.description}</div>{/if}
                <div class="pb-card-steps">
                  {#each parseSteps(pb.steps_json) as step, i}
                    <div class="pb-step-view">
                      <span class="pb-step-num">{i + 1}.</span>
                      {#if step.type === 'cmd'}
                        <span class="pb-step-type-badge">cmd</span>
                        <span class="pb-step-cmd">{step.command}{step.arg ? `:${step.arg}` : ''}</span>
                        {#if step.wait_seconds}<span class="pb-step-wait">+{step.wait_seconds}s</span>{/if}
                      {:else if step.type === 'sleep' || step.type === 'wait'}
                        <span class="pb-step-type-badge pb-badge-sleep">sleep</span>
                        <span class="pb-step-wait">{step.duration_seconds || step.seconds || 5}s</span>
                      {:else if step.type === 'wait_exfil'}
                        <span class="pb-step-type-badge pb-badge-exfil">wait_exfil</span>
                        <span class="pb-step-cmd">{step.tag_name || '?'}</span>
                        <span class="pb-step-wait">timeout {step.timeout_seconds || 60}s</span>
                      {:else}
                        <span class="pb-step-type-badge">{step.type}</span>
                      {/if}
                    </div>
                  {/each}
                </div>
                <div class="pb-run-bar">
                  <select bind:value={pbRunSession} class="sm-select" style="max-width:220px">
                    <option value="">Select session to run on...</option>
                    {#each $sessions as s}
                      <option value={s.id}>{sessionLabel(s)} ({s.addr})</option>
                    {/each}
                  </select>
                  <button class="tbtn" on:click={() => runPlaybook(pb.id, pbRunSession)} disabled={!pbRunSession}>
                    Run Now
                  </button>
                </div>
                {#if pbRunLog[pb.id]?.length}
                <div class="pb-run-log">
                  <span class="detail-label" style="margin-top:0.4rem;display:block">RUN LOG (SESSION)</span>
                  {#each [...(pbRunLog[pb.id] || [])].reverse() as entry}
                    <div class="pb-run-entry">
                      <span class="pb-run-ts">{fmtTs(entry.ts)}</span>
                      <span class="pb-run-sid">{entry.session?.substring(0, 18)}</span>
                      <span class="pb-run-status" style="color:{entry.ok ? 'var(--green)' : 'var(--red)'}">{entry.ok ? 'OK' : entry.error || 'Failed'}</span>
                    </div>
                  {/each}
                </div>
                {/if}
              </div>
              {/if}
            </div>
          {/each}
        {/if}
      </div>
    </div>
    {/if}

  </div>
</div>

<style>
  .ops-layout { display: flex; flex-direction: column; flex: 1; overflow: hidden }
  .ops-tabs {
    display: flex;
    border-bottom: 1px solid var(--border);
    background: var(--bg-2);
    flex-shrink: 0;
  }
  .stab {
    padding: 0.5rem 0.9rem;
    font-family: -apple-system, 'Segoe UI', system-ui, sans-serif;
    font-size: 13px;
    font-weight: 500;
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    color: var(--text-3);
    cursor: pointer;
    transition: color 0.12s, border-color 0.12s;
    white-space: nowrap;
  }
  .stab:hover { color: var(--text-2) }
  .stab.active { color: var(--text); border-bottom-color: var(--accent) }
  .stab:disabled { cursor: not-allowed }
  .ops-content { flex: 1; overflow-y: auto }

  /* ── Campaign hub (new) ── */
  .camp-hub { padding: 1.25rem; display: flex; flex-direction: column; gap: 1rem; }

  .camp-hub-header {
    display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px;
  }
  .camp-hub-title-row { display: flex; align-items: center; gap: 10px; }
  .camp-hub-title {
    font-family: var(--mono); font-size: 11px; font-weight: 700;
    letter-spacing: 0.14em; color: var(--text-3);
  }
  .camp-active-badge {
    display: flex; align-items: center; gap: 5px;
    font-family: var(--mono); font-size: 11px; color: var(--accent);
    background: var(--accent-dim, rgba(91,142,240,0.1));
    border: 1px solid var(--accent); border-radius: 4px; padding: 2px 8px;
  }
  .camp-active-dot {
    width: 6px; height: 6px; border-radius: 50%;
    background: var(--accent); flex-shrink: 0;
    animation: pulse-dot 2s infinite;
  }
  @keyframes pulse-dot {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.4; }
  }
  .camp-all-badge {
    font-family: var(--mono); font-size: 10px; color: var(--text-3);
    border: 1px solid var(--border); border-radius: 4px; padding: 2px 8px;
  }
  .camp-hub-actions { display: flex; gap: 6px; }
  .tbtn-ghost {
    background: transparent; border-color: var(--border);
    color: var(--text-3);
  }
  .camp-msg {
    font-family: var(--mono); font-size: 0.72rem; color: var(--green);
  }

  /* Create modal */
  .camp-modal-backdrop {
    position: fixed; inset: 0; z-index: 200;
    background: rgba(0,0,0,0.6);
    display: flex; align-items: center; justify-content: center;
  }
  .camp-modal {
    background: var(--bg-2); border: 1px solid var(--border);
    border-radius: 8px; width: 420px; max-width: calc(100vw - 32px);
    box-shadow: 0 16px 48px rgba(0,0,0,0.5);
  }
  .camp-modal-head {
    display: flex; align-items: center; justify-content: space-between;
    padding: 14px 18px; border-bottom: 1px solid var(--border);
  }
  .camp-modal-title {
    font-family: var(--mono); font-size: 13px; font-weight: 700; color: var(--text);
  }
  .camp-modal-close {
    background: none; border: none; color: var(--text-3); cursor: pointer;
    font-size: 14px; padding: 2px 6px;
  }
  .camp-modal-close:hover { color: var(--text); }
  .camp-modal-body { padding: 18px; display: flex; flex-direction: column; }
  .camp-modal-label {
    font-family: var(--mono); font-size: 10px; font-weight: 700;
    letter-spacing: 0.1em; color: var(--text-3); margin-bottom: 5px;
    display: block;
  }
  .camp-modal-foot {
    padding: 12px 18px; border-top: 1px solid var(--border);
    display: flex; justify-content: flex-end;
  }

  /* Cards grid */
  .camp-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
    gap: 12px;
  }
  .camp-card-v2 {
    background: var(--bg-2); border: 1px solid var(--border);
    border-radius: 8px; display: flex; flex-direction: column; gap: 0;
    overflow: hidden; transition: border-color 0.15s;
  }
  .camp-card-v2:hover { border-color: var(--border-h, var(--text-3)); }
  .camp-card-active { border-color: var(--accent) !important; }
  .camp-card-top { padding: 14px 16px 10px; }
  .camp-card-name-row { display: flex; align-items: center; gap: 8px; margin-bottom: 4px; }
  .camp-card-name {
    font-family: var(--mono); font-size: 13px; font-weight: 700; color: var(--text);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .camp-card-active-pill {
    font-family: var(--mono); font-size: 9px; font-weight: 700;
    letter-spacing: 0.1em; padding: 2px 6px; border-radius: 3px;
    background: var(--accent); color: #fff; flex-shrink: 0;
  }
  .camp-card-desc {
    font-size: 12px; color: var(--text-3); line-height: 1.4;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .camp-card-stats {
    display: grid; grid-template-columns: repeat(4, 1fr);
    border-top: 1px solid var(--border); border-bottom: 1px solid var(--border);
    background: var(--bg-3);
  }
  .camp-stat {
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    padding: 10px 4px; gap: 2px;
    border-right: 1px solid var(--border);
  }
  .camp-stat:last-child { border-right: none; }
  .camp-stat-val {
    font-family: var(--mono); font-size: 16px; font-weight: 700; color: var(--text);
    font-variant-numeric: tabular-nums; line-height: 1;
  }
  .camp-stat-label {
    font-family: var(--mono); font-size: 9px; color: var(--text-3); letter-spacing: 0.06em;
  }
  .camp-card-meta { padding: 6px 16px; }
  .camp-card-date { font-family: var(--mono); font-size: 10px; color: var(--text-3); }
  .camp-card-actions {
    display: flex; gap: 6px; padding: 10px 16px; border-top: 1px solid var(--border);
    background: var(--bg-3);
  }
  .camp-btn {
    flex: 1; padding: 6px 10px; border-radius: 5px; font-family: var(--mono);
    font-size: 11px; font-weight: 600; letter-spacing: 0.04em; cursor: pointer;
    border: 1px solid var(--border); transition: background 0.12s, color 0.12s;
    background: transparent; color: var(--text-2);
  }
  .camp-btn:hover { background: var(--bg-2); }
  .camp-btn-activate {
    border-color: var(--accent); color: var(--accent);
  }
  .camp-btn-activate:hover { background: var(--accent-dim, rgba(91,142,240,0.1)); }
  .camp-btn-deactivate { color: var(--text-3); }
  .camp-btn-del { flex: 0 0 auto; color: var(--text-3); }
  .camp-btn-del:hover { color: var(--red); border-color: var(--red); }
  .camp-btn-members-open { border-color: var(--accent); color: var(--accent); }

  /* Member panel */
  .camp-members-panel {
    border-top: 1px solid var(--border); padding: 12px 16px;
    background: var(--bg-3); display: flex; flex-direction: column; gap: 10px;
  }
  .camp-members-empty { font-size: 12px; color: var(--text-3); text-align: center; padding: 4px 0; }
  .camp-member-list { display: flex; flex-direction: column; gap: 6px; }
  .camp-member-row {
    display: flex; align-items: center; gap: 8px;
    padding: 5px 8px; background: var(--bg-2); border-radius: 4px;
  }
  .camp-member-name { flex: 1; font-size: 12px; color: var(--text); font-family: var(--mono); }
  .camp-member-badge {
    font-size: 10px; font-weight: 700; letter-spacing: 0.05em;
    padding: 2px 7px; border-radius: 3px;
    background: var(--bg-3); color: var(--text-3);
  }
  .camp-role-admin { color: var(--accent); background: var(--accent-dim, rgba(91,142,240,0.12)); }
  .camp-role-operator { color: var(--green, #4caf7d); }
  .camp-member-remove {
    background: none; border: none; color: var(--text-3); cursor: pointer;
    font-size: 14px; line-height: 1; padding: 0 2px;
  }
  .camp-member-remove:hover { color: var(--red); }
  .camp-add-member { display: flex; flex-direction: column; gap: 6px; }
  .camp-add-bottom { display: flex; gap: 6px; align-items: center; }
  .camp-assign-section {
    border-top: 1px solid var(--border); padding-top: 10px;
    display: flex; flex-direction: column; gap: 6px;
  }
  .camp-assign-title {
    font-size: 10px; font-weight: 700; letter-spacing: .08em;
    color: var(--text-3); margin-bottom: 2px;
  }
  .camp-assign-row { display: flex; gap: 6px; align-items: center; }
  .camp-assign-btn { padding: 5px 10px; white-space: nowrap; flex-shrink: 0; }
  .camp-member-search-wrap { position: relative; flex: 1; min-width: 0; }
  .camp-member-input {
    width: 100%; box-sizing: border-box;
    background: var(--bg-2); border: 1px solid var(--border);
    color: var(--text); border-radius: 4px; padding: 5px 8px;
    font-size: 12px; font-family: var(--mono); outline: none;
  }
  .camp-member-input:focus { border-color: var(--accent); }
  .camp-member-dd {
    position: absolute; top: 100%; left: 0; right: 0; z-index: 60;
    background: var(--bg-2); border: 1px solid var(--border);
    border-radius: 4px; box-shadow: 0 4px 12px rgba(0,0,0,0.3);
    margin-top: 2px; max-height: 160px; overflow-y: auto;
  }
  .camp-member-dd-item {
    display: block; width: 100%; text-align: left;
    padding: 7px 10px; font-size: 12px; font-family: var(--mono);
    background: none; border: none; color: var(--text); cursor: pointer;
  }
  .camp-member-dd-item:hover { background: var(--bg-3); }
  .camp-role-sel {
    background: var(--bg-2); border: 1px solid var(--border);
    color: var(--text-2); border-radius: 4px; padding: 5px 6px;
    font-size: 12px; font-family: var(--mono); cursor: pointer; flex-shrink: 0;
  }

  /* Empty state */
  .camp-empty-state {
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    padding: 60px 24px; gap: 12px; text-align: center;
  }
  .camp-empty-icon { color: var(--text-3); margin-bottom: 4px; }
  .camp-empty-text { font-size: 15px; font-weight: 600; color: var(--text-2); }
  .camp-empty-sub { font-size: 13px; color: var(--text-3); max-width: 380px; line-height: 1.5; }

  /* ── Old camp CSS (kept for member management parts still in use) ── */
  .camp-wrap { padding: 1rem 1.25rem }
  .camp-create { margin-bottom: 1.5rem }
  .camp-form {
    display: flex; gap: 0.5rem; align-items: center; flex-wrap: wrap;
  }
  .camp-input { max-width: 220px; }
  .camp-desc { max-width: 300px }

  .camp-list-section { margin-top: 0.5rem }
  .camp-card {
    border: 1px solid var(--border); border-radius: 6px; margin-bottom: 0.4rem; overflow: hidden;
  }
  .camp-card.expanded { border-color: var(--border-h) }
  .camp-row {
    display: flex; align-items: center; gap: 0.6rem; padding: 0.55rem 0.75rem;
    cursor: pointer; transition: background 0.12s;
  }
  .camp-row:hover { background: var(--bg-3) }
  .camp-toggle { font-family: var(--mono); font-size: 0.7rem; color: var(--text-3); flex-shrink: 0; width: 14px; }
  .camp-info { flex: 1; min-width: 0 }
  .camp-name { font-family: var(--mono); font-size: 0.78rem; font-weight: 600; color: var(--text); display: block; }
  .camp-desc-text { font-family: var(--mono); font-size: 0.65rem; color: var(--text-3); display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .camp-date { font-family: var(--mono); font-size: 0.62rem; color: var(--text-3); flex-shrink: 0; }

  .camp-detail {
    padding: 0.5rem 0.75rem 0.75rem;
    border-top: 1px solid var(--border);
    background: var(--bg-2);
    display: flex;
    flex-direction: column;
    gap: 0.8rem;
  }
  .camp-detail-section { }
  .detail-label {
    font-family: var(--mono);
    font-size: 0.58rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--text-3);
    display: block;
    margin-bottom: 0.35rem;
  }
  .detail-empty {
    font-family: var(--mono);
    font-size: 0.68rem;
    color: var(--text-3);
  }
  .member-list { margin-bottom: 0.4rem }
  .member-row {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.2rem 0;
    font-family: var(--mono);
    font-size: 0.68rem;
  }
  .member-uid { color: var(--text-2); flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap }
  .member-role {
    font-size: 0.6rem;
    font-weight: 700;
    color: var(--text-3);
    padding: 1px 5px;
    border: 1px solid var(--border);
    border-radius: 3px;
  }
  .member-role.role-admin { color: var(--amber); border-color: rgba(250, 204, 21, 0.3) }
  .member-add {
    display: flex;
    gap: 0.4rem;
    align-items: flex-start;
  }
  .member-search-wrap { position: relative; flex: 1; min-width: 0 }
  .member-dropdown {
    position: absolute; top: 100%; left: 0; right: 0; z-index: 50;
    background: var(--bg-2); border: 1px solid var(--border);
    border-top: none; border-radius: 0 0 4px 4px;
    max-height: 160px; overflow-y: auto;
  }
  .member-match {
    display: block; width: 100%; text-align: left;
    padding: 0.3rem 0.5rem; background: transparent; border: none;
    font-family: var(--mono); font-size: 0.7rem; color: var(--text-2);
    cursor: pointer;
  }
  .member-match:hover { background: var(--bg-3); color: var(--text) }
  .member-resolved {
    display: block; font-family: var(--mono); font-size: 0.6rem;
    color: var(--green); padding: 2px 0;
  }
  .assign-row {
    display: flex;
    gap: 0.4rem;
    align-items: center;
    margin-bottom: 0.3rem;
  }

  .sm-input {
    padding: 0.28rem 0.5rem;
    font-size: 0.72rem;
  }
  .sm-select {
    padding: 0.28rem 0.5rem;
    background: var(--bg-3);
    border: 1px solid var(--border);
    color: var(--text-2);
    font-family: var(--mono);
    font-size: 0.72rem;
    border-radius: 4px;
    cursor: pointer;
  }

  .toolbar {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.5rem 0.75rem;
    border-bottom: 1px solid var(--border);
    flex-shrink: 0;
    flex-wrap: wrap;
    background: var(--bg-2);
  }

  .loot-wrap { display: flex; flex-direction: column; height: 100% }
  .loot-mode-bar {
    display: flex;
    border-bottom: 1px solid var(--border);
    background: var(--bg);
  }
  .loot-table, .cred-table { flex: 1; overflow-y: auto }
  .loot-item { border-bottom: 1px solid #1e1e1e }
  .loot-row {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    padding: 0.45rem 0.75rem;
    cursor: pointer;
    transition: background 0.12s;
  }
  .loot-row:hover { background: var(--bg-2) }
  .loot-type {
    font-family: var(--mono);
    font-size: 0.68rem;
    font-weight: 700;
    width: 90px;
    flex-shrink: 0;
  }
  .loot-source {
    font-family: var(--mono);
    font-size: 0.68rem;
    color: var(--text-2);
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .loot-session {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
    width: 140px;
    flex-shrink: 0;
  }
  .loot-ts {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
    width: 130px;
    flex-shrink: 0;
    text-align: right;
  }
  .toggle-icon {
    font-family: var(--mono);
    color: var(--text-3);
    font-size: 0.7rem;
    flex-shrink: 0;
  }
  .loot-data {
    padding: 0.6rem 0.9rem;
    font-family: var(--mono);
    font-size: 0.68rem;
    color: #34d399;
    background: #020406;
    overflow-x: auto;
    max-height: 240px;
    overflow-y: auto;
    white-space: pre-wrap;
    border-top: 1px solid var(--border);
  }

  .cred-header, .cred-row {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.4rem 0.75rem;
    font-family: var(--mono);
  }
  .cred-header {
    font-size: 0.58rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: var(--text-3);
    border-bottom: 1px solid var(--border);
    background: var(--bg-2);
    position: sticky;
    top: 0;
  }
  .cred-row {
    font-size: 0.72rem;
    border-bottom: 1px solid #1e1e1e;
  }
  .cred-row:hover { background: var(--bg-2) }
  .cred-col-user { width: 160px; flex-shrink: 0 }
  .cred-col-pass { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap }
  .cred-col-domain { width: 140px; flex-shrink: 0 }
  .cred-col-source { width: 100px; flex-shrink: 0 }
  .cred-col-ts { width: 130px; flex-shrink: 0; text-align: right }
  .cred-val { color: var(--text-2) }
  .cred-pass { color: var(--red) }

  /* ── Timeline ── */
  .timeline-wrap { display: flex; flex-direction: column; height: 100% }
  .tl-chart {
    flex-shrink: 0; border-bottom: 1px solid var(--border);
    background: var(--bg-2); padding: 0.5rem 0.75rem 0;
  }
  .tl-chart-svg { width: 100%; height: 64px; display: block; }
  .tl-chart-labels { display: flex; justify-content: space-between; margin-top: 2px; padding-bottom: 4px; }
  .tl-chart-label { font-family: var(--mono); font-size: 0.55rem; color: var(--text-3); }
  .tl-day-sep {
    display: flex; align-items: center; gap: 0.5rem;
    padding: 0.4rem 0.75rem; color: var(--text-3); font-family: var(--mono); font-size: 0.6rem;
  }
  .tl-day-sep::before, .tl-day-sep::after { content: ''; flex: 1; height: 1px; background: var(--border); }
  .timeline-list { flex: 1; overflow-y: auto; padding: 0.5rem 0 }
  .tl-row {
    display: flex;
    gap: 0;
    padding: 0 0.75rem;
  }
  .tl-dot-col {
    display: flex;
    flex-direction: column;
    align-items: center;
    width: 28px;
    flex-shrink: 0;
    padding-top: 2px;
  }
  .tl-dot {
    width: 20px;
    height: 20px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: var(--mono);
    font-size: 9px;
    font-weight: 700;
    color: #fff;
    flex-shrink: 0;
  }
  .tl-line {
    width: 2px;
    flex: 1;
    background: var(--border);
    min-height: 12px;
  }
  .tl-content {
    flex: 1;
    min-width: 0;
    padding: 0.2rem 0 0.6rem 0.6rem;
  }
  .tl-header {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    flex-wrap: wrap;
  }
  .tl-ts {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
  }
  .tl-type {
    font-family: var(--mono);
    font-size: 0.6rem;
    font-weight: 700;
    letter-spacing: 0.05em;
  }
  .tl-session {
    font-family: var(--mono);
    font-size: 0.6rem;
    color: var(--text-3);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    max-width: 180px;
  }
  .tl-user, .tl-ip {
    font-family: var(--mono);
    font-size: 0.58rem;
    color: var(--text-3);
  }
  .tl-body {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--text-2);
    margin-top: 0.15rem;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  /* ── Exfil ── */
  .exfil-wrap { display: flex; flex-direction: column; height: 100% }
  .exfil-table { flex: 1; overflow-y: auto }
  .exfil-header, .exfil-row {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.38rem 0.75rem;
    font-family: var(--mono);
  }
  .exfil-header {
    font-size: 0.58rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: var(--text-3);
    border-bottom: 1px solid var(--border);
    background: var(--bg-2);
    position: sticky;
    top: 0;
  }
  .exfil-row { font-size: 0.7rem; border-bottom: 1px solid #1e1e1e }
  .exfil-row:hover { background: var(--bg-2) }
  .exfil-col-tag  { width: 90px; flex-shrink: 0 }
  .exfil-col-name { flex: 1; min-width: 0; overflow: hidden }
  .exfil-col-session { width: 160px; flex-shrink: 0; color: var(--text-3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap }
  .exfil-col-size { width: 68px; flex-shrink: 0; color: var(--text-3); text-align: right }
  .exfil-col-ts   { width: 130px; flex-shrink: 0; color: var(--text-3); text-align: right }
  .exfil-col-dl   { width: 28px; flex-shrink: 0; text-align: center }
  .exfil-pill {
    font-family: var(--mono);
    font-size: 0.57rem;
    font-weight: 700;
    padding: 1px 5px;
    border-radius: 3px;
    border: 1px solid;
    white-space: nowrap;
  }
  .exfil-img-btn {
    display: flex;
    align-items: center;
    gap: 0.35rem;
    background: none;
    border: none;
    cursor: pointer;
    padding: 0;
    max-width: 100%;
    overflow: hidden;
  }
  .exfil-thumb {
    width: 40px;
    height: 26px;
    object-fit: cover;
    border-radius: 2px;
    border: 1px solid var(--border);
    flex-shrink: 0;
  }
  .exfil-fname {
    font-family: var(--mono);
    font-size: 0.7rem;
    color: var(--text-2);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .exfil-dl {
    font-family: var(--mono);
    font-size: 0.82rem;
    font-weight: 700;
    color: var(--text-3);
    text-decoration: none;
    padding: 1px 3px;
    border-radius: 2px;
    transition: color 0.12s;
  }
  .exfil-dl:hover { color: var(--accent) }
  .exfil-dl-offline { cursor: default; color: var(--text-3) }
  .exfil-spoke-badge {
    font-size: 0.5rem; padding: 1px 4px; border-radius: 3px;
    background: rgba(99,102,241,0.15); color: #818cf8;
    border: 1px solid rgba(99,102,241,0.3);
    font-family: var(--mono); margin-left: 4px; vertical-align: middle;
  }

  /* ── Bulk Commands ── */
  .bulk-wrap { display: flex; flex-direction: column; height: 100% }
  .bulk-sessions { flex: 1; overflow-y: auto; max-height: 300px }
  .bulk-actions-bar {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.4rem 0.75rem;
    background: var(--bg);
    border-bottom: 1px solid var(--border);
  }
  .bulk-session-list { padding: 0.3rem 0 }
  .bulk-session-item {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.25rem 0.75rem;
    font-family: var(--mono);
    font-size: 0.7rem;
    cursor: pointer;
  }
  .bulk-session-item:hover { background: var(--bg-2) }
  .bulk-session-item input[type="checkbox"] { accent-color: var(--accent) }
  .bulk-sid {
    color: var(--text-2);
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    min-width: 0;
  }
  .bulk-addr {
    color: var(--text-3);
    font-size: 0.62rem;
    width: 120px;
    flex-shrink: 0;
  }
  .bulk-os {
    color: var(--text-3);
    font-size: 0.62rem;
    width: 60px;
    flex-shrink: 0;
  }
  .bulk-results {
    flex: 1;
    overflow-y: auto;
    padding: 0.5rem 0;
  }
  .bulk-summary {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--green);
    padding: 0.4rem 0.75rem;
    border-bottom: 1px solid var(--border);
  }
  .bulk-result-row {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.25rem 0.75rem;
    font-family: var(--mono);
    font-size: 0.68rem;
    border-bottom: 1px solid #1e1e1e;
  }
  .bulk-status { font-weight: 600; flex-shrink: 0 }

  /* ── Schedules ── */
  .sched-wrap { display: flex; flex-direction: column; height: 100% }
  .sched-help {
    padding: 0.35rem 0.75rem 0.4rem;
    border-bottom: 1px solid var(--border);
    background: var(--bg);
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
  }
  .sched-help code {
    background: var(--bg-3);
    padding: 1px 4px;
    border-radius: 3px;
    font-size: 0.68rem;
  }
  .cron-chips { display: flex; flex-wrap: wrap; gap: 0.3rem }
  .cron-chip {
    background: var(--bg-2); border: 1px solid var(--border);
    color: var(--text-2); font-family: var(--mono); font-size: 0.62rem;
    padding: 2px 8px; border-radius: 10px; cursor: pointer;
  }
  .cron-chip:hover { border-color: var(--accent); color: var(--text) }
  .cron-chip-active { border-color: var(--accent); color: var(--accent); background: var(--accent-dim) }
  .cron-feedback { min-height: 1.2em; font-size: 0.65rem }
  .cron-human { color: var(--green); font-family: var(--mono); font-size: 0.67rem }
  .cron-err { color: var(--red); font-family: var(--mono); font-size: 0.65rem }
  .cron-invalid { border-color: var(--red) !important; outline-color: var(--red) !important }
  .sched-table { flex: 1; overflow-y: auto }
  .sched-header, .sched-row {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.4rem 0.75rem;
    font-family: var(--mono);
  }
  .sched-header {
    font-size: 0.58rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: var(--text-3);
    border-bottom: 1px solid var(--border);
    background: var(--bg-2);
    position: sticky;
    top: 0;
  }
  .sched-row {
    font-size: 0.7rem;
    border-bottom: 1px solid #1e1e1e;
  }
  .sched-row:hover { background: var(--bg-2) }
  .sched-col-session { width: 160px; flex-shrink: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--text-2) }
  .sched-col-cmd    { width: 120px; flex-shrink: 0; color: var(--text) }
  .sched-col-cron   { width: 110px; flex-shrink: 0; color: var(--text-3) }
  .sched-col-next   { width: 110px; flex-shrink: 0; color: var(--text-3); text-align: right }
  .sched-col-last   { width: 110px; flex-shrink: 0; color: var(--text-3); text-align: right }
  .sched-col-status { width: 60px; flex-shrink: 0; font-weight: 700; font-size: 0.6rem }
  .sched-col-actions { display: flex; gap: 0.3rem; align-items: center }

  /* ── Playbooks ── */
  .pb-wrap { display: flex; flex-direction: column; height: 100%; overflow-y: auto }
  .pb-examples {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.4rem 0.75rem;
    border-bottom: 1px solid var(--border);
    background: var(--bg);
    flex-wrap: wrap;
  }
  .pb-form {
    padding: 0.6rem 0.75rem;
    border-bottom: 1px solid var(--border);
  }
  .pb-form-row {
    display: flex;
    gap: 0.4rem;
    align-items: center;
    flex-wrap: wrap;
    margin-bottom: 0.4rem;
  }
  .pb-steps-label {
    font-family: var(--mono);
    font-size: 0.6rem;
    font-weight: 700;
    color: var(--text-3);
    letter-spacing: 0.08em;
    margin: 0.3rem 0 0.2rem;
  }
  .pb-step-block {
    margin-bottom: 0.4rem;
    border: 1px solid var(--border);
    border-radius: 3px;
    padding: 0.3rem 0.4rem 0.2rem;
    background: var(--bg);
  }
  .pb-step-block:focus-within { border-color: var(--border-h) }
  .pb-step-row {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    margin-bottom: 0.1rem;
  }
  .pb-step-hint {
    font-family: var(--mono);
    font-size: 0.58rem;
    color: var(--text-3);
    padding-left: 26px;
  }
  .pb-step-num {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--text-3);
    width: 20px;
    flex-shrink: 0;
  }
  .pb-wait-lbl {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--text-3);
    display: flex;
    align-items: center;
    gap: 3px;
  }
  .pb-step-actions {
    display: flex;
    gap: 0.4rem;
    margin-top: 0.4rem;
  }
  .pb-list-section { padding: 0 0.75rem 0.75rem }
  .pb-card {
    border: 1px solid var(--border);
    border-radius: 6px;
    margin-bottom: 0.4rem;
    overflow: hidden;
  }
  .pb-card-row {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.45rem 0.7rem;
    cursor: pointer;
    transition: background 0.12s;
    font-family: var(--mono);
    font-size: 0.72rem;
  }
  .pb-card-row:hover { background: var(--bg-3) }
  .pb-card-name { color: var(--text); font-weight: 600; flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap }
  .pb-card-trigger { font-size: 0.6rem; font-weight: 700; flex-shrink: 0 }
  .pb-card-status { font-size: 0.6rem; font-weight: 700; flex-shrink: 0 }
  .pb-card-ts { font-size: 0.6rem; color: var(--text-3); flex-shrink: 0 }
  .pb-card-detail {
    padding: 0.5rem 0.75rem;
    border-top: 1px solid var(--border);
    background: var(--bg-2);
  }
  .pb-card-desc {
    font-family: var(--mono);
    font-size: 0.68rem;
    color: var(--text-3);
    margin-bottom: 0.4rem;
  }
  .pb-card-steps { margin-bottom: 0.4rem }
  .pb-step-view {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.15rem 0;
    font-family: var(--mono);
    font-size: 0.68rem;
  }
  .pb-step-cmd { color: var(--text); font-weight: 500 }
  .pb-step-wait { color: var(--text-3); font-size: 0.6rem }
  .pb-step-type-badge {
    font-family: var(--mono); font-size: 0.58rem; padding: 1px 5px;
    border-radius: 3px; background: var(--bg-3); color: var(--text-3);
    border: 1px solid var(--border); flex-shrink: 0;
  }
  .pb-badge-sleep { color: var(--amber,#e8a838); border-color: var(--amber,#e8a838) }
  .pb-badge-exfil { color: var(--green); border-color: var(--green) }
  .pb-run-bar {
    display: flex;
    gap: 0.4rem;
    align-items: center;
    margin-top: 0.4rem;
    padding-top: 0.4rem;
    border-top: 1px solid var(--border);
  }
  .pb-run-log { margin-top: 0.4rem }
  .pb-run-entry {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.15rem 0;
    font-family: var(--mono);
    font-size: 0.65rem;
  }
  .pb-run-ts  { color: var(--text-3); flex-shrink: 0; width: 130px }
  .pb-run-sid { color: var(--text-2); flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap }
  .pb-run-status { font-weight: 700; flex-shrink: 0 }

  .cred-copy-btn {
    background: none;
    border: 1px solid var(--border);
    border-radius: 3px;
    color: var(--text-3);
    cursor: pointer;
    font-family: var(--mono);
    font-size: 0.58rem;
    padding: 0px 4px;
    line-height: 1.3;
    transition: color 0.1s, border-color 0.1s;
    flex-shrink: 0;
  }
  .cred-copy-btn:hover { color: var(--accent); border-color: var(--accent); }
  .cred-row { display: flex; align-items: center; gap: 0.5rem; }
</style>
