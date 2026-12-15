<script>
  export let HEATMAP_DAYS_LABELS
  export let actionMsg
  export let activityFeed
  export let activityFilter
  export let activityLoading
  export let activityTypeFilter
  export let canAdmin
  export let closeKill
  export let drawHeatmap
  export let executeKillAll
  export let fmtBytes
  export let fmtDateFull
  export let health
  export let heatmapCanvas
  export let heatmapDays
  export let heatmapDrillDow
  export let heatmapDrillHour
  export let heatmapDrillLoading
  export let heatmapDrillResults
  export let heatmapGrid
  export let heatmapLoading
  export let heatmapUserId
  export let killExecuting
  export let killMode
  export let killOpen
  export let killPassword
  export let killResult
  export let loadActivity
  export let loadCmdHistory
  export let loadHeatmap
  export let loadStats
  export let loading
  export let onHeatmapClick
  export let openDetail
  export let quickActionMsg
  export let quickBackup
  export let revoke
  export let setSection
  export let spokesList
  export let stats
  export let statsRefreshing
  export let users
</script>


  <div class="activity-header" style="margin-bottom:0.5rem">
    <h3 class="section-title">OVERVIEW</h3>
    <div style="display:flex;gap:6px;align-items:center">
      <span class="live-dot-pulse" title="Auto-refreshes every 30s"></span>
      <button class="btn-refresh" on:click={loadStats} disabled={statsRefreshing}>{statsRefreshing ? '…' : 'REFRESH'}</button>
    </div>
  </div>

  {#if health}
    <div class="health-banner">
      <span class="hb-chip" class:hb-ok={health.db_ok} class:hb-err={!health.db_ok} title="Database size: {health.db_size_mb} MB">
        DB {health.db_ok ? 'OK' : 'ERR'} · {health.db_size_mb} MB
      </span>
      <span class="hb-chip" class:hb-ok={health.listeners_up === health.listeners_total && health.listeners_total > 0} class:hb-warn={health.listeners_up < health.listeners_total} class:hb-neutral={health.listeners_total === 0}>
        LISTENERS: {health.listeners_up}/{health.listeners_total} UP
      </span>
      <span class="hb-chip hb-neutral">
        WS: {health.ws_connections} CONN
      </span>
      {#if spokesList.length > 0}
        {@const spokesDown = spokesList.filter(s => s.status !== 'online').length}
        <span class="hb-chip" class:hb-ok={spokesDown === 0} class:hb-warn={spokesDown > 0}
              title="{spokesList.length} spoke(s) registered">
          SPOKES: {spokesList.length - spokesDown}/{spokesList.length} UP
        </span>
      {/if}
    </div>
  {/if}

  {#if stats}
    <div class="stats-row">
      <div class="stat-card stat-card-click" title="View users" on:click={() => setSection('users')} role="button" tabindex="0">
        <span class="stat-val">{stats.users?.total ?? 0}</span>
        <span class="stat-label">USERS</span>
        {#if stats.delta?.users_total > 0}<span class="stat-delta stat-delta-up">↑{stats.delta.users_total} this week</span>{/if}
      </div>
      <div class="stat-card stat-card-click" title="View licensed users" on:click={() => setSection('users')} role="button" tabindex="0">
        <span class="stat-val">{stats.users?.active_licenses ?? 0}</span>
        <span class="stat-label">LICENSED</span>
      </div>
      <div class="stat-card stat-card-click" title="View build policy" on:click={() => setSection('buildpolicy')} role="button" tabindex="0">
        <span class="stat-val">{stats.sessions?.active ?? 0}</span>
        <span class="stat-label">SESSIONS</span>
      </div>
      <div class="stat-card stat-card-click" title="View build policy" on:click={() => setSection('buildpolicy')} role="button" tabindex="0">
        <span class="stat-val">{stats.builds?.total ?? 0}</span>
        <span class="stat-label">BUILDS</span>
        {#if (stats.delta?.builds_total ?? 0) !== 0}
          {@const d = stats.delta.builds_total}
          <span class="stat-delta" class:stat-delta-up={d > 0} class:stat-delta-dn={d < 0}>{d > 0 ? '↑' : '↓'}{Math.abs(d)} vs last week</span>
        {/if}
      </div>
      <div class="stat-card stat-card-click" title="View audit log" on:click={() => setSection('audit')} role="button" tabindex="0">
        <span class="stat-val">{stats.builds?.today ?? 0}</span>
        <span class="stat-label">TODAY</span>
        {#if (stats.delta?.builds_today ?? 0) !== 0}
          {@const d = stats.delta.builds_today}
          <span class="stat-delta" class:stat-delta-up={d > 0} class:stat-delta-dn={d < 0}>{d > 0 ? '↑' : '↓'}{Math.abs(d)} vs yesterday</span>
        {/if}
      </div>
      <div class="stat-card stat-card-click" title="View audit log" on:click={() => setSection('audit')} role="button" tabindex="0">
        <span class="stat-val">{stats.builds?.this_week ?? 0}</span>
        <span class="stat-label">THIS WEEK</span>
        {#if (stats.delta?.builds_week ?? 0) !== 0}
          {@const d = stats.delta.builds_week}
          <span class="stat-delta" class:stat-delta-up={d > 0} class:stat-delta-dn={d < 0}>{d > 0 ? '↑' : '↓'}{Math.abs(d)} vs prev week</span>
        {/if}
      </div>
      <div class="stat-card stat-card-click" title="View audit log" on:click={() => setSection('audit')} role="button" tabindex="0">
        <span class="stat-val">{fmtBytes(stats.exfil?.total_bytes ?? 0)}</span>
        <span class="stat-label">EXFIL TOTAL</span>
      </div>
    </div>

    <div class="quick-actions">
      <button class="tbtn" on:click={() => setSection('serverconfig')}>+ CREATE INVITE</button>
      <button class="tbtn" on:click={quickBackup}>↓ TRIGGER BACKUP</button>
      <button class="tbtn" on:click={loadStats} disabled={statsRefreshing}>↻ REFRESH METRICS</button>
      <button class="tbtn" on:click={() => setSection('audit')}>⊡ LIVE FEED</button>
      {#if quickActionMsg}<span class="quick-action-msg">{quickActionMsg}</span>{/if}
    </div>

    <div class="dash-grid">
      <div class="dash-card">
        <h4 class="dash-card-title">ONLINE NOW</h4>
        {#if !stats.online_operators?.length}
          <p class="dash-empty">No operators online</p>
        {:else}
          <div class="dash-kv-list">
            {#each stats.online_operators as op}
              <div class="dash-kv-row">
                <span class="dash-kv-label">
                  <span class="online-dot" title="Online"></span>
                  {op.username}
                  <span class="online-role">{op.role}</span>
                </span>
                <span class="dash-kv-val">{op.session_count} sess</span>
              </div>
            {/each}
          </div>
        {/if}
      </div>
      <div class="dash-card">
        <h4 class="dash-card-title">USER STATUS</h4>
        <div class="dash-kv-list">
          {#each Object.entries(stats.users?.by_status ?? {}) as [status, count]}
            <div class="dash-kv-row">
              <span class="dash-kv-label">{status.toUpperCase()}</span>
              <span class="dash-kv-val">{count}</span>
            </div>
          {/each}
        </div>
      </div>

      <div class="dash-card">
        <h4 class="dash-card-title">SESSIONS BY OS</h4>
        <div class="dash-kv-list">
          {#each Object.entries(stats.sessions?.by_os ?? {}) as [os, count]}
            <div class="dash-kv-row">
              <span class="dash-kv-label">{os.toUpperCase()}</span>
              <span class="dash-kv-val">{count}</span>
            </div>
          {/each}
          {#if !Object.keys(stats.sessions?.by_os ?? {}).length}
            <span class="dash-empty">No active sessions</span>
          {/if}
        </div>
      </div>

      <div class="dash-card">
        <h4 class="dash-card-title">SESSIONS BY TRANSPORT</h4>
        <div class="dash-kv-list">
          {#each Object.entries(stats.sessions?.by_transport ?? {}) as [t, count]}
            <div class="dash-kv-row">
              <span class="dash-kv-label">{t.toUpperCase()}</span>
              <span class="dash-kv-val">{count}</span>
            </div>
          {/each}
          {#if !Object.keys(stats.sessions?.by_transport ?? {}).length}
            <span class="dash-empty">No active sessions</span>
          {/if}
        </div>
      </div>

      <div class="dash-card">
        <h4 class="dash-card-title">SESSIONS BY COUNTRY</h4>
        <div class="dash-kv-list">
          {#each Object.entries(stats.sessions?.by_country ?? {}).sort((a,b) => b[1] - a[1]).slice(0, 10) as [country, count]}
            <div class="dash-kv-row">
              <span class="dash-kv-label">{country}</span>
              <span class="dash-kv-val">{count}</span>
            </div>
          {/each}
          {#if !Object.keys(stats.sessions?.by_country ?? {}).length}
            <span class="dash-empty">No active sessions</span>
          {/if}
        </div>
      </div>

      <div class="dash-card">
        <h4 class="dash-card-title">TOP USERS — SESSIONS</h4>
        <div class="dash-kv-list">
          {#each (stats.top_users?.by_sessions ?? []) as u}
            <div class="dash-kv-row">
              <span class="dash-kv-label">{u.username || u.user_id?.slice(0,8)}</span>
              <span class="dash-kv-val">{u.count}</span>
            </div>
          {/each}
          {#if !(stats.top_users?.by_sessions ?? []).length}
            <span class="dash-empty">—</span>
          {/if}
        </div>
      </div>

      <div class="dash-card">
        <h4 class="dash-card-title">TOP USERS — BUILDS</h4>
        <div class="dash-kv-list">
          {#each (stats.top_users?.by_builds ?? []) as u}
            <div class="dash-kv-row">
              <span class="dash-kv-label">{u.username || u.user_id?.slice(0,8)}</span>
              <span class="dash-kv-val">{u.count}</span>
            </div>
          {/each}
          {#if !(stats.top_users?.by_builds ?? []).length}
            <span class="dash-empty">—</span>
          {/if}
        </div>
      </div>

      <div class="dash-card">
        <h4 class="dash-card-title">TOP USERS — EXFIL</h4>
        <div class="dash-kv-list">
          {#each (stats.top_users?.by_exfil ?? []) as u}
            <div class="dash-kv-row">
              <span class="dash-kv-label">{u.username || u.user_id?.slice(0,8)}</span>
              <span class="dash-kv-val">{fmtBytes(u.count)}</span>
            </div>
          {/each}
          {#if !(stats.top_users?.by_exfil ?? []).length}
            <span class="dash-empty">—</span>
          {/if}
        </div>
      </div>

      <div class="dash-card">
        <h4 class="dash-card-title">MOST USED MODULES</h4>
        <div class="dash-kv-list">
          {#each (stats.modules?.most_used ?? []) as [mod, count]}
            <div class="dash-kv-row">
              <span class="dash-kv-label">{mod}</span>
              <span class="dash-kv-val">{count}</span>
            </div>
          {/each}
          {#if !(stats.modules?.most_used ?? []).length}
            <span class="dash-empty">—</span>
          {/if}
        </div>
      </div>

      <div class="dash-card">
        <h4 class="dash-card-title">OBFUSCATION</h4>
        <div class="dash-kv-list">
          {#each Object.entries(stats.modules?.obfuscation ?? {}) as [method, count]}
            <div class="dash-kv-row">
              <span class="dash-kv-label">{method.toUpperCase().replace('_', ' ')}</span>
              <span class="dash-kv-val">{count}</span>
            </div>
          {/each}
          {#if !Object.keys(stats.modules?.obfuscation ?? {}).length}
            <span class="dash-empty">—</span>
          {/if}
        </div>
      </div>
    </div>
  {/if}

  {#if canAdmin}
  <div class="kill-switch-row">
    <button class="kill-btn" on:click={() => killOpen = true}>EMERGENCY KILL ALL</button>
  </div>
  {/if}

  {#if killOpen}
    <div class="kill-overlay" on:click|self={closeKill}>
      <div class="kill-dialog">
        <h3 class="kill-title">EMERGENCY KILL SWITCH</h3>
        <p class="kill-warn">This will terminate ALL sessions, revoke ALL gate tokens, and revoke ALL build tokens. This action cannot be undone.</p>

        <div class="kill-mode">
          <label class="kill-mode-label">MODE</label>
          <div class="kill-mode-options">
            <label class="kill-radio">
              <input type="radio" bind:group={killMode} value="drop" />
              <span><strong>Drop</strong> — disconnect all sessions immediately</span>
            </label>
            <label class="kill-radio">
              <input type="radio" bind:group={killMode} value="selfdestruct" />
              <span><strong>Self-destruct</strong> — queue selfdestruct to all, then disconnect</span>
            </label>
            <label class="kill-radio">
              <input type="radio" bind:group={killMode} value="wipe" />
              <span><strong>Wipe</strong> — queue wiper to all, then disconnect</span>
            </label>
          </div>
        </div>

        <div class="kill-confirm">
          <label class="kill-mode-label">CONFIRM PASSWORD</label>
          <input type="password" bind:value={killPassword} placeholder="Enter your admin password" on:keydown={(e) => e.key === 'Enter' && executeKillAll()} />
        </div>

        {#if killResult}
          {#if killResult.error}
            <div class="kill-result kill-result-err">{killResult.error}</div>
          {:else}
            <div class="kill-result kill-result-ok">
              Sessions killed: {killResult.sessions_killed} | Commands queued: {killResult.commands_queued} | Gates revoked: {killResult.gates_revoked} | Builds revoked: {killResult.builds_revoked}
              {#if killResult.mode === 'wipe'}
              <br>Wiper sent: {killResult.wiper_sent ?? 0} | Skipped (no wiper module): {killResult.wiper_skipped ?? 0}
              {/if}
            </div>
          {/if}
        {/if}

        <div class="kill-actions">
          <button class="kill-exec-btn" on:click={executeKillAll} disabled={killExecuting || !killPassword}>
            {killExecuting ? 'EXECUTING...' : 'EXECUTE KILL ALL'}
          </button>
          <button class="tbtn" on:click={closeKill}>CANCEL</button>
        </div>
      </div>
    </div>
  {/if}

  {#if actionMsg}
    <div class="action-msg">{actionMsg}</div>
  {/if}

  <!-- Activity Feed -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">LIVE ACTIVITY</h3>
      <div class="af-type-chips">
        {#each [['all','ALL'],['auth','AUTH'],['build','BUILD'],['session','SESSION'],['exfil','EXFIL'],['admin','ADMIN'],['system','SYSTEM']] as [val, label]}
          <button class="af-chip" class:af-chip-active={activityTypeFilter === val} on:click={() => activityTypeFilter = val}>{label}</button>
        {/each}
      </div>
      <input type="text" class="activity-search" bind:value={activityFilter} placeholder="Filter..." />
      <button class="tbtn" on:click={loadActivity}>REFRESH</button>
    </div>
    {#if activityLoading}
      <p class="empty-msg">Loading...</p>
    {:else if activityFeed.length === 0}
      <p class="empty-msg">No activity yet</p>
    {:else}
      <div class="activity-feed">
        {#each activityFeed.filter(a => {
          const act = a.action || a.type || ''
          if (activityTypeFilter !== 'all') {
            const cat = act.startsWith('login') || act === 'auth_failed_login' || act === 'auth_logout' || act === 'operator_join' || act === 'operator_leave' ? 'auth'
              : act.startsWith('build') || act === 'build_create' || act === 'build_delete' || act === 'build_download' ? 'build'
              : act.startsWith('session') || act === 'shell_ready' || act === 'session_new' || act === 'session_closed' || act === 'session_command' || act === 'session_takeover' || act === 'session_released' ? 'session'
              : act.startsWith('exfil') || act === 'exfil_received' ? 'exfil'
              : act.startsWith('admin') || act.startsWith('emergency') || act === 'permission_change' || act === 'impersonate' ? 'admin'
              : 'system'
            if (cat !== activityTypeFilter) return false
          }
          if (!activityFilter) return true
          const q = activityFilter.toLowerCase()
          return act.toLowerCase().includes(q)
            || (a.username || a.user_id || '').toLowerCase().includes(q)
            || (a.id || a.session_id || '').toLowerCase().includes(q)
        }).slice(0, 50) as a}
          {@const act = a.action || a.type || ''}
          {@const sev = (act === 'login_failed' || act === 'auto_suspended' || act === 'auth_failed_login' || act.startsWith('emergency') || act === 'session_closed') ? 'danger'
            : (act === 'session_takeover' || act === 'admin_kill_session' || act === 'admin_revoke' || act === 'permission_change' || act === 'session_command') ? 'warn'
            : (act === 'session_new' || act === 'shell_ready' || act === 'login' || act === 'operator_join') ? 'ok'
            : (act === 'build_create' || act === 'build_download' || act === 'exfil_received') ? 'info'
            : 'muted'}
          <div class="af-row" class:af-live={a._live}>
            {#if a._live}<span class="af-live-dot"></span>{/if}
            <span class="af-time">{fmtDateFull(a.ts || a.created_at)}</span>
            <span class="af-user af-clickable" on:click|stopPropagation={() => { if (a.user_id) openDetail(a.user_id) }}>{a.username || a.user_id?.substring(0,8) || '—'}</span>
            <span class="af-action af-sev-{sev}">{act}</span>
            {#if a.session_id || a.id}
              <span class="af-meta af-clickable" on:click|stopPropagation={() => { const sid = a.session_id || a.id; if (sid) loadCmdHistory(sid) }}>
                {(a.session_id || a.id)?.substring(0,12)}…
              </span>
            {/if}
            {#if a.detail}
              <span class="af-detail">
                {#if typeof a.detail === 'string'}
                  {a.detail.substring(0, 80)}
                {:else if a.detail.username}
                  {a.detail.username}
                {:else if a.detail.cmd}
                  {a.detail.cmd}
                {:else if a.detail.tag}
                  {a.detail.tag} {a.detail.filename || ''}
                {:else if a.detail.target_user}
                  target:{a.detail.target_user?.substring(0,8)}…
                {:else if a.detail.reason}
                  {a.detail.reason}
                {/if}
              </span>
            {:else if a.addr}
              <span class="af-detail">{a.addr}</span>
            {/if}
          </div>
        {/each}
      </div>
    {/if}
  </div>

  <!-- Activity Heatmap -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">ACTIVITY HEATMAP</h3>
      <div style="display:flex;gap:6px;align-items:center">
        <select class="filter-select" bind:value={heatmapDays} on:change={loadHeatmap}>
          <option value={7}>7 days</option>
          <option value={30}>30 days</option>
          <option value={90}>90 days</option>
          <option value={180}>180 days</option>
          <option value={365}>365 days</option>
        </select>
        <select class="filter-select" bind:value={heatmapUserId} on:change={loadHeatmap}>
          <option value="">All users</option>
          {#each users as u}
            <option value={u.id}>{u.username}</option>
          {/each}
        </select>
      </div>
    </div>
    {#if heatmapLoading}
      <div class="loading">Loading…</div>
    {:else if heatmapGrid}
      <div class="heatmap-wrap">
        <canvas bind:this={heatmapCanvas} on:click={onHeatmapClick} style="cursor:pointer"></canvas>
      </div>
      <p class="heatmap-hint">Click a cell to drill down into audit entries for that day/hour.</p>
      {#if heatmapDrillDow !== null}
        <div class="heatmap-drill">
          <div class="heatmap-drill-header">
            <span class="heatmap-drill-title">
              {HEATMAP_DAYS_LABELS[heatmapDrillDow]} · {String(heatmapDrillHour).padStart(2,'0')}:00
              — {heatmapDrillResults.length} entr{heatmapDrillResults.length !== 1 ? 'ies' : 'y'}
            </span>
            <button class="tbtn tbtn-sm" on:click={() => { heatmapDrillDow=null; heatmapDrillHour=null; heatmapDrillResults=[]; requestAnimationFrame(drawHeatmap) }}>CLEAR</button>
          </div>
          {#if heatmapDrillLoading}
            <p class="empty-msg">Loading...</p>
          {:else if heatmapDrillResults.length === 0}
            <p class="empty-msg">No audit entries for this time slot.</p>
          {:else}
            <div class="heatmap-drill-wrap">
              <table class="heatmap-drill-table">
                <thead>
                  <tr><th>TIME</th><th>USER</th><th>ACTION</th><th>SESSION</th><th>IP</th><th>DETAIL</th></tr>
                </thead>
                <tbody>
                  {#each heatmapDrillResults as r}
                    <tr>
                      <td class="mono hm-drill-ts">{fmtDateFull(r.created_at)}</td>
                      <td class="hm-drill-user af-clickable" on:click={() => r.user_id && openDetail(r.user_id)}>{r.username || r.user_id?.substring(0,8) || '—'}</td>
                      <td class="mono hm-drill-action">{r.action}</td>
                      <td class="mono hm-drill-sid">{r.session_id ? r.session_id.substring(0,12)+'…' : '—'}</td>
                      <td class="mono hm-drill-ip">{r.ip || '—'}</td>
                      <td class="hm-drill-detail">
                        {#if r.detail_json}
                          {#if typeof r.detail_json === 'string'}
                            {r.detail_json.substring(0,60)}
                          {:else}
                            {JSON.stringify(r.detail_json).substring(0,60)}
                          {/if}
                        {/if}
                      </td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          {/if}
        </div>
      {/if}
    {:else}
      <p class="empty-msg">No activity data</p>
    {/if}
  </div>

<style>  .stats-row { display: flex; flex-wrap: wrap; gap: 1rem; margin-bottom: 1.5rem; }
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
  .action-msg { font-family: var(--mono); font-size: 0.72rem; color: var(--green); margin-bottom: 1rem; padding: 0.4rem 0.7rem; background: rgba(61, 153, 112, 0.1); border: 1px solid rgba(61, 153, 112, 0.3); border-radius: 5px; }
  .actions-cell .tbtn { margin-right: 0.3rem; }
  .mono { font-variant-numeric: tabular-nums; }
  .lh-suspicious .mono { color: #f0a000; font-weight: 600; }
  .empty-msg { font-family: var(--mono); font-size: 0.7rem; color: var(--text-3); }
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
  .activity-header { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; flex-wrap: wrap; }
  .activity-header .section-title { margin: 0; }
  .activity-search { flex: 1 !important; min-width: 140px !important; max-width: 260px !important; background: rgba(255,255,255,0.04) !important; border: 1px solid rgba(255,255,255,0.1) !important; color: #ccc !important; padding: 4px 8px !important; border-radius: 3px !important; font-size: 12px !important; font-family: inherit !important; }
  .activity-search::placeholder { color: rgba(255,255,255,0.25) !important; }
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
  .af-meta { color: rgba(255,255,255,0.2); font-size: 11px; font-family: monospace; }
  .af-detail { color: rgba(255,255,255,0.35); font-size: 11px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 250px; }
  .af-clickable { cursor: pointer; }
  .af-clickable:hover { text-decoration: underline; }
  .af-live { border-left: 2px solid #34d399; }
  .af-live-dot { width: 6px; height: 6px; border-radius: 50%; background: #34d399; flex-shrink: 0; animation: af-pulse 2s ease-in-out infinite; }
  .live-dot-pulse { display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: #34d399; animation: af-pulse 2s ease-in-out infinite; }
  .tbtn-sm { font-size: 9px; padding: 2px 6px; }
  .ar-disabled .tbtn { opacity: 1; }
  .heatmap-wrap { overflow-x: auto; padding: 8px 0; }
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
  .filter-select, .filter-input { background: var(--bg-2) !important; border: 1px solid var(--border) !important; border-radius: 4px !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 0.75rem !important; padding: 4px 8px !important; outline: none !important; }
  .filter-select:focus, .filter-input:focus { border-color: var(--accent) !important; }
  .filter-select option { background: #0a0e14; color: var(--text); }
  .tbtn-sm { font-size: 0.65rem; padding: 3px 7px; }
  .af-sev-ok { background: rgba(52,211,153,0.12); color: #34d399; }
  .af-sev-info { background: rgba(96,165,250,0.12); color: #60a5fa; }
  .af-sev-warn { background: rgba(251,191,36,0.12); color: #fbbf24; }
  .af-sev-danger { background: rgba(239,68,68,0.12); color: #ef4444; }
  .af-sev-muted { background: rgba(255,255,255,0.04); color: rgba(255,255,255,0.45); }
  .admin-nav-btn.active { color: var(--accent); border-left-color: var(--accent); background: var(--accent-dim); }
  .active { color: var(--green); }
  .bp-tab-btn.active { color: var(--accent); border-color: var(--accent); background: var(--accent-dim); }
</style>
