<script>
  import { tick } from 'svelte'

  export let activityFeed
  export let archiveNow
  export let archiveNowRunning
  export let askConfirm
  export let auditActionFilter
  export let auditAnomalyMap
  export let auditAnomalyOnly
  export let auditArchives
  export let auditArchivesLoading
  export let auditIpFilter
  export let auditLoading
  export let auditPresetNameInput
  export let auditPresetSaving
  export let auditPresets
  export let auditQuery
  export let auditResults
  export let auditSearched
  export let auditSince
  export let auditUntil
  export let auditUserFilter
  export let bulkLootDelete
  export let deleteArchive
  export let deleteAuditPreset
  export let deleteLootFile
  export let displayedAuditResults
  export let downloadArchive
  export let exportAudit
  export let exportAuditCef
  export let fmtBytes
  export let fmtDateFull
  export let loadAuditArchives
  export let loadAuditPreset
  export let loadLoot
  export let loading
  export let lootBulkRunning
  export let lootData
  export let lootFilter
  export let lootLoading
  export let lootSelected
  export let lootTypeFilter
  export let openDetail
  export let retentionRunning
  export let runRetentionNow
  export let saveAuditPreset
  export let searchAudit
  export let users
</script>


  <!-- Live event ticker -->
  {#if activityFeed.filter(a => a._live).length > 0}
  <div class="live-ticker-strip">
    <span class="live-ticker-label">LIVE</span>
    {#each activityFeed.filter(a => a._live).slice(0, 8) as a}
      {@const act = a.action || a.type || ''}
      <span class="live-tick-item">
        <span class="live-tick-dot"></span>
        <span class="live-tick-time">{fmtDateFull(a.ts || a.created_at)}</span>
        <span class="live-tick-action">{act}</span>
        {#if a.username || a.user_id}<span class="live-tick-who">{a.username || a.user_id?.substring(0,8)}</span>{/if}
      </span>
    {/each}
  </div>
  {/if}

  <!-- Audit Log Search -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">AUDIT LOG SEARCH</h3>
      <button class="tbtn" on:click={() => exportAudit('json')}>EXPORT JSON</button>
      <button class="tbtn" on:click={() => exportAudit('csv')}>EXPORT CSV</button>
      <button class="tbtn" on:click={exportAuditCef} title="Common Event Format — import into SIEM">EXPORT CEF</button>
    </div>
    {#if auditPresets.length > 0}
      <div class="audit-presets-row">
        <span class="audit-presets-label">SAVED:</span>
        {#each auditPresets as p}
          <span class="audit-preset-chip">
            <button class="audit-preset-btn" on:click={() => loadAuditPreset(p)} title="Load: {p.name}">{p.name}</button>
            <button class="audit-preset-rm" on:click={() => deleteAuditPreset(p.name)} title="Delete preset">×</button>
          </span>
        {/each}
      </div>
    {/if}

    <div class="audit-filters">
      <div class="audit-filter-row">
        <div class="audit-field audit-field-grow">
          <span class="bulk-label">SEARCH</span>
          <input type="text" class="bulk-input" bind:value={auditQuery} placeholder="Full-text search..."
                 on:keydown={e => { if (e.key === 'Enter') searchAudit() }} />
        </div>
        <div class="audit-field">
          <span class="bulk-label">USER</span>
          <select class="bulk-select" bind:value={auditUserFilter}>
            <option value="">All users</option>
            {#each users as u}
              <option value={u.id}>{u.username}</option>
            {/each}
          </select>
        </div>
        <div class="audit-field">
          <span class="bulk-label">ACTION</span>
          <input type="text" class="bulk-input" bind:value={auditActionFilter} placeholder="e.g. login" style="width:120px" />
        </div>
        <div class="audit-field">
          <span class="bulk-label">IP</span>
          <input type="text" class="bulk-input" bind:value={auditIpFilter} placeholder="IP address" style="width:120px" />
        </div>
      </div>
      <div class="audit-filter-row">
        <div class="audit-field">
          <span class="bulk-label">FROM</span>
          <input type="date" class="bulk-input" bind:value={auditSince} />
        </div>
        <div class="audit-field">
          <span class="bulk-label">TO</span>
          <input type="date" class="bulk-input" bind:value={auditUntil} />
        </div>
        <button class="tbtn" on:click={searchAudit}>SEARCH</button>
        <button class="tbtn" on:click={() => { auditQuery=''; auditUserFilter=''; auditActionFilter=''; auditIpFilter=''; auditSince=''; auditUntil=''; auditResults=[]; auditSearched=false; auditAnomalyOnly=false }}>CLEAR</button>
        {#if auditResults.length > 0}
          <label class="chk anomaly-filter-chk" title="Show only suspicious entries">
            <input type="checkbox" bind:checked={auditAnomalyOnly} />
            ANOMALIES ONLY ({auditAnomalyMap.size})
          </label>
        {/if}
        <div class="audit-save-wrap">
          {#if auditPresetSaving}
            <input type="text" class="bulk-input audit-preset-input" bind:value={auditPresetNameInput}
              placeholder="Preset name…" maxlength="40"
              on:keydown={e => { if (e.key === 'Enter') saveAuditPreset(); if (e.key === 'Escape') auditPresetSaving = false }} />
            <button class="tbtn tbtn-sm" on:click={saveAuditPreset} disabled={!auditPresetNameInput.trim()}>SAVE</button>
            <button class="tbtn tbtn-sm" on:click={() => { auditPresetSaving = false; auditPresetNameInput = '' }}>×</button>
          {:else}
            <button class="tbtn tbtn-sm" on:click={() => { auditPresetSaving = true; auditPresetNameInput = '' }}
              disabled={auditPresets.length >= 10} title={auditPresets.length >= 10 ? 'Max 10 presets' : 'Save current filters as preset'}>
              SAVE SEARCH
            </button>
          {/if}
        </div>
      </div>
    </div>
    {#if auditLoading}
      <p class="empty-msg">Searching...</p>
    {:else if !auditSearched}
      <p class="empty-msg">Use the filters above and press SEARCH</p>
    {:else if auditResults.length === 0}
      <p class="empty-msg">No results</p>
    {:else}
      <p class="audit-count">{displayedAuditResults.length} result{displayedAuditResults.length !== 1 ? 's' : ''}{auditAnomalyOnly ? ' (filtered)' : ''}</p>
      <div class="audit-table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th style="width:8px;padding:0"></th>
              <th>TIME</th>
              <th>USER</th>
              <th>ACTION</th>
              <th>SESSION</th>
              <th>IP</th>
              <th>DETAIL</th>
            </tr>
          </thead>
          <tbody>
            {#each displayedAuditResults as r}
              {@const detail = r.detail_json ? (() => { try { return JSON.parse(r.detail_json) } catch { return r.detail_json } })() : null}
              {@const anom = auditAnomalyMap.get(r.id)}
              <tr class:audit-row-warn={anom?.level === 'warn'} class:audit-row-danger={anom?.level === 'danger'}>
                <td class="audit-anom-stripe" style="background:{anom?.level === 'danger' ? 'var(--red)' : anom?.level === 'warn' ? 'var(--amber)' : 'transparent'}" title={anom?.reason || ''}></td>
                <td class="date-cell">{fmtDateFull(r.created_at)}</td>
                <td class="af-clickable" on:click={() => { if (r.user_id) openDetail(r.user_id) }}>{r.username || r.user_id?.substring(0,8) || '—'}</td>
                <td><span class="af-action">{r.action}</span></td>
                <td class="mono-cell">{r.session_id?.substring(0,12) || '—'}</td>
                <td class="mono-cell">{r.ip || '—'}</td>
                <td class="detail-cell">
                  {#if detail && typeof detail === 'object'}
                    {Object.entries(detail).map(([k,v]) => `${k}:${typeof v === 'string' ? v.substring(0,30) : v}`).join(' ')}
                  {:else if detail}
                    {String(detail).substring(0, 80)}
                  {:else}
                    —
                  {/if}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>

  <!-- Audit Archives -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">AUDIT ARCHIVES ({auditArchives.length})</h3>
      <div style="display:flex;gap:6px">
        <button class="btn-refresh" on:click={loadAuditArchives}>REFRESH</button>
        <button class="btn btn-secondary" on:click={archiveNow} disabled={archiveNowRunning}>
          {archiveNowRunning ? 'ARCHIVING…' : 'ARCHIVE NOW'}
        </button>
        <button class="btn btn-accent" on:click={runRetentionNow} disabled={retentionRunning}>
          {retentionRunning ? 'RUNNING…' : 'RUN RETENTION NOW'}
        </button>
      </div>
    </div>
    {#if auditArchivesLoading}
      <div class="loading">Loading…</div>
    {:else if auditArchives.length === 0}
      <p class="empty-msg">No archived audit logs</p>
    {:else}
      <div class="table-scroll">
        <table class="log-table">
          <thead><tr><th>FILENAME</th><th>SIZE</th><th>CREATED</th><th></th></tr></thead>
          <tbody>
            {#each auditArchives as a}
              <tr>
                <td class="mono">{a.filename}</td>
                <td>{(a.size / 1024).toFixed(1)} KB</td>
                <td>{new Date(a.created_at * 1000).toLocaleString()}</td>
                <td style="display:flex;gap:4px">
                  <button class="tbtn" on:click={() => downloadArchive(a.filename)}>DOWNLOAD</button>
                  <button class="tbtn tbtn-warn" on:click={() => deleteArchive(a.filename)}>DELETE</button>
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>



  <!-- Loot Overview -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">LOOT OVERVIEW</h3>
      <select class="loot-type-select" bind:value={lootTypeFilter} on:change={loadLoot}>
        <option value="">All types</option>
        {#if lootData}
          {#each Object.keys(lootData.summary_by_type) as t}
            <option value={t}>{t}</option>
          {/each}
        {/if}
      </select>
      <input type="text" class="activity-search" bind:value={lootFilter} placeholder="Filter files..." />
      <button class="tbtn" on:click={loadLoot}>REFRESH</button>
    </div>
    {#if lootLoading}
      <p class="empty-msg">Loading...</p>
    {:else if !lootData || lootData.total_files === 0}
      <p class="empty-msg">No loot data</p>
    {:else}
      <!-- Summary -->
      <div class="loot-summary">
        <div class="loot-stat">
          <span class="loot-stat-val">{lootData.total_files}</span>
          <span class="loot-stat-label">files</span>
        </div>
        <div class="loot-stat">
          <span class="loot-stat-val">{fmtBytes(lootData.total_bytes)}</span>
          <span class="loot-stat-label">total</span>
        </div>
        {#each Object.entries(lootData.summary_by_type) as [tag, s]}
          <div class="loot-tag-chip">
            <span class="loot-tag-name">{tag}</span>
            <span class="loot-tag-count">{s.count}</span>
            <span class="loot-tag-size">{fmtBytes(s.bytes)}</span>
          </div>
        {/each}
      </div>

      <!-- Per-user breakdown -->
      <div class="loot-users">
        {#each Object.entries(lootData.summary_by_user) as [uid, s]}
          <div class="loot-user-row">
            <span class="loot-user-name">{s.username || uid.substring(0,12)}</span>
            <span class="loot-user-count">{s.count} files</span>
            <span class="loot-user-size">{fmtBytes(s.bytes)}</span>
          </div>
        {/each}
      </div>

      <!-- File list -->
      {#if lootSelected.size > 0}
      <div class="bulk-bar">
        <span class="bulk-count">{lootSelected.size} selected</span>
        <button class="tbtn tbtn-sm tbtn-danger" on:click={async () => { if(await askConfirm({ title: 'Delete Files', message: `Delete ${lootSelected.size} file(s)?`, danger: true, confirmLabel: 'DELETE' })) bulkLootDelete() }} disabled={lootBulkRunning}>DELETE</button>
        <button class="tbtn tbtn-sm" on:click={() => lootSelected = new Set()}>CLEAR</button>
      </div>
      {/if}
      {@const filteredLoot = lootData.files.filter(f => {
        if (!lootFilter) return true
        const q = lootFilter.toLowerCase()
        return f.filename.toLowerCase().includes(q) || (f.hostname || '').toLowerCase().includes(q)
          || (f.username || '').toLowerCase().includes(q) || f.tag.toLowerCase().includes(q)
      }).slice(0, 200)}
      <div class="mini-table-wrap" style="max-height:320px; overflow-y:auto;">
        <table class="mini-table">
          <thead><tr>
            <th><input type="checkbox" on:change={(e) => { lootSelected = e.target.checked ? new Set(filteredLoot.map(f=>f.rel_path)) : new Set() }} checked={lootSelected.size === filteredLoot.length && filteredLoot.length > 0} /></th>
            <th>FILE</th><th>SESSION</th><th>TYPE</th><th>OWNER</th><th>SIZE</th><th>TIME</th><th></th>
          </tr></thead>
          <tbody>
            {#each filteredLoot as f}
              <tr class:row-selected={lootSelected.has(f.rel_path)}>
                <td><input type="checkbox" checked={lootSelected.has(f.rel_path)} on:change={(e) => { if(e.target.checked) lootSelected.add(f.rel_path); else lootSelected.delete(f.rel_path); lootSelected = lootSelected }} /></td>
                <td class="mono" style="font-size:10px; max-width:180px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;" title={f.orig_path || f.filename}>{f.filename}</td>
                <td style="font-size:10px">{f.hostname || f.session.substring(0,14)}</td>
                <td><span class="loot-file-tag">{f.tag}</span></td>
                <td class="build-user">{f.username || '—'}</td>
                <td style="font-variant-numeric:tabular-nums">{fmtBytes(f.size)}</td>
                <td>{fmtDateFull(f.ts)}</td>
                <td><button class="tbtn tbtn-sm tbtn-danger" on:click={() => deleteLootFile(f.rel_path)}>DELETE</button></td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>

<style>  .anomaly-filter-chk { margin-left: 0.5rem; color: var(--amber) !important; }
  .audit-anom-stripe { width: 4px; padding: 0; }
  .audit-row-warn td { background: rgba(251,191,36,0.03); }
  .audit-row-danger td { background: rgba(239,68,68,0.05); }
  .section { margin-bottom: 2rem; padding-top: 1rem; border-top: 1px solid var(--border); }
  .section-title { font-family: var(--mono); font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-2); margin-bottom: 0.8rem; }
  .date-cell { color: var(--text-2); }
  .actions-cell .tbtn { margin-right: 0.3rem; }
  .tbtn-warn { color: var(--amber); border-color: rgba(160, 120, 48, 0.3); }
  .tbtn-warn:hover { color: var(--amber); border-color: rgba(160, 120, 48, 0.6); background: rgba(160, 120, 48, 0.08); }
  .tbtn-danger { color: var(--red); border-color: rgba(192, 64, 64, 0.3); }
  .tbtn-danger:hover { color: var(--red); border-color: rgba(192, 64, 64, 0.6); background: rgba(192, 64, 64, 0.08); }
  .row-selected { background: rgba(255,255,255,0.05) !important; }
  .bulk-bar { display: flex; align-items: center; gap: 0.4rem; padding: 0.4rem 0.75rem; background: rgba(251,191,36,0.06); border: 1px solid rgba(251,191,36,0.2); border-radius: 4px; margin-bottom: 0.5rem; }
  .bulk-count { font-family: var(--mono); font-size: 0.68rem; font-weight: 600; color: #fbbf24; margin-right: 0.25rem; }
  .mono { font-variant-numeric: tabular-nums; }
  .mini-table-wrap { overflow-x: auto; }
  .mini-table { width: 100%; border-collapse: collapse; font-family: var(--mono); font-size: 0.68rem; }
  .mini-table th { text-align: left; font-size: 0.55rem; font-weight: 700; letter-spacing: 0.08em; color: var(--text-3); padding: 0.3rem 0.5rem; border-bottom: 1px solid var(--border); }
  .mini-table td { padding: 0.3rem 0.5rem; border-bottom: 1px solid rgba(255,255,255,0.04); color: var(--text-2); }
  .lh-suspicious .mono { color: #f0a000; font-weight: 600; }
  .empty-msg { font-family: var(--mono); font-size: 0.7rem; color: var(--text-3); }
  .activity-header { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; flex-wrap: wrap; }
  .activity-header .section-title { margin: 0; }
  .activity-search { flex: 1 !important; min-width: 140px !important; max-width: 260px !important; background: rgba(255,255,255,0.04) !important; border: 1px solid rgba(255,255,255,0.1) !important; color: #ccc !important; padding: 4px 8px !important; border-radius: 3px !important; font-size: 12px !important; font-family: inherit !important; }
  .activity-search::placeholder { color: rgba(255,255,255,0.25) !important; }
  .af-action { padding: 1px 6px; border-radius: 3px; font-weight: 600; font-size: 11px; text-transform: uppercase; background: rgba(255,255,255,0.06); color: rgba(255,255,255,0.5); }
  .af-clickable { cursor: pointer; }
  .af-clickable:hover { text-decoration: underline; }
  .build-user { color: #8b9dc3; }
  .loot-type-select { background: rgba(255,255,255,0.04) !important; border: 1px solid rgba(255,255,255,0.1) !important; color: #ccc !important; padding: 4px 8px !important; border-radius: 3px !important; font-size: 12px !important; font-family: inherit !important; }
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
  .bulk-label { font-family: var(--mono); font-size: 9px; font-weight: 700; letter-spacing: 0.12em; color: var(--text-3); }
  .bulk-select, .bulk-input { background: transparent !important; border: 1px solid var(--border) !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 11px !important; padding: 4px 8px !important; }
  .bulk-select option { background: #0a0e14; color: var(--text); }
  .tbtn-danger { border-color: #ef4444; color: #ef4444; }
  .tbtn-danger:hover { background: rgba(239,68,68,0.1); }
  .tbtn-sm { font-size: 9px; padding: 2px 6px; }
  .tbtn-warn { border-color: #fbbf24; color: #fbbf24; }
  .tbtn-warn:hover { background: rgba(251,191,36,0.1); }
  .ar-disabled .tbtn { opacity: 1; }
  .audit-presets-row { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; margin-bottom: 8px; }
  .audit-presets-label { font-size: 0.65rem; color: var(--text-3); font-family: var(--mono); letter-spacing: 0.05em; }
  .audit-preset-chip { display: inline-flex; align-items: center; background: rgba(99,102,241,0.1); border: 1px solid rgba(99,102,241,0.25); border-radius: 3px; overflow: hidden; }
  .audit-preset-btn { background: none; border: none; color: #818cf8; cursor: pointer; font-family: var(--mono); font-size: 0.65rem; padding: 2px 6px; }
  .audit-preset-btn:hover { background: rgba(99,102,241,0.15); }
  .audit-preset-rm { background: none; border: none; border-left: 1px solid rgba(99,102,241,0.2); color: #818cf8; cursor: pointer; font-size: 0.8rem; padding: 1px 5px; opacity: 0.6; }
  .audit-preset-rm:hover { opacity: 1; }
  .audit-save-wrap { display: flex; align-items: center; gap: 4px; margin-left: auto; }
  .audit-preset-input { width: 150px !important; }
  .audit-filters { margin-bottom: 12px; }
  .audit-filter-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-end; margin-bottom: 6px; }
  .audit-field { display: flex; flex-direction: column; gap: 3px; }
  .audit-field-grow { flex: 1; min-width: 150px; }
  .audit-count { font-family: var(--mono); font-size: 10px; color: var(--text-3); margin-bottom: 6px; }
  .audit-table-wrap { overflow-x: auto; max-height: 400px; overflow-y: auto; }
  .mono-cell { font-family: var(--mono); font-size: 10px; color: var(--text-2); }
  .detail-cell { font-family: var(--mono); font-size: 10px; color: var(--text-3); max-width: 300px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .live-ticker-strip { display: flex; flex-wrap: wrap; gap: 0 12px; align-items: center; background: rgba(255,255,255,0.02); border: 1px solid rgba(255,255,255,0.06); border-left: 3px solid var(--accent); border-radius: 4px; padding: 6px 10px; margin-bottom: 1rem; font-size: 0.72rem; }
  .live-ticker-label { font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.12em; color: var(--accent); margin-right: 6px; flex-shrink: 0; }
  .live-tick-item { display: flex; align-items: center; gap: 5px; white-space: nowrap; }
  .live-tick-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--green); flex-shrink: 0; animation: tick-pulse 1.5s ease-in-out infinite; }
  .live-tick-time { color: var(--text-3); font-family: var(--mono); font-size: 0.65rem; }
  .live-tick-action { color: var(--text-2); font-family: var(--mono); }
  .live-tick-who { color: var(--text-3); }
  .tbtn-danger { color: var(--red, #ef4444) !important; }
  .tbtn-danger:not(:disabled):hover { background: rgba(239,68,68,0.12) !important; }
  .tbtn-sm { font-size: 0.65rem; padding: 3px 7px; }
</style>
