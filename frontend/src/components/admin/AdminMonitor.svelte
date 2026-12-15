<script>
  import { onMount, tick } from 'svelte'
  import { api } from '../../lib/api.js'
  import { apiJson } from '../../lib/api.js'
  import { fmtBytesRate } from '../../lib/admin/format.js'

  export let AT_METRICS
  export let _logKey
  export let _metricsData
  export let actionMsg
  export let alertThresholds
  export let askConfirm
  export let atLabel
  export let atLoading
  export let atMsg
  export let clearViewedLogs
  export let cpuCanvas
  export let createAlertThreshold
  export let deleteAlertThreshold
  export let drawAllMetrics
  export let error
  export let fmtBytes
  export let fmtThresholdVal
  export let hasMetrics
  export let latestMetrics
  export let loadAlertThresholds
  export let loadFullMetrics
  export let loadMetrics
  export let loadServerLogs
  export let metricsLoading
  export let metricsRange
  export let msfActionMsg
  export let msfAdminPassSet
  export let msfCfgMsg
  export let msfCheckUpdate
  export let msfConfigPass
  export let msfConfigPath
  export let msfUpdate
  export let msfUpdateAvailable
  export let msfUpdating
  export let reqThreshold
  export let restartServer
  export let sampleCount
  export let saveMsfConfig
  export let serverDrainLoading
  export let serverDrainMsg
  export let serverDraining
  export let serverLogs
  export let serverLogsLevel
  export let serverLogsLoading
  export let serverLogsViewed
  export let serverRestartMsg
  export let serverRestarting
  export let serverStopMsg
  export let serverStopping
  export let stopServer
  export let toggleAlertThreshold
  export let toggleDrain
  export let webhooks

  // the CSS of this chunk can arrive after the first draw; redraw once it is in
  onMount(async () => {
    await tick()
    requestAnimationFrame(() => drawAllMetrics && drawAllMetrics())
  })

  $: latestM = latestMetrics
  export let atDurationS
  export let atMetric
  export let atOperator
  export let atValue
  export let atWebhookId
  export let dbCanvas
  export let diskCanvas
  export let netCanvas
  export let reqCanvas
  export let wsCanvas

  import { authUser } from '../../lib/stores.js'
</script>


  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">SYSTEM MONITOR</h3>
      <div style="display:flex;gap:6px;align-items:center">
        <select class="filter-select" bind:value={metricsRange} on:change={loadFullMetrics}>
          <option value={300}>5 min</option>
          <option value={1800}>30 min</option>
          <option value={3600}>1 hour</option>
          <option value={21600}>6 hours</option>
          <option value={86400}>24 hours</option>
        </select>
        <button class="tbtn" on:click={loadMetrics}>REFRESH</button>
        <button class="tbtn tbtn-warn" on:click={async () => {
          if (!await askConfirm({ title: 'Clear Metrics', message: 'Clear all collected metrics samples from memory?' })) return
          try {
            const r = await apiJson('/api/admin/metrics/clear', { method: 'POST' })
            _metricsData = []; sampleCount = 0; hasMetrics = false; latestMetrics = null
            actionMsg = `Cleared ${r.cleared} samples`
          } catch (e) { actionMsg = e.error || 'Clear failed' }
        }}>CLEAR HISTORY</button>
      </div>
    </div>

    {#if latestM}
    <div class="mon-stat-row">
      <div class="mon-stat-card">
        <span class="mon-stat-label">CPU</span>
        <span class="mon-stat-val" style="color:#00d4ff">{latestM.cpu.toFixed(1)}%</span>
      </div>
      <div class="mon-stat-card">
        <span class="mon-stat-label">RAM</span>
        <span class="mon-stat-val" style="color:#f472b6">
          {#if latestM.mem_pct != null}
            {latestM.mem_pct.toFixed(1)}%
            {#if latestM.mem_used}
              <span class="mon-stat-sub">{fmtBytes(latestM.mem_used)}</span>
            {/if}
          {:else}—{/if}
        </span>
      </div>
      <div class="mon-stat-card">
        <span class="mon-stat-label">DISK READ</span>
        <span class="mon-stat-val" style="color:#00ff88">{fmtBytesRate(latestM.disk_r)}</span>
      </div>
      <div class="mon-stat-card">
        <span class="mon-stat-label">DISK WRITE</span>
        <span class="mon-stat-val" style="color:#ff6b35">{fmtBytesRate(latestM.disk_w)}</span>
      </div>
      <div class="mon-stat-card">
        <span class="mon-stat-label">NET RECV</span>
        <span class="mon-stat-val" style="color:#a78bfa">{fmtBytesRate(latestM.net_r)}</span>
      </div>
      <div class="mon-stat-card">
        <span class="mon-stat-label">NET SENT</span>
        <span class="mon-stat-val" style="color:#f59e0b">{fmtBytesRate(latestM.net_s)}</span>
      </div>
      <div class="mon-stat-card">
        <span class="mon-stat-label">API REQ/s</span>
        <span class="mon-stat-val" style="color:#e879f9">
          {#if latestM.req_rate != null}
            {latestM.req_rate.toFixed(1)}
          {:else}0{/if}
        </span>
      </div>
      <div class="mon-stat-card">
        <span class="mon-stat-label">DB SIZE</span>
        <span class="mon-stat-val" style="color:#34d399">
          {#if latestM.db_size_mb != null && latestM.db_size_mb > 0}
            {latestM.db_size_mb.toFixed(2)} MB
          {:else}—{/if}
        </span>
      </div>
      <div class="mon-stat-card">
        <span class="mon-stat-label">WS CONN</span>
        <span class="mon-stat-val" style="color:#fb923c">{latestM.ws_conn ?? 0}</span>
      </div>
      <div class="mon-stat-card">
        <span class="mon-stat-label">SAMPLES</span>
        <span class="mon-stat-val">{sampleCount}</span>
      </div>
    </div>
    {/if}

    {#if metricsLoading}
      <p class="empty-msg">Loading...</p>
    {:else if !hasMetrics || sampleCount === 0}
      <p class="empty-msg">No metrics collected yet — data arrives every 0.5 seconds after startup</p>
    {:else}
      <div class="mon-charts">
        <div class="mon-chart-panel">
          <div class="mon-chart-title">CPU / RAM</div>
          <canvas bind:this={cpuCanvas}></canvas>
        </div>
        <div class="mon-chart-panel">
          <div class="mon-chart-title">DISK I/O</div>
          <canvas bind:this={diskCanvas}></canvas>
        </div>
        <div class="mon-chart-panel">
          <div class="mon-chart-title">NETWORK I/O</div>
          <canvas bind:this={netCanvas}></canvas>
        </div>
        <div class="mon-chart-panel">
          <div class="mon-chart-title">DATABASE SIZE</div>
          <canvas bind:this={dbCanvas}></canvas>
        </div>
        <div class="mon-chart-panel">
          <div class="mon-chart-title">WS CONNECTIONS</div>
          <canvas bind:this={wsCanvas}></canvas>
        </div>
        <div class="mon-chart-panel">
          <div class="mon-chart-title" style="display:flex;align-items:center;gap:8px">
            API REQ/s
            <label style="font-size:0.7rem;color:var(--text-3);display:flex;align-items:center;gap:4px;font-weight:400">
              ⚠ threshold
              <input type="number" min="0" step="1" style="width:52px;padding:1px 4px;font-size:0.72rem;background:var(--bg-2,#1a1a2e);border:1px solid rgba(255,255,255,0.12);border-radius:3px;color:inherit"
                bind:value={reqThreshold}
                on:change={() => requestAnimationFrame(drawAllMetrics)}
              />
            </label>
          </div>
          <canvas bind:this={reqCanvas}></canvas>
        </div>
      </div>
    {/if}
  </div>

  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">SERVER CONTROL</h3>
    </div>
    {#if $authUser?.role === 'owner'}
      {#if serverDraining}
        <div class="drain-banner">DRAIN MODE ACTIVE — new operator requests are blocked</div>
      {/if}
      <div style="display:flex;align-items:center;gap:10px;padding:0.75rem 0;flex-wrap:wrap">
        <button class="tbtn tbtn-danger" on:click={stopServer} disabled={serverStopping}>
          {serverStopping ? 'STOPPING…' : 'STOP SERVER'}
        </button>
        <button class="tbtn" on:click={restartServer} disabled={serverRestarting}>
          {serverRestarting ? 'RESTARTING…' : 'RESTART'}
        </button>
        <button class="tbtn" class:tbtn-warn={serverDraining} on:click={toggleDrain} disabled={serverDrainLoading}
          title={serverDraining ? 'Drain active — click to disable' : 'Block new operator requests while finishing in-flight work'}>
          {serverDrainLoading ? '…' : serverDraining ? 'DISABLE DRAIN' : 'DRAIN'}
        </button>
      </div>
      <div style="display:flex;flex-direction:column;gap:3px;font-size:0.7rem;color:var(--text-3);padding-bottom:0.5rem">
        <span><strong style="color:var(--text-2)">STOP</strong> — shuts down and disables systemd auto-start</span>
        <span><strong style="color:var(--text-2)">RESTART</strong> — graceful SIGTERM; systemd brings the process back up</span>
        <span><strong style="color:var(--text-2)">DRAIN</strong> — blocks new operator API requests; admin access unaffected</span>
      </div>
      {#if serverStopMsg}
        <p class="empty-msg" style="color:{serverStopMsg.startsWith('Failed') ? 'var(--red)' : 'var(--green)'}">{serverStopMsg}</p>
      {/if}
      {#if serverRestartMsg}
        <p class="empty-msg" style="color:{serverRestartMsg.startsWith('Failed') ? 'var(--red)' : 'var(--green)'}">{serverRestartMsg}</p>
      {/if}
      {#if serverDrainMsg}
        <p class="empty-msg" style="color:{serverDrainMsg.startsWith('Failed') ? 'var(--red)' : serverDraining ? '#f59e0b' : 'var(--green)'}">{serverDrainMsg}</p>
      {/if}
    {:else}
      <p style="font-size:0.78rem;color:var(--text-3);padding:0.75rem 0;margin:0">
        Owner account required to control the server.
      </p>
    {/if}
  </div>

  <!-- SERVER ERROR LOG -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">SERVER ERRORS</h3>
      <div style="display:flex;gap:6px;align-items:center">
        <select class="filter-select" bind:value={serverLogsLevel} on:change={loadServerLogs}>
          <option value="warning">WARNING+</option>
          <option value="error">ERROR only</option>
          <option value="critical">CRITICAL only</option>
        </select>
        <button class="tbtn" on:click={loadServerLogs} disabled={serverLogsLoading}>REFRESH</button>
        <button class="tbtn" on:click={clearViewedLogs} title="Mark all current entries as viewed">CLEAR VIEWED</button>
        <button class="tbtn tbtn-warn" on:click={async () => {
          if (!await askConfirm({ title: 'Clear Logs', message: 'Clear all captured log entries from memory?' })) return
          try { await apiJson('/api/admin/logs/clear', { method: 'POST' }); serverLogs = [] } catch {}
        }}>CLEAR ALL</button>
      </div>
    </div>

    {#if serverLogsLoading && serverLogs.length === 0}
      <p class="empty-msg">Loading…</p>
    {:else if serverLogs.length === 0}
      <p class="empty-msg">No {serverLogsLevel === 'error' ? 'error' : serverLogsLevel === 'critical' ? 'critical' : 'warning/error'} entries captured</p>
    {:else}
      <div class="slog-list">
        {#each serverLogs as entry (entry.ts + entry.msg)}
          {@const viewed = serverLogsViewed.has(_logKey(entry))}
          {@const isErr = entry.level === 'ERROR' || entry.level === 'CRITICAL'}
          <div class="slog-entry" class:slog-viewed={viewed} class:slog-err={isErr} class:slog-warn={!isErr}>
            <div class="slog-meta">
              <span class="slog-level" class:slog-level-err={isErr} class:slog-level-warn={!isErr}>{entry.level}</span>
              <span class="slog-name">{entry.name}</span>
              <span class="slog-ts">{new Date(entry.ts * 1000).toLocaleString()}</span>
              {#if !viewed}<span class="slog-new-badge">NEW</span>{/if}
            </div>
            <div class="slog-msg">{entry.msg}</div>
            {#if entry.tb}
              <details class="slog-tb-wrap">
                <summary class="slog-tb-toggle">traceback</summary>
                <pre class="slog-tb">{entry.tb}</pre>
              </details>
            {/if}
          </div>
        {/each}
      </div>
    {/if}
  </div>

  <!-- ALERT THRESHOLDS -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">ALERT THRESHOLDS</h3>
      <button class="tbtn" on:click={loadAlertThresholds} disabled={atLoading}>REFRESH</button>
    </div>

    <!-- current thresholds -->
    {#if alertThresholds.length > 0}
    <div class="at-list">
      {#each alertThresholds as t (t.id)}
        <div class="at-row" class:at-disabled={!t.enabled}>
          <div class="at-info">
            <span class="at-label">{t.label}</span>
            <span class="at-cond">
              {AT_METRICS.find(m => m.value === t.metric)?.label ?? t.metric}
              {t.operator === 'gt' ? '>' : '<'}
              {fmtThresholdVal(t.metric, t.value)}
              {#if t.duration_s > 0}<span class="at-dur">for {t.duration_s}s</span>{/if}
            </span>
          </div>
          <div class="at-state">
            {#if t.enabled}
              {#if t.state === 'firing'}
                <span class="at-chip at-chip-fire">FIRING</span>
              {:else}
                <span class="at-chip at-chip-ok">OK</span>
              {/if}
            {:else}
              <span class="at-chip at-chip-off">OFF</span>
            {/if}
          </div>
          <div class="at-actions">
            <button class="tbtn" style="padding:2px 8px;font-size:0.67rem" on:click={() => toggleAlertThreshold(t)}>
              {t.enabled ? 'DISABLE' : 'ENABLE'}
            </button>
            <button class="tbtn tbtn-danger" style="padding:2px 8px;font-size:0.67rem" on:click={() => deleteAlertThreshold(t.id)}>DEL</button>
          </div>
        </div>
      {/each}
    </div>
    {:else if !atLoading}
      <p class="empty-msg">No thresholds defined</p>
    {/if}

    <!-- create form -->
    <div class="at-form">
      <input class="filter-input" placeholder="Label (e.g. High CPU)" bind:value={atLabel} style="min-width:140px" />
      <select class="filter-select" bind:value={atMetric}>
        {#each AT_METRICS as m}<option value={m.value}>{m.label}</option>{/each}
      </select>
      <select class="filter-select" bind:value={atOperator} style="width:60px">
        <option value="gt">&gt;</option>
        <option value="lt">&lt;</option>
      </select>
      <input class="filter-input" type="number" placeholder="Value" bind:value={atValue} style="width:80px" />
      <input class="filter-input" type="number" placeholder="Duration (s)" bind:value={atDurationS} style="width:110px" min="0" />
      <select class="filter-select" bind:value={atWebhookId}>
        <option value="">No webhook</option>
        {#each webhooks as wh}<option value={wh.id}>{wh.name || wh.id.slice(0,8)}</option>{/each}
      </select>
      <button class="tbtn tbtn-accent" on:click={createAlertThreshold}>ADD</button>
    </div>
    {#if atMsg}<p class="empty-msg" style="color:{atMsg === 'Created' ? 'var(--green)' : 'var(--red)'};margin-top:4px">{atMsg}</p>{/if}
  </div>

  {#if $authUser?.role === 'owner'}
  <!-- METASPLOIT MANAGER -->
  <div class="section">
    <div class="section-hdr">
      <h3 class="section-title">METASPLOIT</h3>
    </div>
    <div class="msf-admin-grid">
      <div class="msf-admin-col">
        <div style="display:flex;gap:0.5rem;flex-wrap:wrap">
          <button class="tbtn" on:click={msfCheckUpdate} disabled={msfUpdating}>Check Update</button>
          {#if msfUpdateAvailable}
          <button class="tbtn tbtn-accent" on:click={msfUpdate} disabled={msfUpdating}>Run Update</button>
          {/if}
        </div>
        {#if msfActionMsg}<p class="msf-action-msg">{msfActionMsg}</p>{/if}
      </div>
      <div class="msf-admin-col">
        <div class="msf-status-row"><span class="msf-label">Password</span>
          <input class="msf-cfg-input" type="password" bind:value={msfConfigPass}
            placeholder={msfAdminPassSet ? 'generated — type to rotate' : 'generate on start'} /></div>
        <div class="msf-status-row"><span class="msf-label">MSF Path</span>
          <input class="msf-cfg-input" type="text" bind:value={msfConfigPath} placeholder="/opt/metasploit" /></div>
        <button class="tbtn" style="margin-top:0.5rem" on:click={saveMsfConfig}>Save Config</button>
        {#if msfCfgMsg}<p class="msf-action-msg">{msfCfgMsg}</p>{/if}
      </div>
    </div>
  </div>
  {/if}

<style>  .section { margin-bottom: 2rem; padding-top: 1rem; border-top: 1px solid var(--border); }
  .section-title { font-family: var(--mono); font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-2); margin-bottom: 0.8rem; }
  .actions-cell .tbtn { margin-right: 0.3rem; }
  .tbtn-warn { color: var(--amber); border-color: rgba(160, 120, 48, 0.3); }
  .tbtn-warn:hover { color: var(--amber); border-color: rgba(160, 120, 48, 0.6); background: rgba(160, 120, 48, 0.08); }
  .tbtn-danger { color: var(--red); border-color: rgba(192, 64, 64, 0.3); }
  .tbtn-danger:hover { color: var(--red); border-color: rgba(192, 64, 64, 0.6); background: rgba(192, 64, 64, 0.08); }
  .empty-msg { font-family: var(--mono); font-size: 0.7rem; color: var(--text-3); }
  .activity-header { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; flex-wrap: wrap; }
  .activity-header .section-title { margin: 0; }
  .tbtn-danger { border-color: #ef4444; color: #ef4444; }
  .tbtn-danger:hover { background: rgba(239,68,68,0.1); }
  .tbtn-warn { border-color: #fbbf24; color: #fbbf24; }
  .tbtn-warn:hover { background: rgba(251,191,36,0.1); }
  .ar-disabled .tbtn { opacity: 1; }
  .mon-stat-row { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 20px; }
  .mon-stat-card { display: flex; flex-direction: column; gap: 4px; background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08); border-radius: 4px; padding: 10px 18px; min-width: 100px; }
  .mon-stat-label { font-family: var(--mono); font-size: 9px; letter-spacing: 1px; color: var(--text-3); text-transform: uppercase; }
  .mon-stat-val { font-family: var(--mono); font-size: 18px; font-weight: 700; color: var(--text-1); }
  .mon-stat-sub { font-size: 10px; font-weight: 400; color: var(--text-3); margin-left: 4px; }
  .mon-charts { display: flex; flex-direction: column; gap: 16px; }
  .mon-chart-panel { background: rgba(255,255,255,0.02); border: 1px solid rgba(255,255,255,0.07); border-radius: 4px; padding: 12px 14px; }
  .mon-chart-title { font-family: var(--mono); font-size: 9px; letter-spacing: 1px; color: var(--text-3); margin-bottom: 8px; }
  .mon-chart-panel canvas { display: block; width: 100%; height: 190px; min-height: 190px; max-height: 190px; }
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
  .filter-select, .filter-input { background: var(--bg-2) !important; border: 1px solid var(--border) !important; border-radius: 4px !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 0.75rem !important; padding: 4px 8px !important; outline: none !important; }
  .filter-select:focus, .filter-input:focus { border-color: var(--accent) !important; }
  .filter-input::placeholder { color: var(--text-3) !important; }
  .filter-select option { background: #0a0e14; color: var(--text); }
  .tbtn-danger { color: var(--red, #ef4444) !important; }
  .tbtn-danger:not(:disabled):hover { background: rgba(239,68,68,0.12) !important; }
  .msf-admin-grid { display: flex; gap: 1.5rem; flex-wrap: wrap; }
  .msf-admin-col { flex: 1; min-width: 220px; }
  .msf-status-row { display: flex; align-items: center; gap: 0.6rem; margin-bottom: 0.35rem; font-family: var(--mono); font-size: 0.7rem; }
  .msf-label { color: var(--text-3); min-width: 75px; }
  .msf-action-msg { font-family: var(--mono); font-size: 0.68rem; color: var(--text-2); margin: 0.35rem 0 0; }
  .msf-cfg-input { font-family: var(--mono) !important; font-size: 0.7rem !important; background: var(--bg) !important; border: 1px solid var(--border) !important; border-radius: 4px !important; color: var(--text) !important; padding: 3px 8px !important; flex: 1 !important; }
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
  .at-actions { display: flex; gap: 5px; }
  .at-form { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-top: 10px; padding-top: 10px; border-top: 1px solid rgba(255,255,255,0.06); }
  .drain-banner { background: rgba(245,158,11,0.12); border: 1px solid rgba(245,158,11,0.3); border-radius: 4px; padding: 6px 12px; margin-bottom: 0.5rem; font-family: var(--mono); font-size: 0.72rem; letter-spacing: 0.06em; color: #fcd34d; }
  .admin-nav-btn.active { color: var(--accent); border-left-color: var(--accent); background: var(--accent-dim); }
  .active { color: var(--green); }
  .bp-tab-btn.active { color: var(--accent); border-color: var(--accent); background: var(--accent-dim); }
</style>
