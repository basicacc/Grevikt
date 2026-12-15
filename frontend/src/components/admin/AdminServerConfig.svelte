<script>
  import { api } from '../../lib/api.js'
  import { apiJson } from '../../lib/api.js'
  import { whLogColor } from '../../lib/admin/format.js'

  export let ALL_ARCH
  export let ALL_FORMATS
  export let ALL_MODULES
  export let ALL_OS
  export let ALL_TRANSPORTS
  export let AR_OPERATORS
  export let FEATURE_FLAGS
  export let OBFUSC_KEYS
  export let WEBHOOK_EVENTS
  export let actionMsg
  export let addGroupMember
  export let alertRules
  export let alertRulesLoading
  export let allAnnouncements
  export let allInvites
  export let annMessage
  export let annType
  export let announcementsLoading
  export let applyTemplate
  export let arConditionEnabled
  export let arEventType
  export let arField
  export let arName
  export let arOperator
  export let arTestResults
  export let arValue
  export let arWebhookId
  export let askConfirm
  export let bulkInvitesAction
  export let canAdmin
  export let copyInviteUrl
  export let createAlertRule
  export let createAnnouncement
  export let createGroup
  export let createInvite
  export let createIpRule
  export let createWebhook
  export let cycleModState
  export let cycleObf
  export let deleteAlertRule
  export let deleteGroup
  export let deleteInvite
  export let deleteIpRule
  export let deleteWebhook
  export let disableMaintenance
  export let dismissAnnouncement
  export let emailAnnouncement
  export let fmtDateFull
  export let groups
  export let groupsLoading
  export let grpAddUserId
  export let grpDesc
  export let grpEditId
  export let grpExpandedId
  export let grpName
  export let initPermEdit
  export let invCode
  export let invExpiresDays
  export let invMaxUses
  export let invRole
  export let invTemplate
  export let invTier
  export let invitesBulkRunning
  export let invitesLoading
  export let invitesSelected
  export let ipRuleNote
  export let ipRulePattern
  export let ipRuleScope
  export let ipRuleType
  export let ipRuleUserId
  export let ipRules
  export let ipRulesLoading
  export let loadAlertRules
  export let loadAnnouncements
  export let loadGroups
  export let loadInvites
  export let loadIpRules
  export let loadServerConfig
  export let loadWebhookLog
  export let loadWebhooks
  export let loading
  export let maintModalOpen
  export let maintNewMsg
  export let maintSaving
  export let modState
  export let obfState
  export let permDirty
  export let permEdit
  export let permMsg
  export let permSaving
  export let permVer
  export let portInput
  export let pwPolicy
  export let pwPolicyLoading
  export let removeGroupMember
  export let resetGrpPerm
  export let revoke
  export let revokeInvite
  export let saveMaintenanceMsg
  export let savePerm
  export let savePwPolicy
  export let saveServerConfig
  export let sendSmtpTest
  export let serverConfig
  export let serverConfigLoading
  export let setPermVal
  export let smtpTestMsg
  export let smtpTestTo
  export let smtpTesting
  export let testAlertRule
  export let testWebhook
  export let toggleAlertRule
  export let toggleList
  export let toggleWebhook
  export let toggleWhLog
  export let users
  export let webhooks
  export let webhooksLoading
  export let whDiscordUrl
  export let whEvents
  export let whHttpHeaders
  export let whHttpSecret
  export let whHttpUrl
  export let whLogs
  export let whLogsOpen
  export let whTgChatId
  export let whTgToken
  export let whType
</script>



  <!-- Announcements -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">ANNOUNCEMENTS ({allAnnouncements.filter(a => a.active).length} active)</h3>
      <button class="tbtn" on:click={loadAnnouncements}>REFRESH</button>
    </div>
    <div class="ann-create">
      <textarea class="ann-textarea" bind:value={annMessage} placeholder="Announcement message..." rows="2"></textarea>
      <div class="ann-create-row">
        <select class="ann-type-select" bind:value={annType}>
          <option value="info">INFO</option>
          <option value="warning">WARNING</option>
          <option value="critical">CRITICAL</option>
        </select>
        <button class="tbtn" on:click={createAnnouncement} disabled={!annMessage.trim()}>BROADCAST</button>
      </div>
    </div>
    {#if announcementsLoading}
      <p class="empty-msg">Loading...</p>
    {:else if allAnnouncements.length === 0}
      <p class="empty-msg">No announcements</p>
    {:else}
      <div class="ann-list">
        {#each allAnnouncements as ann}
          <div class="ann-item" class:ann-item-inactive={!ann.active}>
            <span class="ann-badge ann-badge-{ann.ann_type}">{ann.ann_type.toUpperCase()}</span>
            <span class="ann-item-msg">{ann.message}</span>
            <span class="ann-item-time">{new Date(ann.created_at * 1000).toLocaleString()}</span>
            <button class="tbtn tbtn-sm" on:click={() => emailAnnouncement(ann.id)} title="Email to all users with verified addresses">EMAIL ALL</button>
            {#if ann.active}
              <button class="tbtn tbtn-sm tbtn-danger" on:click={() => dismissAnnouncement(ann.id)}>DISMISS</button>
            {:else}
              <span class="ann-item-dismissed">DISMISSED</span>
            {/if}
          </div>
        {/each}
      </div>
    {/if}
  </div>

  <!-- Invites -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">INVITES ({allInvites.filter(i => i.active).length} active)</h3>
      <button class="tbtn" on:click={loadInvites}>REFRESH</button>
    </div>
    <div class="inv-create">
      <div class="inv-create-row">
        <div class="inv-field">
          <span class="bulk-label">CODE (optional)</span>
          <input type="text" class="bulk-input" bind:value={invCode} placeholder="auto-generated" />
        </div>
        <div class="inv-field">
          <span class="bulk-label">TIER</span>
          <select class="bulk-select" bind:value={invTier}>
            <option value="basic">Basic</option>
            <option value="pro">Pro</option>
            <option value="elite">Elite</option>
          </select>
        </div>
        <div class="inv-field">
          <span class="bulk-label">TEMPLATE</span>
          <select class="bulk-select" bind:value={invTemplate}>
            <option value="">None</option>
            <option value="windows_only">Windows Only</option>
            <option value="linux_only">Linux Only</option>
            <option value="android_only">Android Only</option>
            <option value="windows_linux">Win + Linux</option>
            <option value="windows_android">Win + Android</option>
            <option value="linux_android">Linux + Android</option>
            <option value="all_platforms">All Platforms</option>
          </select>
        </div>
        <div class="inv-field">
          <span class="bulk-label">ROLE</span>
          <select class="bulk-select" bind:value={invRole}>
            <option value="user">user</option>
            <option value="support">support</option>
            <option value="operator">operator</option>
          </select>
        </div>
        <div class="inv-field">
          <span class="bulk-label">MAX USES</span>
          <input type="number" class="bulk-input" bind:value={invMaxUses} min="1" style="width:60px" />
        </div>
        <div class="inv-field">
          <span class="bulk-label">EXPIRES (days)</span>
          <input type="number" class="bulk-input" bind:value={invExpiresDays} placeholder="never" style="width:70px" />
        </div>
        <button class="tbtn" on:click={createInvite}>CREATE</button>
      </div>
    </div>
    {#if invitesLoading}
      <p class="empty-msg">Loading...</p>
    {:else if allInvites.length === 0}
      <p class="empty-msg">No invites</p>
    {:else}
      {#if invitesSelected.size > 0}
      <div class="bulk-bar">
        <span class="bulk-count">{invitesSelected.size} selected</span>
        <button class="tbtn tbtn-sm tbtn-warn" on:click={() => bulkInvitesAction('revoke')} disabled={invitesBulkRunning}>REVOKE</button>
        <button class="tbtn tbtn-sm tbtn-danger" on:click={async () => { if(await askConfirm({ title: 'Delete Invites', message: `Delete ${invitesSelected.size} invite(s)?`, danger: true, confirmLabel: 'DELETE' })) bulkInvitesAction('delete') }} disabled={invitesBulkRunning}>DELETE</button>
        <button class="tbtn tbtn-sm" on:click={() => invitesSelected = new Set()}>CLEAR</button>
      </div>
      {/if}
      <div class="inv-list">
        {#each allInvites as inv}
          <div class="inv-item" class:inv-item-inactive={!inv.active} class:row-selected={invitesSelected.has(inv.id)}>
            <input type="checkbox" checked={invitesSelected.has(inv.id)} on:change={(e) => { if(e.target.checked) invitesSelected.add(inv.id); else invitesSelected.delete(inv.id); invitesSelected = invitesSelected }} />
            <span class="inv-code">{inv.code}</span>
            <span class="inv-tier">{inv.tier}</span>
            {#if inv.template}
              <span class="inv-tier inv-tpl-badge">{inv.template.replace(/_/g, ' ')}</span>
            {/if}
            {#if inv.role !== 'user'}
              <span class="inv-role-badge">{inv.role}</span>
            {/if}
            <span class="inv-uses">{inv.uses}/{inv.max_uses}</span>
            <span class="inv-date">{new Date(inv.created_at * 1000).toLocaleDateString()}</span>
            {#if inv.expires_at}
              <span class="inv-expires" class:inv-expired={inv.expires_at < Date.now()/1000}>
                exp {new Date(inv.expires_at * 1000).toLocaleDateString()}
              </span>
            {/if}
            {#if inv.active}
              <button class="tbtn tbtn-sm" on:click={() => copyInviteUrl(inv.code)}>COPY URL</button>
              <button class="tbtn tbtn-sm tbtn-danger" on:click={() => revokeInvite(inv.id)}>REVOKE</button>
            {:else}
              <span class="inv-revoked">REVOKED</span>
            {/if}
            <button class="tbtn tbtn-sm tbtn-danger" on:click={() => deleteInvite(inv.id)}>DELETE</button>
          </div>
        {/each}
      </div>
    {/if}
  </div>

  <!-- Webhooks -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">WEBHOOKS ({webhooks.filter(w => w.enabled).length} active)</h3>
      <button class="tbtn" on:click={loadWebhooks}>REFRESH</button>
    </div>
    <div class="wh-create">
      <div class="wh-create-row">
        <div class="inv-field">
          <span class="bulk-label">TYPE</span>
          <select class="bulk-select" bind:value={whType}>
            <option value="webhook_discord">Discord</option>
            <option value="webhook_telegram">Telegram</option>
            <option value="webhook_http">HTTP</option>
          </select>
        </div>
        {#if whType === 'webhook_discord'}
          <div class="inv-field" style="flex:1">
            <span class="bulk-label">WEBHOOK URL</span>
            <input type="text" class="bulk-input" bind:value={whDiscordUrl} placeholder="https://discord.com/api/webhooks/..." />
          </div>
        {:else if whType === 'webhook_telegram'}
          <div class="inv-field">
            <span class="bulk-label">BOT TOKEN</span>
            <input type="text" class="bulk-input" bind:value={whTgToken} placeholder="123456:ABC..." />
          </div>
          <div class="inv-field">
            <span class="bulk-label">CHAT ID</span>
            <input type="text" class="bulk-input" bind:value={whTgChatId} placeholder="-1001234..." />
          </div>
        {:else if whType === 'webhook_http'}
          <div class="inv-field" style="flex:1">
            <span class="bulk-label">URL</span>
            <input type="text" class="bulk-input" bind:value={whHttpUrl} placeholder="https://your-server.com/hook" />
          </div>
          <div class="inv-field" style="width:160px">
            <span class="bulk-label">SECRET (optional)</span>
            <input type="text" class="bulk-input" bind:value={whHttpSecret} placeholder="HMAC signing key" />
          </div>
          <div class="inv-field" style="width:180px">
            <span class="bulk-label">HEADERS (JSON, optional)</span>
            <input type="text" class="bulk-input" bind:value={whHttpHeaders} placeholder="&#123;&quot;Authorization&quot;:&quot;Bearer ...&quot;&#125;" />
          </div>
        {/if}
        <button class="tbtn" on:click={createWebhook}>CREATE</button>
      </div>
      <div class="wh-events-row">
        <span class="bulk-label">EVENTS (empty = all)</span>
        <div class="wh-event-checks">
          {#each WEBHOOK_EVENTS as ev}
            <label class="wh-event-label">
              <input type="checkbox" bind:group={whEvents} value={ev} />
              {ev.replace(/_/g, ' ')}
            </label>
          {/each}
        </div>
      </div>
    </div>
    {#if webhooksLoading}
      <p class="empty-msg">Loading...</p>
    {:else if webhooks.length === 0}
      <p class="empty-msg">No webhooks configured</p>
    {:else}
      <div class="wh-list">
        {#each webhooks as wh}
          <div class="wh-item" class:wh-disabled={!wh.enabled}>
            <span class="wh-type-badge"
              class:wh-discord={wh.alert_type === 'webhook_discord'}
              class:wh-telegram={wh.alert_type === 'webhook_telegram'}
              class:wh-http={wh.alert_type === 'webhook_http'}>
              {wh.alert_type === 'webhook_discord' ? 'DISCORD' : wh.alert_type === 'webhook_telegram' ? 'TELEGRAM' : 'HTTP'}
            </span>
            <span class="wh-target">
              {#if wh.alert_type === 'webhook_discord'}
                {(wh.config?.url || '').substring(0, 50)}…
              {:else if wh.alert_type === 'webhook_telegram'}
                chat: {wh.config?.chat_id || '—'}
              {:else}
                {(wh.config?.url || '').substring(0, 55)}{(wh.config?.url || '').length > 55 ? '…' : ''}
                {#if wh.config?.secret}<span class="wh-signed-badge">SIGNED</span>{/if}
              {/if}
            </span>
            {#if wh.config?.events?.length}
              <span class="wh-events-list">{wh.config.events.join(', ')}</span>
            {:else}
              <span class="wh-events-list">all events</span>
            {/if}
            <button class="tbtn tbtn-sm" on:click={() => testWebhook(wh.id)}>TEST</button>
            <button class="tbtn tbtn-sm" on:click={() => toggleWhLog(wh.id)}
              class:tbtn-accent={whLogsOpen.has(wh.id)}>LOG</button>
            <button class="tbtn tbtn-sm" on:click={() => toggleWebhook(wh.id, !wh.enabled)}>
              {wh.enabled ? 'DISABLE' : 'ENABLE'}
            </button>
            <button class="tbtn tbtn-sm tbtn-danger" on:click={() => deleteWebhook(wh.id)}>DELETE</button>
          </div>
          {#if whLogsOpen.has(wh.id)}
            <div class="wh-log-panel">
              <div class="wh-log-header">
                <span class="wh-log-title">DELIVERY LOG</span>
                <button class="tbtn tbtn-sm" on:click={() => loadWebhookLog(wh.id)}>REFRESH</button>
              </div>
              {#if !whLogs[wh.id]}
                <p class="empty-msg">Loading…</p>
              {:else if whLogs[wh.id].length === 0}
                <p class="empty-msg">No deliveries recorded yet</p>
              {:else}
                <table class="wh-log-table">
                  <thead><tr>
                    <th>TIMESTAMP</th><th>EVENT</th><th>STATUS</th><th>LATENCY</th><th>ERROR</th>
                  </tr></thead>
                  <tbody>
                    {#each whLogs[wh.id] as entry}
                      <tr>
                        <td class="wh-log-ts">{new Date(entry.ts * 1000).toLocaleString()}</td>
                        <td class="wh-log-event">{entry.event_type}</td>
                        <td class="wh-log-status" style="color:{whLogColor(entry)}">
                          {entry.status_code ?? '—'}
                        </td>
                        <td class="wh-log-ms">{entry.response_ms}ms</td>
                        <td class="wh-log-err">{entry.error || ''}</td>
                      </tr>
                    {/each}
                  </tbody>
                </table>
              {/if}
            </div>
          {/if}
        {/each}
      </div>
    {/if}
  </div>

  <!-- Alert Rules -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">ALERT RULES ({alertRules.filter(r => r.enabled).length} active)</h3>
      <button class="tbtn" on:click={loadAlertRules}>REFRESH</button>
    </div>

    <!-- Create form -->
    {#if canAdmin}
    <div class="ar-create">
      <div class="ar-create-row">
        <div class="inv-field">
          <span class="bulk-label">NAME</span>
          <input type="text" class="bulk-input" bind:value={arName} placeholder="Rule name" style="width:160px" />
        </div>
        <div class="inv-field">
          <span class="bulk-label">EVENT TYPE</span>
          <select class="bulk-select" bind:value={arEventType}>
            <option value="">— select —</option>
            {#each WEBHOOK_EVENTS as ev}
              <option value={ev}>{ev}</option>
            {/each}
          </select>
        </div>
        <div class="inv-field">
          <span class="bulk-label">WEBHOOK</span>
          <select class="bulk-select" bind:value={arWebhookId}>
            <option value="">All (notify default)</option>
            {#each webhooks.filter(w => w.enabled) as wh}
              <option value={wh.id}>{wh.name || wh.type || wh.id.substring(0,8)}</option>
            {/each}
          </select>
        </div>
      </div>
      <div class="ar-create-row">
        <label class="chk ar-cond-toggle">
          <input type="checkbox" bind:checked={arConditionEnabled} />
          <span class="bulk-label">ADD CONDITION</span>
        </label>
        {#if arConditionEnabled}
          <div class="inv-field">
            <span class="bulk-label">FIELD</span>
            <input type="text" class="bulk-input" bind:value={arField} placeholder="e.g. ip, username" style="width:130px" />
          </div>
          <div class="inv-field">
            <span class="bulk-label">OP</span>
            <select class="bulk-select" bind:value={arOperator}>
              {#each AR_OPERATORS as op}
                <option value={op.v}>{op.l}</option>
              {/each}
            </select>
          </div>
          <div class="inv-field">
            <span class="bulk-label">VALUE</span>
            <input type="text" class="bulk-input" bind:value={arValue} placeholder="match value" style="width:130px" />
          </div>
        {/if}
        <button class="tbtn" on:click={createAlertRule} disabled={!arName.trim() || !arEventType}>
          CREATE RULE
        </button>
      </div>
    </div>
    {/if}

    <!-- Rules list -->
    {#if alertRulesLoading}
      <p class="empty-msg">Loading…</p>
    {:else if alertRules.length === 0}
      <p class="empty-msg">No alert rules. Create one above to fire webhooks on audit events.</p>
    {:else}
      <div class="ar-table-wrap">
        <table class="mini-table">
          <thead>
            <tr>
              <th>NAME</th><th>EVENT</th><th>CONDITION</th><th>WEBHOOK</th>
              <th>LAST FIRED</th><th>ENABLED</th><th></th>
            </tr>
          </thead>
          <tbody>
            {#each alertRules as rule}
              <tr class:ar-disabled={!rule.enabled}>
                <td class="mono ar-name">{rule.name}</td>
                <td><span class="ar-event-chip">{rule.event_type}</span></td>
                <td class="ar-cond-cell">
                  {#if rule.field}
                    <span class="ar-cond">{rule.field} {rule.operator} <em>{rule.value}</em></span>
                  {:else}
                    <span class="ar-cond-any">any</span>
                  {/if}
                </td>
                <td class="ar-wh-cell">
                  {#if rule.webhook_id}
                    {@const wh = webhooks.find(w => w.id === rule.webhook_id)}
                    <span class="ar-wh">{wh?.name || wh?.type || rule.webhook_id.substring(0,8)}</span>
                  {:else}
                    <span class="ar-cond-any">default</span>
                  {/if}
                </td>
                <td class="date-cell">{rule.last_triggered ? fmtDateFull(rule.last_triggered) : '—'}</td>
                <td>
                  <button class="tbtn tbtn-sm" class:tbtn-warn={!rule.enabled}
                    on:click={() => toggleAlertRule(rule)}>
                    {rule.enabled ? 'ON' : 'OFF'}
                  </button>
                </td>
                <td class="ar-actions">
                  <button class="tbtn tbtn-sm" on:click={() => testAlertRule(rule.id)}
                    title="Fire rule against last matching audit event">TEST</button>
                  {#if canAdmin}
                    <button class="tbtn tbtn-sm tbtn-danger" on:click={() => deleteAlertRule(rule.id)}>×</button>
                  {/if}
                </td>
              </tr>
              {#if arTestResults[rule.id]}
                <tr class="ar-test-row">
                  <td colspan="7" class="ar-test-result">{arTestResults[rule.id]}</td>
                </tr>
              {/if}
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>

  <!-- IP Rules -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">IP RULES ({ipRules.length})</h3>
      <button class="tbtn" on:click={loadIpRules}>REFRESH</button>
    </div>
    <div class="ipr-create">
      <div class="ipr-create-row">
        <div class="inv-field">
          <span class="bulk-label">TYPE</span>
          <select class="bulk-select" bind:value={ipRuleType}>
            <option value="block">BLOCK</option>
            <option value="allow">ALLOW</option>
          </select>
        </div>
        <div class="inv-field">
          <span class="bulk-label">SCOPE</span>
          <select class="bulk-select" bind:value={ipRuleScope}>
            <option value="global">Global</option>
            <option value="user">User</option>
          </select>
        </div>
        {#if ipRuleScope === 'user'}
          <div class="inv-field">
            <span class="bulk-label">USER</span>
            <select class="bulk-select" bind:value={ipRuleUserId}>
              <option value="">— select —</option>
              {#each users as u}
                <option value={u.id}>{u.username}</option>
              {/each}
            </select>
          </div>
        {/if}
        <div class="inv-field" style="flex:1">
          <span class="bulk-label">IP / CIDR</span>
          <input type="text" class="bulk-input" bind:value={ipRulePattern} placeholder="192.168.1.0/24 or 10.0.0.5" />
        </div>
        <div class="inv-field">
          <span class="bulk-label">NOTE</span>
          <input type="text" class="bulk-input" bind:value={ipRuleNote} placeholder="optional" />
        </div>
        <button class="tbtn" on:click={createIpRule}>ADD</button>
      </div>
    </div>
    {#if ipRulesLoading}
      <p class="empty-msg">Loading...</p>
    {:else if ipRules.length === 0}
      <p class="empty-msg">No IP rules — all IPs allowed</p>
    {:else}
      <div class="ipr-list">
        {#each ipRules as r}
          <div class="ipr-item">
            <span class="ipr-type" class:ipr-block={r.rule_type === 'block'} class:ipr-allow={r.rule_type === 'allow'}>
              {r.rule_type.toUpperCase()}
            </span>
            <span class="ipr-scope">{r.scope}</span>
            <code class="ipr-pattern">{r.ip_pattern}</code>
            {#if r.username}
              <span class="ipr-user">{r.username}</span>
            {/if}
            {#if r.note}
              <span class="ipr-note">{r.note}</span>
            {/if}
            <span class="ipr-date">{new Date(r.created_at * 1000).toLocaleDateString()}</span>
            <button class="tbtn tbtn-sm tbtn-danger" on:click={() => deleteIpRule(r.id)}>DELETE</button>
          </div>
        {/each}
      </div>
    {/if}
  </div>

  <!-- User Groups -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">GROUPS ({groups.length})</h3>
      <button class="tbtn" on:click={loadGroups}>REFRESH</button>
    </div>
    <div class="grp-create">
      <div class="ipr-create-row">
        <div class="inv-field" style="flex:1">
          <span class="bulk-label">NAME</span>
          <input type="text" class="bulk-input" bind:value={grpName} placeholder="group name" />
        </div>
        <div class="inv-field" style="flex:1">
          <span class="bulk-label">DESCRIPTION</span>
          <input type="text" class="bulk-input" bind:value={grpDesc} placeholder="optional" />
        </div>
        <button class="tbtn" on:click={createGroup}>CREATE</button>
      </div>
    </div>
    {#if groupsLoading}
      <p class="empty-msg">Loading...</p>
    {:else if groups.length === 0}
      <p class="empty-msg">No groups</p>
    {:else}
      <div class="grp-list">
        {#each groups as g}
          <div class="grp-item">
            <div class="grp-header" on:click={() => { const collapsing = grpExpandedId === g.id; grpExpandedId = collapsing ? null : g.id; grpEditId = null; permEdit = null; permMsg = '' }}>
              <span class="grp-name">{g.name}</span>
              {#if g.description}
                <span class="grp-desc">{g.description}</span>
              {/if}
              <span class="grp-member-count">{g.members.length} member{g.members.length !== 1 ? 's' : ''}</span>
              {#if Object.keys(g.permissions || {}).length > 0}
                <span class="grp-has-perms">HAS PERMS</span>
              {/if}
              <button class="tbtn tbtn-sm tbtn-danger" on:click|stopPropagation={() => deleteGroup(g.id)}>DELETE</button>
            </div>
            {#if grpExpandedId === g.id}
              <div class="grp-detail">
                <div class="grp-members">
                  <span class="bulk-label">MEMBERS</span>
                  <div class="grp-member-list">
                    {#each g.members as m}
                      <span class="grp-member-chip">
                        {m.username}
                        <button class="grp-member-rm" on:click={() => removeGroupMember(g.id, m.user_id)}>x</button>
                      </span>
                    {/each}
                    {#if g.members.length === 0}
                      <span class="empty-msg" style="font-size:11px">No members</span>
                    {/if}
                  </div>
                  <div class="grp-add-member">
                    <select class="bulk-select" bind:value={grpAddUserId}>
                      <option value="">— add user —</option>
                      {#each users.filter(u => !g.members.find(m => m.user_id === u.id)) as u}
                        <option value={u.id}>{u.username}</option>
                      {/each}
                    </select>
                    <button class="tbtn tbtn-sm" on:click={() => addGroupMember(g.id)} disabled={!grpAddUserId}>ADD</button>
                  </div>
                </div>

                <!-- Group permission editor -->
                <div class="grp-perm-toggle">
                  <button class="tbtn tbtn-sm" on:click={() => {
                    if (grpEditId === g.id) { grpEditId = null; permEdit = null; permMsg = '' }
                    else { initPermEdit(g); grpEditId = g.id; permMsg = '' }
                  }}>
                    {grpEditId === g.id ? 'HIDE PERMISSIONS' : 'EDIT PERMISSIONS'}
                  </button>
                </div>
                {#if grpEditId === g.id && permEdit}
                  <div class="detail-section perm-editor">
                    <div class="perm-header">
                      <h4 class="ds-title">GROUP PERMISSIONS</h4>
                      {#if Object.keys(g.permissions || {}).length > 0}
                        <span class="perm-badge-custom">CUSTOM</span>
                      {:else}
                        <span class="perm-badge-tier">NO OVERRIDE</span>
                      {/if}
                    </div>

                    {#if permMsg}
                      <div class="perm-msg" class:perm-msg-ok={permMsg === 'Saved' || permMsg.startsWith('Cleared')}>{permMsg}</div>
                    {/if}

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

                    <div class="perm-group">
                      <h5 class="pg-title">BLOCKED COMMANDS</h5>
                      <p class="pg-hint">Comma-separated list of commands group members cannot run</p>
                      <input type="text" class="full-input" value={(permEdit.blocked_commands || []).join(', ')}
                             on:input={(e) => setPermVal('blocked_commands', e.target.value.split(',').map(s => s.trim()).filter(Boolean))}
                             placeholder="e.g. rdp, vnc, wiper" />
                    </div>

                    <div class="perm-footer">
                      <button class="tbtn tbtn-primary" on:click={savePerm} disabled={permSaving || !permDirty}>
                        {permSaving ? 'SAVING...' : 'SAVE PERMISSIONS'}
                      </button>
                      <button class="tbtn" on:click={resetGrpPerm} disabled={permSaving}>CLEAR GROUP PERMS</button>
                    </div>
                  </div>
                {/if}
              </div>
            {/if}
          </div>
        {/each}
      </div>
    {/if}
  </div>

  <!-- Password Policy -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">PASSWORD POLICY</h3>
    </div>
    {#if pwPolicyLoading}
      <div class="loading">Loading…</div>
    {:else}
      <div class="webhook-form">
        <div class="form-row">
          <label>Min length</label>
          <input type="number" min="4" max="128" bind:value={pwPolicy.min_length} class="input-small" />
        </div>
        <div class="form-row">
          <label><input type="checkbox" bind:checked={pwPolicy.require_uppercase} /> Require uppercase</label>
        </div>
        <div class="form-row">
          <label><input type="checkbox" bind:checked={pwPolicy.require_lowercase} /> Require lowercase</label>
        </div>
        <div class="form-row">
          <label><input type="checkbox" bind:checked={pwPolicy.require_digit} /> Require digit</label>
        </div>
        <div class="form-row">
          <label><input type="checkbox" bind:checked={pwPolicy.require_special} /> Require special character</label>
        </div>
        <div class="form-row">
          <label>Max password age (days, 0 = never expires)</label>
          <input type="number" min="0" max="3650" bind:value={pwPolicy.max_age_days} class="input-small" />
        </div>
        <div class="form-row">
          <label>Reuse prevention (last N passwords, 0 = disabled)</label>
          <input type="number" min="0" max="50" bind:value={pwPolicy.reuse_prevention} class="input-small" />
        </div>
        <div class="form-row">
          <label><input type="checkbox" bind:checked={pwPolicy.force_change_on_create} /> Force password change on first login</label>
        </div>
        <button class="btn btn-accent" on:click={savePwPolicy}>SAVE POLICY</button>
      </div>
    {/if}
  </div>

  <!-- Server Configuration -->
  <div class="section">
    <div class="activity-header">
      <h3 class="section-title">SERVER CONFIGURATION</h3>
    </div>
    {#if serverConfigLoading}
      <div class="loading">Loading…</div>
    {:else}
      <div class="webhook-form">
        <div class="form-row">
          <label>Server domain</label>
          <input type="text" bind:value={serverConfig.server_domain} placeholder="c2.example.com" />
        </div>
        <div class="form-row">
          <label>Decoy URL (redirect on invalid request)</label>
          <input type="text" bind:value={serverConfig.decoy_url} placeholder="https://www.google.com" />
        </div>
        <div class="form-row">
          <label>Access token expiry (minutes)</label>
          <input type="number" min="1" max="1440" bind:value={serverConfig.access_token_expire_min} class="input-small" />
        </div>
        <div class="form-row">
          <label>Refresh token expiry (days)</label>
          <input type="number" min="1" max="365" bind:value={serverConfig.refresh_token_expire_days} class="input-small" />
        </div>
        <div class="form-row">
          <label>Max upload size (MB)</label>
          <input type="number" min="1" max="10000" bind:value={serverConfig.max_upload_mb} class="input-small" />
        </div>
        <div class="form-row">
          <label>Database path <span style="opacity:0.5;font-size:0.85em">(set <code>DATABASE_PATH</code> in .env + restart to change)</span></label>
          <input type="text" value={serverConfig._db_path || ''} readonly style="opacity:0.6;cursor:default" />
        </div>
        <div class="form-row">
          <label>Build output directory (leave blank for default <code>output/</code>)</label>
          <input type="text" bind:value={serverConfig.output_dir} placeholder="/run/media/user/Drive/builds" />
        </div>
        <div class="form-row">
          <label>Exfil storage directory (leave blank for default <code>exfil/</code>)</label>
          <input type="text" bind:value={serverConfig.exfil_dir} placeholder="/run/media/user/Drive/exfil" />
        </div>
        <div class="form-row">
          <label>Payload storage directory (leave blank for default <code>payloads/</code>)</label>
          <input type="text" bind:value={serverConfig.payload_dir} placeholder="/run/media/user/Drive/payloads" />
        </div>
        <div class="form-row">
          <label>DNS default port</label>
          <input type="number" min="1" max="65535" bind:value={serverConfig.dns_default_port} class="input-small" />
        </div>
        <div class="form-row">
          <label>SMB default port</label>
          <input type="number" min="1" max="65535" bind:value={serverConfig.smb_default_port} class="input-small" />
        </div>
        <div class="form-row">
          <label>HTTP listener port</label>
          <input type="number" min="1" max="65535" bind:value={serverConfig.http_listener_port} class="input-small" />
        </div>
        <!-- Email / SMTP -->
        <div class="form-row">
          <label>SMTP enabled</label>
          <label style="display:flex;align-items:center;gap:6px">
            <input type="checkbox" bind:checked={serverConfig.smtp_enabled} />
            Enable system email (password reset, verification, announcements)
          </label>
        </div>
        {#if serverConfig.smtp_enabled}
        <div class="form-row">
          <label>SMTP host</label>
          <input type="text" bind:value={serverConfig.smtp_host} placeholder="mail.yourdomain.com" />
        </div>
        <div class="form-row">
          <label>SMTP port</label>
          <input type="number" min="1" max="65535" bind:value={serverConfig.smtp_port} class="input-small" />
        </div>
        <div class="form-row">
          <label>Use SSL (port 465)</label>
          <label style="display:flex;align-items:center;gap:6px">
            <input type="checkbox" bind:checked={serverConfig.smtp_use_ssl} />
            SSL/TLS (disable for STARTTLS on port 587)
          </label>
        </div>
        <div class="form-row">
          <label>SMTP username (leave blank for local relay)</label>
          <input type="text" bind:value={serverConfig.smtp_user} placeholder="noreply@yourdomain.com" />
        </div>
        <div class="form-row">
          <label>SMTP password</label>
          <input type="password" bind:value={serverConfig.smtp_pass} placeholder="leave blank to keep existing" autocomplete="new-password" />
        </div>
        <div class="form-row">
          <label>From address</label>
          <input type="text" bind:value={serverConfig.smtp_from} placeholder="Grevikt &lt;noreply@yourdomain.com&gt;" />
        </div>
        <div class="form-row">
          <label>Test — send to</label>
          <div style="display:flex;gap:6px;align-items:center">
            <input type="email" bind:value={smtpTestTo} placeholder="you@example.com" style="flex:1" />
            <button class="tbtn tbtn-sm" on:click={sendSmtpTest} disabled={smtpTesting}>
              {smtpTesting ? 'SENDING…' : 'SEND TEST'}
            </button>
          </div>
          {#if smtpTestMsg}<p class="empty-msg" style="color:{smtpTestMsg.startsWith('OK') ? 'var(--green)' : 'var(--red)'}">{smtpTestMsg}</p>{/if}
        </div>
        {/if}
        <div class="form-row">
          <label>Require email verification</label>
          <label style="display:flex;align-items:center;gap:6px">
            <input type="checkbox" bind:checked={serverConfig.require_email_verification} />
            Block non-admin users without verified email from API access
          </label>
        </div>

        <!-- Maintenance mode block -->
        <div class="maint-block" class:maint-block-on={serverConfig.maintenance_mode}>
          <div class="maint-header">
            <div class="maint-status">
              <span class="maint-label">MAINTENANCE MODE</span>
              <span class="maint-pill" class:maint-pill-on={serverConfig.maintenance_mode}>
                {serverConfig.maintenance_mode ? 'ON' : 'OFF'}
              </span>
            </div>
            {#if serverConfig.maintenance_mode}
              <button class="tbtn tbtn-sm" on:click={disableMaintenance} disabled={maintSaving}>
                {maintSaving ? 'SAVING…' : 'DISABLE'}
              </button>
            {:else}
              <button class="tbtn tbtn-sm tbtn-danger" on:click={() => { maintNewMsg = ''; maintModalOpen = true }} disabled={maintSaving}>
                ENABLE
              </button>
            {/if}
          </div>
          {#if serverConfig.maintenance_mode}
          <div class="maint-msg-row">
            <span class="bulk-label">MESSAGE SHOWN TO USERS</span>
            <div style="display:flex;gap:6px;align-items:center">
              <input type="text" class="bulk-input" style="flex:1" bind:value={serverConfig.maintenance_message}
                placeholder="Back soon — scheduled maintenance in progress" />
              <button class="tbtn tbtn-sm" on:click={saveMaintenanceMsg} disabled={maintSaving}>SAVE</button>
            </div>
          </div>
          {/if}
          <p class="maint-desc">When ON, non-admin users are blocked with a 503 and the message above. Admin/owner access is unaffected.</p>
        </div>
        <div class="form-row">
          <label>Audit log retention (days, 0 = keep forever)</label>
          <input type="number" min="0" max="3650" bind:value={serverConfig.audit_retention_days} class="input-small" />
        </div>
        <div class="form-row">
          <label><input type="checkbox" bind:checked={serverConfig.audit_archive_before_delete} /> Archive audit entries before deletion</label>
        </div>

        <!-- Exfil archiving -->
        <div class="section-hdr" style="margin-top:1.2rem;margin-bottom:0.6rem">EXFIL ARCHIVING</div>
        <div class="form-row">
          <label>Storage backend</label>
          <select bind:value={serverConfig.archive_storage} style="background:var(--surface);border:1px solid var(--border);color:var(--text);padding:4px 8px;border-radius:4px">
            <option value="local">Local disk (free, no external service)</option>
            <option value="r2">Cloudflare R2</option>
          </select>
        </div>
        {#if serverConfig.archive_storage === 'r2'}
        <div class="form-row">
          <label>Enable R2 archiving</label>
          <label style="display:flex;align-items:center;gap:6px">
            <input type="checkbox" bind:checked={serverConfig.r2_enabled} />
            Auto-archive exfil to R2 when per-user threshold is reached
          </label>
        </div>
        <div class="form-row">
          <label>Account ID</label>
          <input type="text" bind:value={serverConfig.r2_account_id} placeholder="abc123..." />
        </div>
        <div class="form-row">
          <label>Access Key ID</label>
          <input type="text" bind:value={serverConfig.r2_access_key_id} placeholder="R2 access key ID" />
        </div>
        <div class="form-row">
          <label>Secret Access Key</label>
          <input type="password" bind:value={serverConfig.r2_secret_access_key} placeholder="leave blank to keep existing" autocomplete="new-password" />
        </div>
        <div class="form-row">
          <label>Bucket name</label>
          <input type="text" bind:value={serverConfig.r2_bucket} placeholder="grevikt-archives" />
        </div>
        <div class="form-row">
          <label>Link TTL (days)</label>
          <input type="number" min="1" max="90" bind:value={serverConfig.r2_archive_ttl_days} class="input-small" />
        </div>
        {:else}
        <p class="empty-msg" style="margin:0.3rem 0 0">Archives saved to <code>archives/</code> in the Grevikt data directory. Downloaded via admin panel only.</p>
        {/if}

        <!-- Authenticode Code Signing (Windows PE) -->
        <div class="section-hdr" style="margin-top:1.2rem;margin-bottom:0.6rem">AUTHENTICODE CODE SIGNING</div>
        <div class="form-row">
          <label>Enable signing</label>
          <label style="display:flex;align-items:center;gap:6px">
            <input type="checkbox" bind:checked={serverConfig.codesign_enabled} />
            Sign Windows PE builds with Authenticode via osslsigncode
          </label>
        </div>
        {#if serverConfig.codesign_enabled}
        <div class="form-row">
          <label>PFX certificate</label>
          <div style="display:flex;gap:8px;align-items:center;flex:1">
            <input type="file" accept=".pfx,.p12" id="pfx-upload-input" style="display:none"
              on:change={async (e) => {
                const f = e.target.files?.[0]; if (!f) return
                const fd = new FormData(); fd.append('file', f)
                const res = await api('/api/admin/codesign/upload', { method: 'POST', body: fd })
                if (res.ok) { actionMsg = 'PFX uploaded'; await loadServerConfig() }
                else { actionMsg = 'PFX upload failed: ' + (await res.text()).slice(0,80) }
              }} />
            <button class="tbtn" on:click={() => document.getElementById('pfx-upload-input').click()}>UPLOAD .PFX</button>
            {#await apiJson('/api/admin/codesign/status').catch(() => null) then cs}
              {#if cs?.pfx_uploaded}
                <span class="badge badge-ok" style="font-size:0.7rem">CERT LOADED</span>
              {:else}
                <span class="badge badge-dead" style="font-size:0.7rem">NO CERT</span>
              {/if}
              {#if cs?.osslsigncode_available}
                <span class="badge badge-ok" style="font-size:0.7rem">osslsigncode ✓</span>
              {:else}
                <span class="badge badge-dead" style="font-size:0.7rem">osslsigncode missing</span>
              {/if}
            {/await}
          </div>
        </div>
        <div class="form-row">
          <label>PFX password</label>
          <input type="password" bind:value={serverConfig.codesign_pfx_password} placeholder="leave blank if none" autocomplete="new-password" />
        </div>
        <div class="form-row">
          <label>Timestamp URL</label>
          <input type="text" bind:value={serverConfig.codesign_timestamp_url} placeholder="http://timestamp.digicert.com" />
        </div>
        {/if}

        <button class="btn btn-accent" on:click={saveServerConfig}>SAVE CONFIG</button>
      </div>
    {/if}
  </div>

<style>  .section { margin-bottom: 2rem; padding-top: 1rem; border-top: 1px solid var(--border); }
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
  .detail-section { padding: 0.8rem 0; border-top: 1px solid var(--border); }
  .ds-title { font-family: var(--mono); font-size: 0.62rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-3); margin: 0 0 0.6rem; }
  .ds-title-row .ds-title { margin-bottom: 0; }
  .mono { font-variant-numeric: tabular-nums; }
  .tbtn-primary { color: var(--green) !important; border-color: rgba(61,153,112,0.4) !important; }
  .tbtn-primary:hover:not(:disabled) { background: rgba(61,153,112,0.1) !important; border-color: rgba(61,153,112,0.7) !important; }
  .mini-table { width: 100%; border-collapse: collapse; font-family: var(--mono); font-size: 0.68rem; }
  .mini-table th { text-align: left; font-size: 0.55rem; font-weight: 700; letter-spacing: 0.08em; color: var(--text-3); padding: 0.3rem 0.5rem; border-bottom: 1px solid var(--border); }
  .mini-table td { padding: 0.3rem 0.5rem; border-bottom: 1px solid rgba(255,255,255,0.04); color: var(--text-2); }
  .lh-suspicious .mono { color: #f0a000; font-weight: 600; }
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
  .limit-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 0.5rem; }
  .limit-row { display: flex; flex-direction: column; gap: 0.15rem; }
  .limit-row label { font-family: var(--mono); font-size: 0.55rem; font-weight: 700; letter-spacing: 0.08em; color: var(--text-3); }
  .limit-row input { width: 100%; box-sizing: border-box; }
  .flag-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 0.3rem; }
  .flag-toggle { display: flex; align-items: center; gap: 0.4rem; font-family: var(--mono); font-size: 0.65rem; color: var(--text-2); cursor: pointer; }
  .flag-toggle input[type="checkbox"] { accent-color: var(--green); }
  .full-input { width: 100% !important; box-sizing: border-box !important; }
  .perm-footer { display: flex; gap: 0.5rem; margin-top: 1rem; padding-top: 0.8rem; border-top: 1px solid var(--border); }
  .empty-msg { font-family: var(--mono); font-size: 0.7rem; color: var(--text-3); }
  .activity-header { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; flex-wrap: wrap; }
  .activity-header .section-title { margin: 0; }
  .badge-ok { background: rgba(52,211,153,0.12); color: #34d399; }
  .bulk-label { font-family: var(--mono); font-size: 9px; font-weight: 700; letter-spacing: 0.12em; color: var(--text-3); }
  /* repeated class: the app-wide input rule outranks a single class */
  .bulk-select, .bulk-input { background: transparent !important; border: 1px solid var(--border) !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 11px !important; padding: 4px 8px !important; }
  .bulk-select option { background: #0a0e14; color: var(--text); }
  .tbtn-danger { border-color: #ef4444; color: #ef4444; }
  .tbtn-danger:hover { background: rgba(239,68,68,0.1); }
  .tbtn-sm { font-size: 9px; padding: 2px 6px; }
  .tbtn-warn { border-color: #fbbf24; color: #fbbf24; }
  .tbtn-warn:hover { background: rgba(251,191,36,0.1); }
  .ann-create { margin-bottom: 12px; }
  .ann-textarea { width: 100% !important; background: transparent !important; border: 1px solid var(--border) !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 12px !important; padding: 8px 10px !important; resize: vertical !important; min-height: 40px !important; }
  .ann-create-row { display: flex; gap: 8px; align-items: center; margin-top: 6px; }
  .ann-type-select { background: transparent !important; border: 1px solid var(--border) !important; color: var(--text) !important; font-family: var(--mono) !important; font-size: 11px !important; padding: 4px 8px !important; }
  .ann-type-select option { background: #0a0e14; color: var(--text); }
  .ann-list { display: flex; flex-direction: column; gap: 4px; }
  .ann-item { display: flex; align-items: center; gap: 10px; padding: 6px 10px; border: 1px solid var(--border); font-family: var(--mono); font-size: 11px; }
  .ann-item-inactive { opacity: 0.4; }
  .ann-badge { font-size: 9px; font-weight: 700; letter-spacing: 0.1em; padding: 2px 6px; border-radius: 2px; flex-shrink: 0; }
  .ann-item-msg { flex: 1; color: var(--text); }
  .ann-item-time { color: var(--text-3); font-size: 10px; flex-shrink: 0; }
  .ann-item-dismissed { font-size: 9px; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); flex-shrink: 0; }
  .inv-create { margin-bottom: 12px; }
  .inv-create-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-end; }
  .inv-field { display: flex; flex-direction: column; gap: 3px; }
  .inv-list { display: flex; flex-direction: column; gap: 4px; }
  .inv-item { display: flex; align-items: center; gap: 10px; padding: 6px 10px; border: 1px solid var(--border); font-family: var(--mono); font-size: 11px; }
  .inv-item-inactive { opacity: 0.4; }
  .inv-code { font-weight: 700; color: var(--text); min-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 200px; }
  .inv-tier { font-size: 9px; font-weight: 700; letter-spacing: 0.1em; padding: 2px 6px; border-radius: 2px; background: rgba(74,222,128,0.12); color: #4ade80; }
  .inv-tpl-badge { background: rgba(59,130,246,0.12) !important; color: #3b82f6 !important; text-transform: capitalize; }
  .inv-role-badge { font-size: 9px; font-weight: 700; letter-spacing: 0.1em; padding: 2px 6px; border-radius: 2px; background: rgba(251,191,36,0.12); color: #fbbf24; }
  .inv-uses { color: var(--text-2); }
  .inv-date { color: var(--text-3); font-size: 10px; }
  .inv-expires { color: var(--text-3); font-size: 10px; }
  .inv-expired { color: #ef4444; }
  .inv-revoked { font-size: 9px; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); }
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
  .tbtn-danger { color: var(--red, #ef4444) !important; }
  .tbtn-danger:not(:disabled):hover { background: rgba(239,68,68,0.12) !important; }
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
  .ann-badge-info { background: rgba(59,130,246,0.15); color: #60a5fa; }
  .ann-badge-warning { background: rgba(251,191,36,0.15); color: #fbbf24; }
  .ann-badge-critical { background: rgba(239,68,68,0.15); color: #ef4444; }
  .admin-nav-btn.active { color: var(--accent); border-left-color: var(--accent); background: var(--accent-dim); }
  .active { color: var(--green); }
  .bp-tab-btn.active { color: var(--accent); border-color: var(--accent); background: var(--accent-dim); }
</style>
