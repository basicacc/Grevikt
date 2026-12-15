<script>
  import { fmtTs } from '../../lib/utils.js'
  import { fmtUptime } from '../../lib/admin/format.js'
  import { healthColor } from '../../lib/admin/format.js'

  export let closeWizard
  export let error
  export let health
  export let loadSpokes
  export let openWizard
  export let spokeDisconnect
  export let spokeDrain
  export let spokesExpanded
  export let spokesList
  export let spokesLoading
  export let toggleSpokeExpand
  export let wizCopyConfig
  export let wizDownloadEnv
  export let wizError
  export let wizLabel
  export let wizLoading
  export let wizOpen
  export let wizRegister
  export let wizResult
  export let wizStep
  export let wizUrl
</script>

  <div class="section">
    <div class="section-header">
      <h3 class="section-title">SPOKE NODES</h3>
      <div style="display:flex;gap:6px">
        <button class="tbtn tbtn-accent" on:click={openWizard}>REGISTER SPOKE</button>
        <button class="tbtn" on:click={loadSpokes}>REFRESH</button>
      </div>
    </div>
    {#if spokesLoading}
      <p class="dim">Loading…</p>
    {:else if spokesList.length === 0}
      <p class="dim">No spokes registered. Start a spoke node with GREVIKT_ROLE=spoke and point SPOKE_HUB_URL here.</p>
    {:else}
      <table class="spokes-table">
        <thead>
          <tr>
            <th>ID</th>
            <th>STATUS</th>
            <th>SESSIONS</th>
            <th>PUBLIC URL</th>
            <th>LAST SEEN</th>
            <th>ACTIONS</th>
          </tr>
        </thead>
        <tbody>
          {#each spokesList as sp}
            {@const expanded = spokesExpanded.has(sp.id)}
            <tr class="spokes-row" class:spokes-row-online={sp.status === 'online'}
                on:click={() => toggleSpokeExpand(sp.id)} style="cursor:pointer">
              <td class="spokes-id">
                <span class="spoke-expand-caret">{expanded ? '▾' : '▸'}</span>{sp.id}
              </td>
              <td>
                <span class="spokes-status-pill"
                  class:spokes-pill-online={sp.status === 'online'}
                  class:spokes-pill-offline={sp.status === 'offline'}
                  class:spokes-pill-pending={sp.status === 'pending'}>
                  {sp.status}
                </span>
                {#if sp.drained}
                  <span class="spoke-drain-badge">DRAINING</span>
                {/if}
              </td>
              <td class="spokes-sessions">{sp.session_count ?? 0}</td>
              <td class="spokes-url">{sp.public_url || '—'}</td>
              <td class="spokes-ts">{sp.last_seen ? fmtTs(sp.last_seen) : '—'}</td>
              <td class="spokes-actions" on:click|stopPropagation>
                <button class="tbtn tbtn-sm"
                  on:click={() => spokeDrain(sp.id, !sp.drained)}
                  title={sp.drained ? 'Resume accepting new sessions' : 'Stop accepting new sessions'}>
                  {sp.drained ? 'UNDRAIN' : 'DRAIN'}
                </button>
                <button class="tbtn tbtn-sm tbtn-danger"
                  on:click={() => spokeDisconnect(sp.id)}
                  disabled={sp.status !== 'online'}
                  title="Terminate spoke WebSocket connection">
                  DISCONNECT
                </button>
              </td>
            </tr>
            {#if expanded}
              <tr class="spoke-detail-row">
                <td colspan="6">
                  <div class="spoke-detail-panel">
                    <div class="spoke-health-grid">
                      <div class="spoke-health-item">
                        <span class="spoke-health-label">CPU</span>
                        <span class="spoke-health-val" style="color:{healthColor(sp.cpu_pct)}">
                          {sp.cpu_pct != null ? sp.cpu_pct.toFixed(1) + '%' : '—'}
                        </span>
                        {#if sp.cpu_pct != null}
                          <div class="spoke-bar-track"><div class="spoke-bar-fill" style="width:{sp.cpu_pct}%;background:{healthColor(sp.cpu_pct)}"></div></div>
                        {/if}
                      </div>
                      <div class="spoke-health-item">
                        <span class="spoke-health-label">RAM</span>
                        <span class="spoke-health-val" style="color:{healthColor(sp.mem_pct)}">
                          {sp.mem_pct != null ? sp.mem_pct.toFixed(1) + '%' : '—'}
                        </span>
                        {#if sp.mem_pct != null}
                          <div class="spoke-bar-track"><div class="spoke-bar-fill" style="width:{sp.mem_pct}%;background:{healthColor(sp.mem_pct)}"></div></div>
                        {/if}
                      </div>
                      <div class="spoke-health-item">
                        <span class="spoke-health-label">UPTIME</span>
                        <span class="spoke-health-val">{fmtUptime(sp.uptime_s)}</span>
                      </div>
                      <div class="spoke-health-item">
                        <span class="spoke-health-label">VERSION</span>
                        <span class="spoke-health-val" style="font-family:var(--mono)">{sp.version ?? '—'}</span>
                      </div>
                      <div class="spoke-health-item">
                        <span class="spoke-health-label">SESSIONS</span>
                        <span class="spoke-health-val">{sp.session_count ?? 0}</span>
                      </div>
                    </div>
                    {#if !sp.online}
                      <p class="spoke-detail-offline">Spoke offline — health data from last connection</p>
                    {/if}
                  </div>
                </td>
              </tr>
            {/if}
          {/each}
        </tbody>
      </table>
    {/if}
  </div>

  <!-- Registration wizard modal -->
  {#if wizOpen}
    <div class="confirm-overlay" on:click|self={closeWizard}>
      <div class="wiz-dialog">
        {#if wizStep === 1}
          <p class="confirm-title">REGISTER SPOKE — Step 1 of 2</p>
          <p class="confirm-msg">Enter the spoke's public address. A unique spoke ID and .env config will be generated for you to deploy on the spoke machine.</p>
          <div class="wiz-fields">
            <div class="wiz-field">
              <label>Public URL <span class="wiz-req">*</span></label>
              <input class="filter-input" style="width:100%" bind:value={wizUrl} placeholder="https://spoke1.example.com" autofocus />
            </div>
            <div class="wiz-field">
              <label>Label <span class="wiz-opt">(optional)</span></label>
              <input class="filter-input" style="width:100%" bind:value={wizLabel} placeholder="e.g. EU-West" />
            </div>
          </div>
          {#if wizError}<p class="wiz-error">{wizError}</p>{/if}
          <div class="confirm-actions">
            <button class="tbtn" on:click={closeWizard}>CANCEL</button>
            <button class="tbtn tbtn-accent" on:click={wizRegister} disabled={wizLoading}>
              {wizLoading ? 'REGISTERING…' : 'REGISTER'}
            </button>
          </div>

        {:else if wizStep === 3 && wizResult}
          <p class="confirm-title">REGISTER SPOKE — Step 2 of 2</p>
          <p class="confirm-msg">Spoke <code class="wiz-code">{wizResult.spoke_id}</code> registered. Copy the config below to your spoke machine and start the process.</p>
          <pre class="wiz-config">{wizResult.config_template}</pre>
          {#if !wizResult.secret_token}
            <p class="wiz-warn">⚠ SPOKE_SECRET is not set on this hub. Set it before the spoke can authenticate.</p>
          {/if}
          <div class="confirm-actions">
            <button class="tbtn" on:click={wizCopyConfig}>COPY</button>
            <button class="tbtn" on:click={wizDownloadEnv}>DOWNLOAD .env</button>
            <button class="tbtn tbtn-accent" on:click={closeWizard}>DONE</button>
          </div>
        {/if}
      </div>
    </div>
  {/if}

<style>  .section { margin-bottom: 2rem; padding-top: 1rem; border-top: 1px solid var(--border); }
  .section-title { font-family: var(--mono); font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-2); margin-bottom: 0.8rem; }
  .actions-cell .tbtn { margin-right: 0.3rem; }
  .tbtn-danger { color: var(--red); border-color: rgba(192, 64, 64, 0.3); }
  .tbtn-danger:hover { color: var(--red); border-color: rgba(192, 64, 64, 0.6); background: rgba(192, 64, 64, 0.08); }
  .activity-header .section-title { margin: 0; }
  .tbtn-danger { border-color: #ef4444; color: #ef4444; }
  .tbtn-danger:hover { background: rgba(239,68,68,0.1); }
  .tbtn-sm { font-size: 9px; padding: 2px 6px; }
  .ar-disabled .tbtn { opacity: 1; }
  .filter-select, .filter-input { background: var(--bg-2) !important; border: 1px solid var(--border) !important; border-radius: 4px !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 0.75rem !important; padding: 4px 8px !important; outline: none !important; }
  .filter-select:focus, .filter-input:focus { border-color: var(--accent) !important; }
  .filter-input::placeholder { color: var(--text-3) !important; }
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
  :global(.confirm-overlay) { position: fixed; inset: 0; z-index: 9999; background: rgba(0,0,0,0.65); backdrop-filter: blur(2px); display: flex; align-items: center; justify-content: center; }
  :global(.confirm-title) { margin: 0 0 0.6rem; font-family: var(--mono); font-size: 0.85rem; letter-spacing: 0.06em; color: var(--text); }
  :global(.confirm-msg) { margin: 0 0 1.25rem; font-size: 0.82rem; color: var(--text-2); line-height: 1.5; }
  :global(.confirm-actions) { display: flex; justify-content: flex-end; gap: 8px; }
  .tbtn-sm { font-size: 0.65rem; padding: 3px 7px; }
  .archives-table tr.dim { opacity: 0.45; }
</style>
