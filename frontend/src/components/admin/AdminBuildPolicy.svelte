<script>
  import { api } from '../../lib/api.js'
  import { apiJson } from '../../lib/api.js'
  import { fetchDownload } from '../../lib/utils.js'

  export let BP_FIELDS
  export let BP_OPS
  export let BP_TIERS
  export let actionMsg
  export let addCampaignMember
  export let adminSessionsList
  export let adminSessionsLoading
  export let allBuilds
  export let allCampaigns
  export let allGates
  export let allListeners
  export let askConfirm
  export let bpTab
  export let brNewAction
  export let brNewConds
  export let brNewMsg
  export let brNewName
  export let brNewTiers
  export let brSaving
  export let brTestResults
  export let buildRules
  export let buildRulesLoading
  export let buildsAllPageSelected
  export let buildsAllSelected
  export let buildsBulkRunning
  export let buildsFilter
  export let buildsLoading
  export let buildsModuleFilter
  export let buildsObfuscFilter
  export let buildsOsFilter
  export let buildsPage
  export let buildsPageCount
  export let buildsPageSize
  export let buildsSelected
  export let buildsTokenFilter
  export let buildsTransportFilter
  export let bulkAction
  export let bulkBuildsAction
  export let bulkCampaignId
  export let bulkCommand
  export let bulkConfirm
  export let bulkExecuting
  export let bulkReassignUser
  export let bulkResult
  export let bulkSelectedSessions
  export let bulkSessions
  export let bulkTargetMode
  export let bulkTargetUser
  export let campaignAddRole
  export let campaignAddUser
  export let campaignExpanded
  export let campaignStats
  export let campaignStatsLoading
  export let campaignsLoading
  export let canOperate
  export let capabilityModules
  export let deleteBuild
  export let deleteBuildRule
  export let error
  export let executeBulk
  export let expandCampaign
  export let expandedBuild
  export let expandedGate
  export let exportCampaignReport
  export let fmtBytes
  export let fmtDateFull
  export let gateDetail
  export let gateDetailLoading
  export let gatesLoading
  export let glDiv
  export let killGate
  export let listenersLoading
  export let loadAdminSessions
  export let loadBuildRules
  export let loadBuilds
  export let loadBulkSessions
  export let loadCampaigns
  export let loadGateDetail
  export let loadGates
  export let loadListeners
  export let loadLoginGeo
  export let loginGeo
  export let loginGeoCountry
  export let loginGeoSince
  export let loginGeoUntil
  export let loginGeoUserId
  export let mapDiv
  export let mapOsFilter
  export let mapShowLogins
  export let mapShowSessions
  export let pagedBuilds
  export let refreshMap
  export let removeCampaignMember
  export let revoke
  export let revokeBuildToken
  export let revokeGate
  export let saveBuildRule
  export let sessionGeo
  export let setCampaignStatus
  export let sfCountry
  export let sfOnline
  export let sfOs
  export let sfQ
  export let sfTakenOver
  export let sfTransport
  export let sfUserId
  export let startListener
  export let stats
  export let stopListener
  export let switchBpTab
  export let testBuildRule
  export let toggleBuildRule
  export let toggleBulkSession
  export let updateMapMarkers
  export let users
</script>


  <!-- Build-policy sub-tab nav -->
  <div class="bp-tab-nav">
    <button class="bp-tab-btn" class:active={bpTab === 'sessions'} on:click={() => switchBpTab('sessions')}>SESSIONS</button>
    <button class="bp-tab-btn" class:active={bpTab === 'builds'} on:click={() => switchBpTab('builds')}>BUILDS</button>
    <button class="bp-tab-btn" class:active={bpTab === 'infra'} on:click={() => switchBpTab('infra')}>INFRA</button>
    <button class="bp-tab-btn" class:active={bpTab === 'campaigns'} on:click={() => switchBpTab('campaigns')}>CAMPAIGNS</button>
    <button class="bp-tab-btn" class:active={bpTab === 'policy'} on:click={() => switchBpTab('policy')}>POLICY</button>
  </div>

  {#if bpTab === 'sessions'}
  <!-- Session Map -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">SESSION MAP</h3>
      <span class="map-count">{sessionGeo.length} session{sessionGeo.length !== 1 ? 's' : ''} · {loginGeo.length} login{loginGeo.length !== 1 ? 's' : ''}</span>
      <button class="tbtn" on:click={refreshMap}>REFRESH</button>
      <button class="tbtn tbtn-warn" on:click={async () => { try { await apiJson('/api/admin/sessions/geo/cache', {method:'DELETE'}) } catch {} sessionGeo = []; loginGeo = [] }}>CLEAR GEO CACHE</button>
    </div>
    <div class="map-filters">
      <label class="map-toggle">
        <input type="checkbox" bind:checked={mapShowSessions} on:change={updateMapMarkers} />
        <span class="legend-dot legend-desktop"></span> Sessions
      </label>
      <label class="map-toggle">
        <input type="checkbox" bind:checked={mapShowLogins} on:change={updateMapMarkers} />
        <span class="legend-dot legend-login"></span> Logins
      </label>
      <select class="map-os-filter" bind:value={mapOsFilter} on:change={updateMapMarkers}>
        <option value="">All OS</option>
        <option value="windows">Windows</option>
        <option value="linux">Linux</option>
        <option value="android">Android</option>
      </select>
    </div>
    {#if mapShowLogins}
    <div class="map-login-filters">
      <span class="map-filter-label">LOGIN FILTERS</span>
      <input type="date" class="filter-input" bind:value={loginGeoSince} title="Since" />
      <span class="map-filter-sep">—</span>
      <input type="date" class="filter-input" bind:value={loginGeoUntil} title="Until" />
      <select class="filter-select" bind:value={loginGeoUserId}>
        <option value="">All users</option>
        {#each users as u}<option value={u.id}>{u.username}</option>{/each}
      </select>
      <input type="text" class="filter-input" bind:value={loginGeoCountry}
        placeholder="Country…" style="width:100px"
        on:keydown={e => e.key === 'Enter' && loadLoginGeo()} />
      <button class="tbtn tbtn-sm" on:click={loadLoginGeo}>APPLY</button>
      {#if loginGeoSince || loginGeoUntil || loginGeoUserId || loginGeoCountry}
        <button class="tbtn tbtn-sm" on:click={() => {
          loginGeoSince=''; loginGeoUntil=''; loginGeoUserId=''; loginGeoCountry=''; loginGeo = []
        }}>CLEAR</button>
        <span class="map-filter-active">filtered</span>
      {/if}
    </div>
    {/if}
    <div class="map-wrap">
      <div bind:this={glDiv} class="gl-basemap"></div>
      <div bind:this={mapDiv} class="session-map"></div>
      {#if sessionGeo.length === 0 && loginGeo.length === 0}
        <div class="map-empty">No geolocated data</div>
      {/if}
    </div>
    <div class="map-legend">
      <span class="legend-dot legend-desktop"></span> Desktop
      <span class="legend-dot legend-android"></span> Android
      <span class="legend-dot legend-login"></span> Login
      {#if sessionGeo.length > 0}
        <span class="map-summary">
          {[...new Set(sessionGeo.map(s => s.country))].length} countries ·
          {[...new Set(sessionGeo.map(s => s.addr))].length} unique IPs
        </span>
      {/if}
    </div>
  </div>

  <!-- Sessions List -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">SESSIONS ({adminSessionsList.length})</h3>
      <button class="tbtn" on:click={loadAdminSessions} disabled={adminSessionsLoading}>
        {adminSessionsLoading ? 'LOADING...' : 'SEARCH'}
      </button>
    </div>
    <div class="sess-filter-row">
      <select class="filter-select" bind:value={sfUserId}>
        <option value="">All users</option>
        {#each users as u}
          <option value={u.id}>{u.username}</option>
        {/each}
      </select>
      <select class="filter-select" bind:value={sfOs}>
        <option value="">OS: all</option>
        <option value="windows">Windows</option>
        <option value="linux">Linux</option>
        <option value="android">Android</option>
      </select>
      <select class="filter-select" bind:value={sfTransport}>
        <option value="">Transport: all</option>
        <option value="http">http</option>
        <option value="shell">shell</option>
        <option value="exfil">exfil</option>
        <option value="ws">ws</option>
        <option value="tcp">tcp</option>
      </select>
      <input type="text" class="filter-input" bind:value={sfCountry}
        placeholder="Country code (US, GB…)" style="width:130px"
        on:keydown={(e) => e.key === 'Enter' && loadAdminSessions()} />
      <input type="text" class="filter-input" bind:value={sfQ}
        placeholder="Search ID / hostname / IP"
        on:keydown={(e) => e.key === 'Enter' && loadAdminSessions()} />
      <label class="sess-filter-check">
        <input type="checkbox" bind:checked={sfTakenOver} />
        taken over
      </label>
      <label class="sess-filter-check">
        <input type="checkbox" bind:checked={sfOnline} />
        online (&lt;60s)
      </label>
      <button class="tbtn tbtn-sm" on:click={() => { sfUserId=''; sfOs=''; sfTransport=''; sfCountry=''; sfQ=''; sfTakenOver=false; sfOnline=false; loadAdminSessions() }}>CLEAR</button>
    </div>
    {#if adminSessionsLoading}
      <p class="empty-msg">Loading...</p>
    {:else if adminSessionsList.length === 0}
      <p class="empty-msg">No sessions match filters</p>
    {:else}
      <div class="sess-list-wrap">
        <table class="sess-list-table">
          <thead>
            <tr>
              <th>HOSTNAME</th>
              <th>ADDR</th>
              <th>OS</th>
              <th>VIA</th>
              <th>USER</th>
              <th>LAST SEEN</th>
              <th>EXFIL</th>
              <th>PENDING</th>
              <th>TAKEN OVER</th>
            </tr>
          </thead>
          <tbody>
            {#each adminSessionsList as s}
              <tr class="sess-list-row" title={s.id}>
                <td class="sess-hostname">{s.hostname || '—'}</td>
                <td class="mono sess-addr">{s.addr}</td>
                <td>{s.os}</td>
                <td><span class="via-badge via-{s.via}">{s.via}</span></td>
                <td>{s.username || '—'}</td>
                <td class="mono sess-ts">{fmtDateFull(s.last_seen)}</td>
                <td class="mono">{fmtBytes(s.exfil_bytes)}</td>
                <td class="mono">{s.pending_commands > 0 ? s.pending_commands : '—'}</td>
                <td>{s.taken_over_by ? (s.original_username || s.original_user_id || '?') + ' → ' + s.taken_over_by : '—'}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>

  <!-- Bulk Session Ops -->
  {#if canOperate}
  <div class="section">
    <h3 class="section-title">BULK SESSION OPS</h3>
    <div class="bulk-row">
      <div class="bulk-field">
        <label class="bulk-label">ACTION</label>
        <select class="bulk-select" bind:value={bulkAction}>
          <option value="kill">KILL</option>
          <option value="command">COMMAND</option>
          <option value="command_all">COMMAND (all sessions)</option>
          <option value="takeover">TAKEOVER</option>
          <option value="move_campaign">MOVE TO CAMPAIGN</option>
          <option value="reassign">REASSIGN OPERATOR</option>
        </select>
      </div>
      {#if bulkAction !== 'command_all'}
        <div class="bulk-field">
          <label class="bulk-label">TARGET</label>
          <select class="bulk-select" bind:value={bulkTargetMode} on:change={() => { if (bulkTargetMode === 'sessions' && !bulkSessions.length) loadBulkSessions() }}>
            <option value="user">By user</option>
            <option value="sessions">By session</option>
          </select>
        </div>
        {#if bulkTargetMode === 'user'}
          <div class="bulk-field">
            <label class="bulk-label">USER</label>
            <select class="bulk-select" bind:value={bulkTargetUser}>
              <option value="">— select user —</option>
              {#each users as u}
                <option value={u.id}>{u.username}</option>
              {/each}
            </select>
          </div>
        {/if}
      {/if}
      {#if bulkAction === 'command' || bulkAction === 'command_all'}
        <div class="bulk-field bulk-field-grow">
          <label class="bulk-label">COMMAND</label>
          <input type="text" class="bulk-input" bind:value={bulkCommand} placeholder="whoami" />
        </div>
      {/if}
      {#if bulkAction === 'move_campaign'}
        <div class="bulk-field bulk-field-grow">
          <label class="bulk-label">CAMPAIGN</label>
          <select class="bulk-select" bind:value={bulkCampaignId}>
            <option value="">— select campaign —</option>
            {#each allCampaigns as c}
              <option value={c.id}>{c.name} ({c.status})</option>
            {/each}
          </select>
        </div>
      {/if}
      {#if bulkAction === 'reassign'}
        <div class="bulk-field bulk-field-grow">
          <label class="bulk-label">REASSIGN TO</label>
          <select class="bulk-select" bind:value={bulkReassignUser}>
            <option value="">— select user —</option>
            {#each users as u}
              <option value={u.id}>{u.username}</option>
            {/each}
          </select>
        </div>
      {/if}
    </div>
    {#if bulkTargetMode === 'sessions' && bulkAction !== 'command_all'}
      <div class="bulk-session-list">
        {#if bulkSessions.length === 0}
          <p class="empty-msg">No active sessions</p>
        {:else}
          {#each bulkSessions as s}
            <label class="bulk-session-item" class:bulk-session-selected={bulkSelectedSessions.has(s.id)}>
              <input type="checkbox" checked={bulkSelectedSessions.has(s.id)} on:change={() => toggleBulkSession(s.id)} />
              <span class="bulk-sess-id">{s.id.substring(0, 16)}…</span>
              <span class="bulk-sess-meta">{s.owner || '?'} · {s.addr} · {s.os || '?'}</span>
            </label>
          {/each}
        {/if}
      </div>
    {/if}
    <div class="bulk-actions">
      {#if !bulkConfirm}
        <button class="tbtn tbtn-danger" on:click={() => bulkConfirm = true}
          disabled={bulkExecuting
            || (bulkAction !== 'command_all' && bulkTargetMode === 'user' && !bulkTargetUser && bulkAction !== 'move_campaign' && bulkAction !== 'reassign')
            || (bulkAction !== 'command_all' && bulkTargetMode === 'sessions' && bulkSelectedSessions.size === 0)
            || ((bulkAction === 'command' || bulkAction === 'command_all') && !bulkCommand)
            || (bulkAction === 'move_campaign' && !bulkCampaignId)
            || (bulkAction === 'reassign' && !bulkReassignUser)}>
          EXECUTE
        </button>
      {:else}
        <span class="bulk-warn">Are you sure? This affects {bulkAction === 'command_all' ? 'ALL sessions' : bulkTargetMode === 'sessions' ? `${bulkSelectedSessions.size} selected session(s)` : 'all sessions for selected user'}.</span>
        <button class="tbtn tbtn-danger" on:click={executeBulk} disabled={bulkExecuting}>
          {bulkExecuting ? 'EXECUTING...' : 'CONFIRM'}
        </button>
        <button class="tbtn" on:click={() => bulkConfirm = false} disabled={bulkExecuting}>CANCEL</button>
      {/if}
    </div>
    {#if bulkResult}
      <div class="bulk-result" class:bulk-error={bulkResult.error}>
        {#if bulkResult.error}
          {bulkResult.error}
        {:else if bulkResult.moved !== undefined}
          MOVE TO CAMPAIGN: {bulkResult.moved} session(s) updated
        {:else if bulkResult.reassigned !== undefined}
          REASSIGN: {bulkResult.reassigned} session(s) reassigned
        {:else}
          {bulkResult.action}: {bulkResult.results?.length || 0} session(s) — {bulkResult.results?.filter(r => r.result !== 'not_found').length || 0} affected
        {/if}
      </div>
    {/if}
  </div>
  {/if}
  {/if}

  {#if bpTab === 'builds'}
  <!-- Build Audit Trail -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">BUILD AUDIT TRAIL ({allBuilds.length})</h3>
      <button class="tbtn" on:click={loadBuilds}>SEARCH</button>
    </div>
    <div class="build-filters">
      <input type="text" class="build-filter-input" bind:value={buildsFilter} placeholder="Search builds..." on:keydown={(e) => e.key === 'Enter' && loadBuilds()} />
      <select class="build-filter-select" bind:value={buildsModuleFilter} on:change={loadBuilds}>
        <option value="">MODULE: ALL</option>
        {#each capabilityModules as m}
          <option value={m}>{m}</option>
        {/each}
      </select>
      <select class="build-filter-select" bind:value={buildsOsFilter} on:change={loadBuilds}>
        <option value="">OS: ALL</option>
        <option value="windows">windows</option>
        <option value="linux">linux</option>
        <option value="android">android</option>
      </select>
      <select class="build-filter-select" bind:value={buildsTransportFilter} on:change={loadBuilds}>
        <option value="">TRANSPORT: ALL</option>
        <option value="http">http</option>
        <option value="tcp">tcp</option>
        <option value="dns">dns</option>
        <option value="icmp">icmp</option>
      </select>
      <select class="build-filter-select" bind:value={buildsObfuscFilter} on:change={loadBuilds}>
        <option value="">OBFUSCATION: ALL</option>
        <option value="api_hashing">api_hashing</option>
        <option value="pe_crypter">pe_crypter</option>
        <option value="ollvm">ollvm</option>
        <option value="vm_protect">vm_protect</option>
      </select>
      <select class="build-filter-select" bind:value={buildsTokenFilter} on:change={loadBuilds}>
        <option value="">TOKEN: ALL</option>
        <option value="active">active</option>
        <option value="revoked">revoked</option>
      </select>
      {#if buildsModuleFilter || buildsOsFilter || buildsTransportFilter || buildsObfuscFilter || buildsTokenFilter || buildsFilter}
        <button class="tbtn tbtn-sm" on:click={() => { buildsModuleFilter = ''; buildsOsFilter = ''; buildsTransportFilter = ''; buildsObfuscFilter = ''; buildsTokenFilter = ''; buildsFilter = ''; loadBuilds() }}>CLEAR</button>
      {/if}
    </div>
    {#if buildsLoading}
      <p class="empty-msg">Loading...</p>
    {:else if allBuilds.length === 0}
      <p class="empty-msg">No builds match filters</p>
    {:else}
      {#if buildsSelected.size > 0}
      <div class="bulk-bar">
        <span class="bulk-count">{buildsSelected.size} selected</span>
        {#if buildsAllPageSelected && !buildsAllSelected && allBuilds.length > buildsPageSize}
          <button class="tbtn tbtn-xs" on:click={() => { buildsSelected = new Set(allBuilds.map(b=>b.id)) }}>Select all {allBuilds.length}</button>
        {:else if buildsAllSelected && allBuilds.length > buildsPageSize}
          <button class="tbtn tbtn-xs" on:click={() => { buildsSelected = new Set(pagedBuilds.map(b=>b.id)) }}>Page only</button>
        {/if}
        <button class="tbtn tbtn-sm tbtn-warn" on:click={() => bulkBuildsAction('revoke')} disabled={buildsBulkRunning}>REVOKE TOKENS</button>
        <button class="tbtn tbtn-sm tbtn-danger" on:click={async () => { if(await askConfirm({ title: 'Delete Builds', message: `Delete ${buildsSelected.size} build(s)?`, danger: true, confirmLabel: 'DELETE' })) bulkBuildsAction('delete') }} disabled={buildsBulkRunning}>DELETE</button>
        <button class="tbtn tbtn-sm" on:click={() => buildsSelected = new Set()}>CLEAR</button>
      </div>
      {/if}
      <div class="mini-table-wrap">
        <table class="mini-table builds-table">
          <thead>
            <tr>
              <th><input type="checkbox" on:change={(e) => { buildsSelected = e.target.checked ? new Set(pagedBuilds.map(b=>b.id)) : new Set() }} checked={buildsAllPageSelected} /></th>
              <th>NAME</th>
              <th>OWNER</th>
              <th>OS</th>
              <th>ARCH</th>
              <th>FMT</th>
              <th>TRANSPORT</th>
              <th>MODULES</th>
              <th>OBFUSCATION</th>
              <th>SESSIONS</th>
              <th>TOKEN</th>
              <th>LAST CHECK-IN</th>
              <th>CHECK-INS</th>
              <th>FIRST IP</th>
              <th>CREATED</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {#each pagedBuilds as b}
              <tr class:row-selected={buildsSelected.has(b.id)} class:build-row-expanded={expandedBuild === b.id}
                  style="cursor:pointer" on:click={() => { expandedBuild = expandedBuild === b.id ? null : b.id }}>
                <td on:click|stopPropagation><input type="checkbox" checked={buildsSelected.has(b.id)} on:change={(e) => { if(e.target.checked) buildsSelected.add(b.id); else buildsSelected.delete(b.id); buildsSelected = buildsSelected }} /></td>
                <td class="build-name">{b.name || b.id.substring(0,12)}</td>
                <td class="build-user">{b.username || '—'}</td>
                <td>{b.target_os || '—'}</td>
                <td>{b.arch || '—'}</td>
                <td>{b.format || '—'}</td>
                <td>{b.transport || '—'}</td>
                <td>
                  <span class="mod-count" title={b.modules.join(', ')}>{b.modules.join(', ') || '—'}</span>
                </td>
                <td>
                  {#if Object.keys(b.obfuscation || {}).length}
                    <span class="obfusc-tags">{Object.keys(b.obfuscation).join(', ')}</span>
                  {:else}
                    <span class="text-muted">—</span>
                  {/if}
                </td>
                <td>
                  <span class="session-count">{b.sessions_total}</span>
                </td>
                <td class="token-cell" on:click|stopPropagation>
                  {#if b.token_revoked}
                    <span class="token-badge token-revoked">REVOKED</span>
                  {:else}
                    <span class="token-badge token-active">ACTIVE</span>
                    <button class="tbtn tbtn-sm tbtn-danger" on:click|stopPropagation={() => revokeBuildToken(b.id)}>REVOKE</button>
                  {/if}
                </td>
                <td class="mono" style="font-size:10px">{b.checkin_last_seen ? fmtDateFull(b.checkin_last_seen) : '—'}</td>
                <td class="mono" style="font-variant-numeric:tabular-nums">{b.checkin_count || '—'}</td>
                <td class="mono" style="font-size:10px">{b.checkin_first_ip || '—'}</td>
                <td>{fmtDateFull(b.created_at)}</td>
                <td style="display:flex;gap:3px;align-items:center" on:click|stopPropagation>
                  {#if b.binary}
                    <button class="tbtn tbtn-sm" on:click|stopPropagation={() => fetchDownload(`/api/download/${b.id}/${b.binary}`, b.binary).catch(() => { actionMsg = 'Download failed' })}>DL</button>
                  {/if}
                  <button class="tbtn tbtn-sm tbtn-danger" on:click|stopPropagation={() => deleteBuild(b.id)}>DELETE</button>
                </td>
              </tr>
              {#if expandedBuild === b.id}
              <tr class="build-expand-row">
                <td colspan="17">
                  <div class="build-expand">
                    <div class="build-expand-grid">
                      <div class="be-item">
                        <span class="be-label">BUILD ID</span>
                        <span class="be-val mono">{b.id}</span>
                      </div>
                      <div class="be-item">
                        <span class="be-label">C2 URL</span>
                        <span class="be-val mono">{b.c2_url || '—'}</span>
                      </div>
                      <div class="be-item">
                        <span class="be-label">SLEEP / JITTER</span>
                        <span class="be-val mono">{b.sleep || '—'} / {b.jitter || '—'}</span>
                      </div>
                      <div class="be-item">
                        <span class="be-label">LAST CHECK-IN</span>
                        <span class="be-val">{b.checkin_last_seen ? fmtDateFull(b.checkin_last_seen) : 'never'}</span>
                      </div>
                      <div class="be-item">
                        <span class="be-label">TOTAL CHECK-INS</span>
                        <span class="be-val mono">{b.checkin_count || 0}</span>
                      </div>
                      <div class="be-item">
                        <span class="be-label">FIRST SEEN IP</span>
                        <span class="be-val mono">{b.checkin_first_ip || '—'}</span>
                      </div>
                      <div class="be-item">
                        <span class="be-label">SESSIONS (TOTAL)</span>
                        <span class="be-val mono">{b.sessions_total}</span>
                      </div>
                      <div class="be-item">
                        <span class="be-label">TOKEN STATUS</span>
                        <span class="be-val">{b.token_revoked ? 'REVOKED' : 'ACTIVE'}</span>
                      </div>
                    </div>
                  </div>
                </td>
              </tr>
              {/if}
            {/each}
          </tbody>
        </table>
      </div>
      {#if buildsPageCount > 1}
        <div class="builds-pagination">
          <button class="tbtn tbtn-sm" disabled={buildsPage === 1} on:click={() => buildsPage--}>PREV</button>
          <span class="page-info">{buildsPage} / {buildsPageCount} ({allBuilds.length} total)</span>
          <button class="tbtn tbtn-sm" disabled={buildsPage === buildsPageCount} on:click={() => buildsPage++}>NEXT</button>
        </div>
      {/if}
    {/if}
  </div>
  {/if}

  {#if bpTab === 'infra'}
  <!-- Gate Control -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">GATES ({allGates.length})</h3>
      <button class="tbtn" on:click={loadGates}>REFRESH</button>
    </div>
    {#if gatesLoading}
      <p class="empty-msg">Loading...</p>
    {:else if allGates.length === 0}
      <p class="empty-msg">No gates registered</p>
    {:else}
      <div class="mini-table-wrap">
        <table class="mini-table">
          <thead>
            <tr>
              <th>NAME</th>
              <th>OWNER</th>
              <th>TOKEN</th>
              <th>TRANSPORTS</th>
              <th>PORT</th>
              <th>SESSIONS</th>
              <th>STATUS</th>
              <th>LAST SEEN</th>
              <th>ACTIONS</th>
            </tr>
          </thead>
          <tbody>
            {#each allGates as g}
              <tr style="cursor:pointer" class:build-row-expanded={expandedGate === g.id}
                  on:click={() => loadGateDetail(g.id)}>
                <td class="build-name">{g.name || g.id.substring(0,12)}</td>
                <td class="build-user">{g.username || '—'}</td>
                <td class="mono" style="font-size:10px">{g.token_masked}</td>
                <td>{(g.transports || []).join(', ')}</td>
                <td>{g.listen_port}</td>
                <td>{g.sessions}</td>
                <td>
                  <span class="token-badge" class:token-active={g.status === 'alive'}
                        class:token-revoked={g.status === 'dead'}>{g.status.toUpperCase()}</span>
                </td>
                <td>{fmtDateFull(g.last_seen)}</td>
                <td class="gate-actions" on:click|stopPropagation>
                  <button class="gate-btn gate-kill" on:click={() => killGate(g.id)} title="Queue shutdown">KILL</button>
                  <button class="gate-btn gate-revoke" on:click={() => revokeGate(g.id)} title="Revoke token permanently">REVOKE</button>
                </td>
              </tr>
              {#if expandedGate === g.id}
              <tr class="build-expand-row">
                <td colspan="9">
                  {#if gateDetailLoading && !gateDetail[g.id]}
                    <div class="build-expand"><p class="empty-msg">Loading...</p></div>
                  {:else if gateDetail[g.id]?.error}
                    <div class="build-expand"><p class="empty-msg">{gateDetail[g.id].error}</p></div>
                  {:else if gateDetail[g.id]}
                    {@const det = gateDetail[g.id]}
                    <div class="build-expand">
                      <div class="build-expand-grid" style="margin-bottom:0.75rem">
                        <div class="be-item">
                          <span class="be-label">GATE ID</span>
                          <span class="be-val mono">{g.id}</span>
                        </div>
                        <div class="be-item">
                          <span class="be-label">CREATED</span>
                          <span class="be-val">{fmtDateFull(det.config?.created_at)}</span>
                        </div>
                        <div class="be-item">
                          <span class="be-label">TRANSPORTS</span>
                          <span class="be-val mono">{(det.config?.transports || []).join(', ') || '—'}</span>
                        </div>
                        <div class="be-item">
                          <span class="be-label">PORT</span>
                          <span class="be-val mono">{det.config?.listen_port ?? '—'}</span>
                        </div>
                        <div class="be-item">
                          <span class="be-label">STATUS</span>
                          <span class="be-val">{det.config?.status?.toUpperCase() ?? '—'}</span>
                        </div>
                        <div class="be-item">
                          <span class="be-label">LAST SEEN</span>
                          <span class="be-val">{fmtDateFull(det.config?.last_seen)}</span>
                        </div>
                      </div>
                      <div class="be-label" style="margin-bottom:0.35rem">ATTACHED SESSIONS ({(det.attached_sessions || []).length})</div>
                      {#if (det.attached_sessions || []).length === 0}
                        <p class="empty-msg" style="margin:0">No sessions via this gate</p>
                      {:else}
                        <table class="mini-table" style="font-size:0.68rem">
                          <thead><tr><th>HOSTNAME</th><th>ADDR</th><th>OS</th><th>VIA</th><th>LAST SEEN</th><th></th></tr></thead>
                          <tbody>
                            {#each det.attached_sessions as s}
                              <tr>
                                <td>{s.hostname || s.id.substring(0,14)}</td>
                                <td class="mono">{s.addr || '—'}</td>
                                <td>{s.os || '—'}</td>
                                <td><span class="via-badge via-{s.via}">{s.via || '—'}</span></td>
                                <td class="mono">{fmtDateFull(s.last_seen)}</td>
                                <td>{#if s.historical}<span class="text-muted" style="font-size:0.6rem">hist</span>{/if}</td>
                              </tr>
                            {/each}
                          </tbody>
                        </table>
                      {/if}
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

  <!-- Listeners -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">LISTENERS ({allListeners.length})</h3>
      <button class="tbtn" on:click={loadListeners}>REFRESH</button>
    </div>
    {#if listenersLoading}
      <p class="empty-msg">Loading...</p>
    {:else if allListeners.length === 0}
      <p class="empty-msg">No listeners registered</p>
    {:else}
      <div class="listener-grid">
        {#each allListeners as l}
          <div class="listener-card" class:listener-stopped={l.status !== 'running'}>
            <div class="listener-top">
              <span class="listener-name">{l.name.toUpperCase()}</span>
              <span class="listener-type">{l.type}</span>
            </div>
            <div class="listener-port">{l.port ? ':' + l.port : 'N/A'}</div>
            <div class="listener-bottom">
              <span class="listener-status" class:ls-running={l.status === 'running'} class:ls-stopped={l.status !== 'running'}>{l.status.toUpperCase()}</span>
              {#if canOperate}
                {#if l.status === 'running'}
                  <button class="tbtn tbtn-sm tbtn-danger" on:click={() => stopListener(l.name)}>STOP</button>
                {:else}
                  <button class="tbtn tbtn-sm" on:click={() => startListener(l.name)}>START</button>
                {/if}
              {/if}
            </div>
          </div>
        {/each}
      </div>
    {/if}
  </div>
  {/if}

  {#if bpTab === 'campaigns'}
  <!-- Campaign Oversight -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">CAMPAIGNS ({allCampaigns.length})</h3>
      <button class="tbtn" on:click={loadCampaigns}>REFRESH</button>
    </div>
    {#if campaignsLoading}
      <p class="empty-msg">Loading...</p>
    {:else if allCampaigns.length === 0}
      <p class="empty-msg">No campaigns</p>
    {:else}
      <div class="campaign-list">
        {#each allCampaigns as c}
          <div class="campaign-card" class:campaign-archived={c.status !== 'active'}>
            <div class="campaign-header" on:click={() => expandCampaign(c.id)}>
              <div class="campaign-info">
                <span class="campaign-name">{c.name}</span>
                <span class="campaign-status-badge" class:cs-active={c.status === 'active'}
                      class:cs-archived={c.status === 'archived'} class:cs-closed={c.status === 'closed'}>
                  {c.status.toUpperCase()}
                </span>
              </div>
              <div class="campaign-meta">
                <span>by {c.creator_username || c.created_by?.substring(0,8)}</span>
                <span>{c.member_count} members</span>
                <span>{c.build_count} builds</span>
                <span>{c.session_count} sessions</span>
                <span>{campaignExpanded === c.id ? '▲' : '▼'}</span>
              </div>
            </div>
            {#if campaignExpanded === c.id}
              <div class="campaign-detail">
                {#if c.description}
                  <p class="campaign-desc">{c.description}</p>
                {/if}

                <!-- Stats grid -->
                {#if campaignStatsLoading.has(c.id)}
                  <p class="empty-msg" style="margin:0 0 0.6rem">Loading stats...</p>
                {:else if campaignStats[c.id]?.error}
                  <p class="empty-msg" style="margin:0 0 0.6rem">{campaignStats[c.id].error}</p>
                {:else if campaignStats[c.id]}
                  {@const st = campaignStats[c.id]}
                  <div class="campaign-stats-grid">
                    <div class="csg-item">
                      <span class="csg-val">{st.session_count ?? 0}</span>
                      <span class="csg-label">SESSIONS</span>
                    </div>
                    <div class="csg-item">
                      <span class="csg-val">{fmtBytes(st.exfil_bytes ?? 0)}</span>
                      <span class="csg-label">EXFIL</span>
                    </div>
                    <div class="csg-item">
                      <span class="csg-val">{st.build_count ?? 0}</span>
                      <span class="csg-label">BUILDS</span>
                    </div>
                    <div class="csg-item">
                      <span class="csg-val">{st.active_operators ?? 0}</span>
                      <span class="csg-label">ACTIVE OPS</span>
                    </div>
                    <div class="csg-item">
                      <span class="csg-val" style="font-size:0.65rem">{st.last_activity ? fmtDateFull(st.last_activity) : '—'}</span>
                      <span class="csg-label">LAST ACTIVITY</span>
                    </div>
                  </div>
                {/if}

                <div class="campaign-actions-row">
                  {#if c.status === 'active'}
                    <button class="tbtn tbtn-sm" on:click={() => setCampaignStatus(c.id, 'archived')}>ARCHIVE</button>
                    <button class="tbtn tbtn-sm tbtn-danger" on:click={() => setCampaignStatus(c.id, 'closed')}>CLOSE</button>
                  {:else if c.status === 'archived'}
                    <button class="tbtn tbtn-sm" on:click={() => setCampaignStatus(c.id, 'active')}>REACTIVATE</button>
                    <button class="tbtn tbtn-sm tbtn-danger" on:click={() => setCampaignStatus(c.id, 'closed')}>CLOSE</button>
                  {:else}
                    <button class="tbtn tbtn-sm" on:click={() => setCampaignStatus(c.id, 'active')}>REACTIVATE</button>
                  {/if}
                  <button class="tbtn tbtn-sm" on:click={() => exportCampaignReport(c)}>EXPORT REPORT</button>
                </div>
                <h5 class="campaign-sub">MEMBERS</h5>
                <div class="campaign-members">
                  {#each c.members as m}
                    <div class="cm-row">
                      <span class="cm-user">{m.username || m.user_id?.substring(0,8)}</span>
                      <span class="cm-role">{m.role}</span>
                      <button class="port-remove" on:click={() => removeCampaignMember(c.id, m.user_id)}>&times;</button>
                    </div>
                  {/each}
                  {#if c.members.length === 0}
                    <span class="empty-msg">No members</span>
                  {/if}
                </div>
                <div class="cm-add-row">
                  <select class="bulk-select" bind:value={campaignAddUser}>
                    <option value="">— add user —</option>
                    {#each users.filter(u => !c.members.find(m => m.user_id === u.id)) as u}
                      <option value={u.id}>{u.username}</option>
                    {/each}
                  </select>
                  <select class="bulk-select" bind:value={campaignAddRole}>
                    <option value="operator">operator</option>
                    <option value="admin">admin</option>
                    <option value="support">support</option>
                  </select>
                  <button class="tbtn tbtn-sm" on:click={() => addCampaignMember(c.id)} disabled={!campaignAddUser}>ADD</button>
                </div>
              </div>
            {/if}
          </div>
        {/each}
      </div>
    {/if}
  </div>
  {/if}

  {#if bpTab === 'policy'}
  <!-- Build Policy Rules -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">BUILD POLICY RULES ({buildRules.length})</h3>
      <button class="tbtn" on:click={loadBuildRules} disabled={buildRulesLoading}>REFRESH</button>
    </div>

    <!-- Existing rules list -->
    {#if buildRulesLoading}
      <p class="empty-msg">Loading...</p>
    {:else if buildRules.length === 0}
      <p class="empty-msg">No rules defined</p>
    {:else}
      <div class="mini-table-wrap">
        <table class="mini-table">
          <thead>
            <tr><th>NAME</th><th>CONDITIONS</th><th>ACTION</th><th>TIERS</th><th>MSG</th><th>ENABLED</th><th></th></tr>
          </thead>
          <tbody>
            {#each buildRules as rule}
              <tr>
                <td class="build-name">{rule.name}</td>
                <td style="font-size:0.68rem;font-family:var(--mono)">
                  {(rule.conditions || []).map(c => `${c.field} ${c.op} ${c.value || ''}`).join(' AND ')}
                </td>
                <td>
                  <span class="token-badge" class:token-revoked={rule.action==='block'} class:token-active={rule.action==='warn'}>
                    {rule.action.toUpperCase()}
                  </span>
                </td>
                <td style="font-size:0.68rem">{(rule.tiers||[]).join(', ') || 'all'}</td>
                <td style="font-size:0.68rem;max-width:180px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title={rule.msg}>{rule.msg || '—'}</td>
                <td>
                  <label class="toggle-label">
                    <input type="checkbox" checked={rule.enabled} on:change={() => toggleBuildRule(rule)} />
                  </label>
                </td>
                <td style="display:flex;gap:3px">
                  <button class="tbtn tbtn-sm" on:click={() => testBuildRule(rule)}>TEST</button>
                  <button class="tbtn tbtn-sm tbtn-danger" on:click={() => deleteBuildRule(rule.id)}>DELETE</button>
                </td>
              </tr>
              {#if brTestResults?.rule_id === rule.id}
              <tr class="build-expand-row">
                <td colspan="7">
                  <div class="build-expand">
                    <span class="be-label">TEST against last {brTestResults.total} builds — {brTestResults.hits.length} would match</span>
                    {#if brTestResults.hits.length > 0}
                      <div style="margin-top:0.4rem;display:flex;flex-wrap:wrap;gap:4px">
                        {#each brTestResults.hits as h}
                          <span class="tag-chip" style="background:rgba(239,68,68,0.12);border-color:#ef4444;color:#ef4444">
                            {h.name || h.id.substring(0,12)} ({h.target_os}/{h.transport})
                          </span>
                        {/each}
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

    <!-- New rule builder -->
    <div class="section" style="margin-top:1rem;border-top:1px solid var(--border);padding-top:1rem">
      <h4 class="section-title" style="font-size:0.72rem;margin-bottom:0.6rem">NEW RULE</h4>
      <div style="display:flex;flex-wrap:wrap;gap:0.5rem;align-items:flex-start">
        <div style="display:flex;flex-direction:column;gap:2px">
          <span class="be-label">NAME</span>
          <input class="filter-input" bind:value={brNewName} placeholder="Rule name" style="width:160px" />
        </div>
        <div style="display:flex;flex-direction:column;gap:2px">
          <span class="be-label">ACTION</span>
          <select class="filter-select" bind:value={brNewAction}>
            <option value="block">BLOCK</option>
            <option value="warn">WARN</option>
          </select>
        </div>
        <div style="display:flex;flex-direction:column;gap:2px">
          <span class="be-label">TIERS (blank = all)</span>
          <div style="display:flex;gap:4px;flex-wrap:wrap">
            {#each BP_TIERS as t}
              <label style="display:flex;align-items:center;gap:3px;font-size:0.68rem;font-family:var(--mono)">
                <input type="checkbox" checked={brNewTiers.includes(t)}
                  on:change={(e) => { brNewTiers = e.target.checked ? [...brNewTiers, t] : brNewTiers.filter(x=>x!==t) }} />
                {t}
              </label>
            {/each}
          </div>
        </div>
        <div style="display:flex;flex-direction:column;gap:2px;flex:1;min-width:200px">
          <span class="be-label">MESSAGE (shown to user)</span>
          <input class="filter-input" bind:value={brNewMsg} placeholder="Optional block/warn message" style="width:100%" />
        </div>
      </div>

      <!-- Condition rows -->
      <div style="margin-top:0.6rem">
        <span class="be-label" style="display:block;margin-bottom:0.3rem">CONDITIONS (all must match — AND logic)</span>
        {#each brNewConds as cond, i}
          <div style="display:flex;gap:4px;align-items:center;margin-bottom:4px">
            {#if i > 0}<span class="be-label" style="min-width:28px">AND</span>{/if}
            <select class="filter-select" bind:value={cond.field} style="min-width:110px">
              {#each BP_FIELDS as f}<option value={f}>{f}</option>{/each}
            </select>
            <select class="filter-select" bind:value={cond.op} style="min-width:80px">
              {#each BP_OPS as o}<option value={o.v}>{o.l}</option>{/each}
            </select>
            {#if cond.op !== 'is_null' && cond.op !== 'is_not_null'}
              <input class="filter-input" bind:value={cond.value} placeholder="value" style="width:100px" />
            {/if}
            {#if brNewConds.length > 1}
              <button class="port-remove" on:click={() => brNewConds = brNewConds.filter((_,j)=>j!==i)}>&times;</button>
            {/if}
          </div>
        {/each}
        <button class="tbtn tbtn-sm" on:click={() => brNewConds = [...brNewConds, {field:'target_os',op:'eq',value:''}]}>+ ADD CONDITION</button>
      </div>

      <div style="margin-top:0.75rem">
        <button class="tbtn" on:click={saveBuildRule} disabled={brSaving || !brNewName.trim()}>
          {brSaving ? 'SAVING...' : 'CREATE RULE'}
        </button>
      </div>
    </div>
  </div>
  {/if}

<style>  .admin-nav-btn.active { color: var(--accent); border-left-color: var(--accent); background: var(--accent-dim); }
  .section { margin-bottom: 2rem; padding-top: 1rem; border-top: 1px solid var(--border); }
  .section-title { font-family: var(--mono); font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-2); margin-bottom: 0.8rem; }
  .active { color: var(--green); }
  .actions-cell .tbtn { margin-right: 0.3rem; }
  .tbtn-warn { color: var(--amber); border-color: rgba(160, 120, 48, 0.3); }
  .tbtn-warn:hover { color: var(--amber); border-color: rgba(160, 120, 48, 0.6); background: rgba(160, 120, 48, 0.08); }
  .tbtn-danger { color: var(--red); border-color: rgba(192, 64, 64, 0.3); }
  .tbtn-danger:hover { color: var(--red); border-color: rgba(192, 64, 64, 0.6); background: rgba(192, 64, 64, 0.08); }
  .row-selected { background: rgba(255,255,255,0.05) !important; }
  .bulk-bar { display: flex; align-items: center; gap: 0.4rem; padding: 0.4rem 0.75rem; background: rgba(251,191,36,0.06); border: 1px solid rgba(251,191,36,0.2); border-radius: 4px; margin-bottom: 0.5rem; }
  .bulk-count { font-family: var(--mono); font-size: 0.68rem; font-weight: 600; color: #fbbf24; margin-right: 0.25rem; }
  .mono { font-variant-numeric: tabular-nums; }
  .builds-pagination { display: flex; align-items: center; gap: 0.6rem; padding: 0.5rem 0 0.25rem; }
  .page-info { font-size: 0.72rem; color: var(--muted, #888); }
  .tbtn-xs { font-size: 0.65rem; padding: 0.1rem 0.4rem; }
  .mini-table-wrap { overflow-x: auto; }
  .mini-table { width: 100%; border-collapse: collapse; font-family: var(--mono); font-size: 0.68rem; }
  .mini-table th { text-align: left; font-size: 0.55rem; font-weight: 700; letter-spacing: 0.08em; color: var(--text-3); padding: 0.3rem 0.5rem; border-bottom: 1px solid var(--border); }
  .mini-table td { padding: 0.3rem 0.5rem; border-bottom: 1px solid rgba(255,255,255,0.04); color: var(--text-2); }
  .lh-suspicious .mono { color: #f0a000; font-weight: 600; }
  .port-remove { background: none; border: none; color: #ef4444; cursor: pointer; font-size: 14px; padding: 0; line-height: 1; }
  .empty-msg { font-family: var(--mono); font-size: 0.7rem; color: var(--text-3); }
  .activity-header { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; flex-wrap: wrap; }
  .activity-header .section-title { margin: 0; }
  .map-wrap { position: relative; border-radius: 4px; overflow: hidden; border: 1px solid rgba(255,255,255,0.08); background: #0d1117; height: 340px; }
  .gl-basemap { position: absolute; inset: 0; }
  .session-map { position: absolute; inset: 0; width: 100%; height: 100%; }
  :global(.session-map .leaflet-container),
  :global(.session-map.leaflet-container) { background: transparent !important; }
  .map-empty { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; color: rgba(255,255,255,0.2); font-size: 13px; pointer-events: none; z-index: 1000; }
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
  .map-os-filter { background: #141414 !important; border: 1px solid rgba(255,255,255,0.12) !important; border-radius: 3px !important; color: #aaa !important; font-size: 11px !important; padding: 2px 6px !important; outline: none !important; cursor: pointer !important; margin-left: auto !important; }
  .map-login-filters { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-top: 6px; padding: 6px 0; border-top: 1px solid rgba(255,255,255,0.06); }
  .map-filter-label { font-family: var(--mono); font-size: 0.6rem; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); white-space: nowrap; }
  .map-filter-sep { color: var(--text-3); font-size: 0.8rem; }
  .map-filter-active { font-family: var(--mono); font-size: 0.65rem; color: var(--accent); padding: 2px 6px; border: 1px solid rgba(74,222,128,0.4); border-radius: 3px; }
  .build-filters { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; align-items: center; }
  .build-filter-input { background: transparent !important; border: 1px solid var(--border) !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 11px !important; padding: 4px 8px !important; min-width: 160px !important; flex: 1 !important; }
  .build-filter-input::placeholder { color: rgba(255,255,255,0.25) !important; }
  .build-filter-select { background: transparent !important; border: 1px solid var(--border) !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 10px !important; padding: 4px 6px !important; }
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
  .gate-actions { display: flex; gap: 4px; }
  .gate-btn { padding: 2px 6px; border-radius: 2px; font-size: 10px; font-weight: 600; font-family: inherit; cursor: pointer; border: 1px solid; text-transform: uppercase; background: none; transition: background 0.15s; }
  .gate-kill { color: #fbbf24; border-color: rgba(251,191,36,0.3); }
  .gate-kill:hover { background: rgba(251,191,36,0.12); }
  .gate-revoke { color: #ef4444; border-color: rgba(239,68,68,0.3); }
  .gate-revoke:hover { background: rgba(239,68,68,0.12); }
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
  .tbtn-sm { font-size: 9px; padding: 2px 6px; }
  .tbtn-warn { border-color: #fbbf24; color: #fbbf24; }
  .tbtn-warn:hover { background: rgba(251,191,36,0.1); }
  .tag-chip { display: inline-flex; align-items: center; gap: 3px; font-family: var(--mono); font-size: 0.65rem; font-weight: 600; padding: 2px 6px; border-radius: 3px; background: rgba(168,85,247,0.12); color: #c084fc; border: 1px solid rgba(168,85,247,0.25); }
  .ar-disabled .tbtn { opacity: 1; }
  .filter-select, .filter-input { background: var(--bg-2) !important; border: 1px solid var(--border) !important; border-radius: 4px !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 0.75rem !important; padding: 4px 8px !important; outline: none !important; }
  .filter-select:focus, .filter-input:focus { border-color: var(--accent) !important; }
  .filter-input::placeholder { color: var(--text-3) !important; }
  .filter-select option { background: #0a0e14; color: var(--text); }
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
  .tbtn-danger { color: var(--red, #ef4444) !important; }
  .tbtn-danger:not(:disabled):hover { background: rgba(239,68,68,0.12) !important; }
  .campaign-stats-grid { display: flex; gap: 1rem; flex-wrap: wrap; margin-bottom: 0.75rem; }
  .csg-item { display: flex; flex-direction: column; align-items: center; background: var(--bg-2); border: 1px solid var(--border); border-radius: 6px; padding: 0.45rem 0.9rem; min-width: 80px; }
  .csg-val { font-family: var(--mono); font-size: 1rem; font-weight: 700; color: var(--accent); }
  .csg-label { font-family: var(--mono); font-size: 0.58rem; color: var(--text-3); letter-spacing: 0.08em; margin-top: 2px; }
  .build-row-expanded td { background: var(--accent-dim) !important; }
  .build-expand-row td { padding: 0; border-bottom: 1px solid var(--border); }
  .build-expand { padding: 0.75rem 1rem; background: var(--bg-2); }
  .build-expand-grid { display: flex; flex-wrap: wrap; gap: 0.5rem 2rem; }
  .be-item { display: flex; flex-direction: column; gap: 2px; min-width: 160px; }
  .be-label { font-family: var(--mono); font-size: 0.6rem; font-weight: 700; color: var(--text-3); letter-spacing: 0.08em; text-transform: uppercase; }
  .be-val { font-size: 0.72rem; color: var(--text); word-break: break-all; }
  .bp-tab-nav { display: flex; gap: 2px; padding: 0 0 1rem 0; border-bottom: 1px solid var(--border); margin-bottom: 0.5rem; }
  .bp-tab-btn { font-family: var(--mono); font-size: 0.68rem; font-weight: 600; letter-spacing: 0.07em; padding: 0.3rem 0.9rem; border: 1px solid var(--border); border-radius: 4px; background: transparent; color: var(--text-2); cursor: pointer; transition: color 0.1s, background 0.1s, border-color 0.1s; }
  .bp-tab-btn:hover { color: var(--text); border-color: var(--text-3); background: var(--bg-2); }
  .bp-tab-btn.active { color: var(--accent); border-color: var(--accent); background: var(--accent-dim); }
  .tbtn-sm { font-size: 0.65rem; padding: 3px 7px; }
</style>
