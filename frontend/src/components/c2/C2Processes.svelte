<script>
  export let currentPlatform
  export let expandedPid
  export let injectProc
  export let killProc
  export let lockedByOther
  export let procActionLog
  export let procAutoRefresh
  export let procFilter
  export let procInjectPid
  export let procInjectTech
  export let procLastTs
  export let procList
  export let procLoading
  export let procSortCol
  export let procSortDir
  export let procTableWrap
  export let procUserFilter
  export let refreshProcList
  export let resumeProc
  export let selCaps
  export let selectedSid
  export let sessionModules
  export let setPriority
  export let sortProc
  export let suspendProc
  export let toggleProcAutoRefresh
  export let triggerFeedback
  import { formatBytes, relativeTime } from '../../lib/utils.js'
</script>

      <div class="sysinfo-wrap">
        <div class="toolbar" style="flex-wrap:wrap;gap:4px">
          <input class="patch-input si-filter" style="min-width:120px" type="text" bind:value={procFilter} placeholder="Filter name/user…">
          <select class="patch-input" style="width:90px;font-size:0.7rem" bind:value={procUserFilter}>
            <option value="all">All users</option>
            <option value="system">System</option>
            <option value="user">User</option>
          </select>
          <button class="tbtn" disabled={!selectedSid || lockedByOther || procLoading} on:click={refreshProcList}>
            {procLoading ? 'Fetching…' : 'Refresh'}
          </button>
          <button class="tbtn" class:active-toggle={procAutoRefresh} disabled={!selectedSid} on:click={toggleProcAutoRefresh}
            title="Auto-refresh every 10s">{procAutoRefresh ? 'Auto ON' : 'Auto'}</button>
          {#if procLastTs}<span class="info-txt">fetched {relativeTime(procLastTs)}</span>{/if}
          {#if triggerFeedback['proclist']}<span class="ok-badge">sent</span>{/if}
        </div>

        {#if !selectedSid}
          <div class="empty-msg padded">Select a session first.</div>
        {:else if procLoading}
          <div class="empty-msg padded">Waiting for implant response…</div>
        {:else if procList.length === 0}
          <div class="empty-msg padded">Click Refresh to fetch the process list.</div>
        {:else}
          {@const _piTechsAll = (sessionModules.process_inject || {}).techniques || []}
          {@const _piTechs = currentPlatform === 'linux' ? _piTechsAll.filter(t => t === 'proc_mem') : _piTechsAll}
          {@const _canInject = selCaps.has('process_inject') && _piTechs.length > 0}
          {@const filtered = (() => {
            let arr = procList
            if (procFilter) {
              const f = procFilter.toLowerCase()
              arr = arr.filter(p => (p.name||'').toLowerCase().includes(f) || (p.user||'').toLowerCase().includes(f) || String(p.pid).includes(f))
            }
            if (procUserFilter === 'system') arr = arr.filter(p => !p.user || p.user === 'root' || p.user === 'SYSTEM' || p.user === 'NT AUTHORITY')
            else if (procUserFilter === 'user') arr = arr.filter(p => p.user && p.user !== 'root' && p.user !== 'SYSTEM' && p.user !== 'NT AUTHORITY')
            arr = [...arr].sort((a, b) => {
              let av = a[procSortCol] ?? '', bv = b[procSortCol] ?? ''
              if (procSortCol === 'pid' || procSortCol === 'ppid' || procSortCol === 'mem') { av = Number(av); bv = Number(bv) }
              return av < bv ? -procSortDir : av > bv ? procSortDir : 0
            })
            return arr
          })()}

          {#if procInjectPid !== null}
          <div class="proc-inject-bar">
            <span class="si-mono" style="font-size:0.72rem">Inject into PID {procInjectPid}</span>
            <select class="patch-input" style="font-size:0.7rem;width:160px" bind:value={procInjectTech}>
              <option value="">-- technique --</option>
              {#each _piTechs as t}<option value={t}>{t}</option>{/each}
            </select>
            <button class="tbtn" disabled={!procInjectTech || lockedByOther}
              on:click={() => injectProc(procInjectPid, procInjectTech)}>Run</button>
            <button class="tbtn" on:click={() => { procInjectPid = null; procInjectTech = '' }}>Cancel</button>
          </div>
          {/if}

          <div class="si-table-wrap" bind:this={procTableWrap}>
            <table class="si-table">
              <thead>
                <tr>
                  <th class="sort-hdr" on:click={() => sortProc('pid')}>PID{procSortCol==='pid' ? (procSortDir>0?' ▲':' ▼') : ''}</th>
                  <th class="sort-hdr si-dim" on:click={() => sortProc('ppid')}>PPID{procSortCol==='ppid' ? (procSortDir>0?' ▲':' ▼') : ''}</th>
                  <th class="sort-hdr" on:click={() => sortProc('name')}>Name{procSortCol==='name' ? (procSortDir>0?' ▲':' ▼') : ''}</th>
                  <th class="sort-hdr" on:click={() => sortProc('user')}>User{procSortCol==='user' ? (procSortDir>0?' ▲':' ▼') : ''}</th>
                  <th class="sort-hdr si-dim" on:click={() => sortProc('mem')}>Mem{procSortCol==='mem' ? (procSortDir>0?' ▲':' ▼') : ''}</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {#each filtered as p (p.pid)}
                <tr class="proc-row" class:proc-row-expanded={expandedPid === p.pid}
                    class:proc-row-injecting={procInjectPid === p.pid}
                    on:click={() => expandedPid = expandedPid === p.pid ? null : p.pid}>
                  <td class="si-mono">{p.pid}</td>
                  <td class="si-mono si-dim">{p.ppid || ''}</td>
                  <td class="si-name">{p.name}</td>
                  <td class="si-user">{p.user || ''}</td>
                  <td class="si-mono si-dim">{formatBytes(p.mem || 0)}</td>
                  <td class="proc-actions" on:click|stopPropagation>
                    {#if _canInject}
                    <button class="proc-act-btn proc-inject-btn" disabled={lockedByOther}
                      on:click={() => { procInjectPid = p.pid; procInjectTech = _piTechs[0] || '' }}>Inject</button>
                    {/if}
                    <details class="proc-act-more">
                      <summary class="proc-act-dots">···</summary>
                      <div class="proc-act-dropdown">
                        <button class="proc-act-item proc-act-kill" disabled={lockedByOther}
                          on:click={() => killProc(p.pid)}>Kill</button>
                        <button class="proc-act-item" disabled={lockedByOther}
                          on:click={() => suspendProc(p.pid)}>Suspend</button>
                        <button class="proc-act-item" disabled={lockedByOther}
                          on:click={() => resumeProc(p.pid)}>Resume</button>
                        <select class="proc-prio-sel patch-input proc-act-prio" disabled={lockedByOther}
                          on:change={e => { if (e.target.value) { setPriority(p.pid, e.target.value); e.target.value = '' } }}>
                          <option value="">Priority…</option>
                          <option value="low">Low</option>
                          <option value="normal">Normal</option>
                          <option value="high">High</option>
                          <option value="realtime">Realtime</option>
                        </select>
                      </div>
                    </details>
                  </td>
                </tr>
                {#if expandedPid === p.pid}
                <tr class="proc-detail-row">
                  <td colspan="6">
                    <div class="proc-detail">
                      <span><b>PID</b> {p.pid}</span>
                      <span><b>PPID</b> {p.ppid || '-'}</span>
                      <span><b>User</b> {p.user || '-'}</span>
                      <span><b>Mem</b> {formatBytes(p.mem || 0)}</span>
                      {#if p.path}<span class="proc-detail-path"><b>Path</b> {p.path}</span>{/if}
                    </div>
                  </td>
                </tr>
                {/if}
                {/each}
              </tbody>
            </table>
          </div>
          <div class="si-footer">{filtered.length} / {procList.length} processes</div>

          {#if procActionLog.length > 0}
          <div class="proc-action-log">
            <span class="section-title" style="font-size:0.65rem">ACTION LOG</span>
            {#each procActionLog as l}
            <div class="proc-log-row">
              <span class="si-mono si-dim" style="font-size:0.62rem">{l.tag}</span>
              <span class="si-mono" style="font-size:0.62rem;color:var(--c-accent)">{l.data}</span>
            </div>
            {/each}
          </div>
          {/if}
        {/if}
      </div>

<style>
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
  .sysinfo-wrap { flex:1; display:flex; flex-direction:column; overflow:hidden }
  .si-filter { flex:1 !important; max-width:260px !important; }
  .sort-hdr { cursor:pointer; user-select:none }
  .sort-hdr:hover { color:var(--c-accent) }
  .proc-row { cursor:pointer }
  .proc-actions { white-space:nowrap; padding:0.15rem 0.4rem }
  .proc-act-btn {
    background:transparent; border:1px solid var(--border); color:var(--text-2);
    font-family:var(--mono); font-size:0.6rem; padding:1px 5px; cursor:pointer;
    border-radius:2px; margin-left:2px;
  }
  .proc-act-btn:hover:not(:disabled) { border-color:var(--c-accent); color:var(--c-accent) }
  .proc-inject-btn { border-color:var(--c-warn,#e8a838); color:var(--c-warn,#e8a838) }
  .proc-inject-btn:hover:not(:disabled) { background:rgba(232,168,56,0.08) }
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
  .proc-act-prio { width:100% !important; font-size:0.62rem !important; border:none !important; border-top:1px solid var(--border) !important; border-radius:0 !important; background:var(--bg-2) !important; }
  .proc-prio-sel { width:80px !important; font-size:0.6rem !important; padding:1px 2px !important; margin-left:2px !important; }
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
  .patch-input { padding: 0.25rem 0.4rem !important; font-size: 0.72rem !important; }


  .upload-lbl.disabled { opacity: 0.4; cursor: not-allowed }
  .proc-row-expanded td { background:var(--bg-2) }
  .proc-row-injecting td { background:rgba(232,168,56,0.06) !important }
  .active-toggle { border-color:var(--c-accent) !important; color:var(--c-accent) !important }
</style>
