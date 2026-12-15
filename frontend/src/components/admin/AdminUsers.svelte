<script>
  export let bulkExtendDays
  export let bulkMsgText
  export let bulkMsgType
  export let bulkRunning
  export let bulkSelected
  export let bulkTier
  export let bulkUserAction
  export let canAdmin
  export let copyKey
  export let creatableRoles
  export let createLicense
  export let createUser
  export let deleteUser
  export let detailUser
  export let error
  export let executeBulkUsers
  export let extend
  export let extendDays
  export let extendUserId
  export let filteredUsers
  export let fmtDate
  export let licCreating
  export let licDays
  export let licDiscordId
  export let licDiscordUsername
  export let licGeneratedKey
  export let licSeats
  export let licTemplate
  export let licTier
  export let licUsername
  export let loading
  export let newDiscordId
  export let newPassword
  export let newRole
  export let newUsername
  export let openDetail
  export let revoke
  export let setRole
  export let tagFilter
  export let toggleBulkAll
  export let toggleBulkUser
  export let userCreating
  export let userSearchQ
  export let users
</script>

  <div class="section">
    <h3 class="section-title">CREATE USER</h3>
    <div class="form-grid">
      <div class="form-field">
        <label>USERNAME</label>
        <input type="text" bind:value={newUsername} placeholder="username" />
      </div>
      <div class="form-field">
        <label>PASSWORD</label>
        <input type="password" bind:value={newPassword} placeholder="min 6 chars" />
      </div>
      <div class="form-field">
        <label>DISCORD ID</label>
        <input type="text" bind:value={newDiscordId} placeholder="123456789012345678 (optional)" />
      </div>
      <div class="form-field">
        <label>ROLE</label>
        <select bind:value={newRole}>
          {#each creatableRoles as r}<option value={r}>{r}</option>{/each}
        </select>
      </div>
    </div>
    <button class="build-btn" on:click={createUser} disabled={userCreating || !newUsername || !newPassword}>
      {userCreating ? 'CREATING...' : 'CREATE USER'}
    </button>
  </div>

  <div class="section">
    <h3 class="section-title">CREATE LICENSE</h3>
    <div class="form-grid">
      <div class="form-field">
        <label>TIER</label>
        <select bind:value={licTier}>
          <option value="basic">Basic</option>
          <option value="pro">Pro</option>
          <option value="elite">Elite</option>
        </select>
      </div>
      <div class="form-field">
        <label>TEMPLATE</label>
        <select bind:value={licTemplate}>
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
      <div class="form-field">
        <label>DAYS</label>
        <input type="number" bind:value={licDays} min="1" max="3650" />
      </div>
      <div class="form-field">
        <label>SEATS</label>
        <input type="number" bind:value={licSeats} min="1" max="100" />
      </div>
      <div class="form-field">
        <label>DISCORD ID (bind to user)</label>
        <input type="text" bind:value={licDiscordId} placeholder="123456789012345678" />
      </div>
      <div class="form-field">
        <label>DISCORD USERNAME (bind)</label>
        <input type="text" bind:value={licDiscordUsername} placeholder="@username (if no ID)" />
      </div>
      <div class="form-field">
        <label>LINK TO USER (by username)</label>
        <input type="text" bind:value={licUsername} placeholder="existing username (optional)" />
      </div>
    </div>
    <button class="build-btn" on:click={createLicense} disabled={licCreating}>
      {licCreating ? 'GENERATING...' : 'GENERATE LICENSE'}
    </button>

    {#if licGeneratedKey}
      <div class="license-output">
        <label>LICENSE KEY (give to customer)</label>
        <div class="key-row">
          <code class="license-key">{licGeneratedKey}</code>
          <button class="tbtn" on:click={copyKey}>COPY</button>
        </div>
      </div>
    {/if}
  </div>

  <div class="section">
    <h3 class="section-title">USERS ({users.length})</h3>
    {#if bulkSelected.size > 0}
      <div class="bulk-users-bar">
        <span class="bulk-users-count">{bulkSelected.size} selected</span>
        <select class="bulk-users-select" bind:value={bulkUserAction}>
          <option value="suspend">SUSPEND</option>
          <option value="activate">ACTIVATE</option>
          <option value="disable">DISABLE</option>
          <option value="extend">EXTEND LICENSE</option>
          <option value="change_tier">CHANGE TIER</option>
          <option value="force_pw_reset">FORCE PW RESET</option>
          <option value="send_message">SEND MESSAGE</option>
          <option value="revoke_tokens">REVOKE TOKENS</option>
          <option value="delete">DELETE</option>
        </select>
        {#if bulkUserAction === 'extend'}
          <input type="number" class="bulk-users-days" bind:value={bulkExtendDays} min="1" placeholder="days" />
        {:else if bulkUserAction === 'change_tier'}
          <select class="bulk-users-select" bind:value={bulkTier}>
            <option value="starter">STARTER</option>
            <option value="basic">BASIC</option>
            <option value="pro">PRO</option>
            <option value="elite">ELITE</option>
          </select>
        {:else if bulkUserAction === 'send_message'}
          <select class="bulk-users-select" bind:value={bulkMsgType} style="width:90px">
            <option value="info">INFO</option>
            <option value="warning">WARNING</option>
            <option value="critical">CRITICAL</option>
          </select>
          <input type="text" class="bulk-users-days" style="width:220px" bind:value={bulkMsgText} placeholder="Message text…" />
        {/if}
        <button class="tbtn" class:tbtn-danger={bulkUserAction === 'delete'} on:click={executeBulkUsers} disabled={bulkRunning}>
          {bulkRunning ? 'RUNNING...' : 'EXECUTE'}
        </button>
        <button class="tbtn" on:click={() => bulkSelected = new Set()}>CLEAR</button>
      </div>
    {/if}
    {#if loading}
      <p class="empty-msg">Loading...</p>
    {:else if error}
      <p class="msg-err">{error}</p>
    {:else}
      <div class="user-search-bar">
        <input type="text" class="user-search-input" bind:value={userSearchQ}
          placeholder="Filter by username, discord, role, ID…" />
        <input type="text" class="user-search-input" style="max-width:140px !important" bind:value={tagFilter}
          placeholder="Filter by tag…" />
        {#if userSearchQ || tagFilter}
          <button class="tbtn tbtn-sm" on:click={() => { userSearchQ = ''; tagFilter = '' }}>×</button>
          <span class="user-search-count">{filteredUsers.length} / {users.length}</span>
        {/if}
      </div>
      <div class="users-table-wrap">
        <table class="users-table">
          <thead>
            <tr>
              <th class="chk-col" on:click|stopPropagation>
                <input type="checkbox"
                  checked={filteredUsers.length > 0 && filteredUsers.every(u => bulkSelected.has(u.id))}
                  on:change={toggleBulkAll} />
              </th>
              <th>USER</th>
              <th>DISCORD</th>
              <th>ROLE</th>
              <th>LICENSE</th>
              <th>EXPIRES</th>
              <th>BUILDS</th>
              <th>TAGS</th>
              <th>ACTIONS</th>
            </tr>
          </thead>
          <tbody>
            {#each filteredUsers as u}
              <tr class="user-row" class:row-selected={detailUser?.id === u.id} class:row-bulk-selected={bulkSelected.has(u.id)} on:click={() => openDetail(u.id)}>
                <td class="chk-col" on:click|stopPropagation>
                  <input type="checkbox" checked={bulkSelected.has(u.id)} on:change={() => toggleBulkUser(u.id)} />
                </td>
                <td class="user-name">{u.username}</td>
                <td class="discord-cell">{u.discord_id || '—'}</td>
                <td>
                  <select class="role-select" class:role-elevated={u.role !== 'user'}
                          value={u.role}
                          on:click|stopPropagation
                          on:change|stopPropagation={e => setRole(u.id, e.target.value)}
                          disabled={!canAdmin}>
                    <option value="user">user</option>
                    <option value="support">support</option>
                    <option value="operator">operator</option>
                    <option value="admin">admin</option>
                    <option value="owner">owner</option>
                  </select>
                </td>
                <td>
                  <span class="lic-status" class:active={u.license_active} class:expired={!u.license_active}>
                    {u.license_active ? 'ACTIVE' : u.license_expires ? 'EXPIRED' : 'NONE'}
                  </span>
                </td>
                <td class="date-cell">{fmtDate(u.license_expires)}</td>
                <td class="num-cell">{u.build_count}</td>
                <td class="tags-cell" on:click|stopPropagation>
                  {#each (u.tags || []) as t}
                    <span class="tag-chip tag-chip-sm" title={t}>{t}</span>
                  {/each}
                </td>
                <td class="actions-cell" on:click|stopPropagation>
                  {#if extendUserId === u.id}
                    <div class="extend-inline">
                      <input type="number" bind:value={extendDays} min="1" style="width:60px" />
                      <button class="tbtn" on:click={() => extend(u.id)}>+days</button>
                      <button class="tbtn" on:click={() => extendUserId = null}>x</button>
                    </div>
                  {:else}
                    <button class="tbtn" on:click={() => extendUserId = u.id}>extend</button>
                    <button class="tbtn tbtn-warn" on:click={() => revoke(u.id)}>revoke</button>
                    {#if canAdmin}<button class="tbtn tbtn-danger" on:click={() => deleteUser(u.id, u.username)}>delete</button>{/if}
                  {/if}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>

<style>  .admin-nav-btn.active { color: var(--accent); border-left-color: var(--accent); background: var(--accent-dim); }
  .user-search-bar { display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem 0.75rem; border-bottom: 1px solid var(--border); flex-shrink: 0; }
  .user-search-input { flex: 1 !important; max-width: 320px !important; }
  .user-search-count { font-family: var(--mono); font-size: 0.65rem; color: var(--text-3); }
  .section { margin-bottom: 2rem; padding-top: 1rem; border-top: 1px solid var(--border); }
  .section-title { font-family: var(--mono); font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em; color: var(--text-2); margin-bottom: 0.8rem; }
  .form-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 0.6rem; margin-bottom: 0.8rem; }
  .form-field label { display: block; font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); margin-bottom: 0.25rem; text-transform: uppercase; }
  .license-output { margin-top: 1rem; padding: 0.8rem; background: var(--bg-3); border: 1px solid var(--border); border-radius: 6px; }
  .license-output label { display: block; font-family: var(--mono); font-size: 0.58rem; font-weight: 700; letter-spacing: 0.1em; color: var(--green); margin-bottom: 0.4rem; }
  .key-row { display: flex; align-items: center; gap: 0.5rem; }
  .license-key { flex: 1; font-family: var(--mono); font-size: 0.68rem; color: var(--text); word-break: break-all; background: var(--bg); padding: 0.4rem 0.6rem; border-radius: 4px; border: 1px solid var(--border); max-height: 80px; overflow-y: auto; }
  .users-table-wrap { overflow-x: auto; }
  .users-table { width: 100%; border-collapse: collapse; font-family: var(--mono); font-size: 0.72rem; }
  .users-table th { text-align: left; font-size: 0.6rem; font-weight: 700; letter-spacing: 0.1em; color: var(--text-3); padding: 0.5rem 0.6rem; border-bottom: 1px solid var(--border); }
  .users-table td { padding: 0.5rem 0.6rem; border-bottom: 1px solid #1e1e1e; color: var(--text); }
  .user-name { font-weight: 600; }
  .discord-cell { color: var(--text-2); font-size: 0.65rem; }
  .role-select { background: transparent !important; border: 1px solid var(--border) !important; color: var(--text-2) !important; font-family: var(--mono) !important; font-size: 0.65rem !important; padding: 2px 6px !important; border-radius: 4px !important; cursor: pointer !important; transition: all 0.12s !important; }
  .role-select option { background: #0a0e14; color: var(--text); }
  .role-select:hover { border-color: var(--text-3) !important; color: var(--text) !important; }
  .role-elevated { color: var(--amber) !important; border-color: rgba(250, 204, 21, 0.3) !important; }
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
  .user-row { cursor: pointer; transition: background 0.1s; }
  .user-row:hover { background: rgba(255,255,255,0.03); }
  .row-selected { background: rgba(255,255,255,0.05) !important; }
  .row-bulk-selected { background: rgba(251,191,36,0.06) !important; }
  .chk-col { width: 28px; text-align: center; }
  .chk-col input { width: 14px; height: 14px; accent-color: #fbbf24; cursor: pointer; }
  .bulk-users-bar { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; padding: 6px 10px; border: 1px solid rgba(251,191,36,0.25); border-radius: 4px; background: rgba(251,191,36,0.05); font-size: 11px; }
  .bulk-users-count { color: #fbbf24; font-weight: 700; font-family: var(--mono); letter-spacing: 0.05em; }
  .bulk-users-select { background: #141414 !important; border: 1px solid rgba(255,255,255,0.12) !important; border-radius: 3px !important; color: #ccc !important; font-size: 11px !important; padding: 3px 8px !important; outline: none !important; cursor: pointer !important; font-family: var(--mono) !important; }
  .bulk-users-days { width: 60px !important; background: #141414 !important; border: 1px solid rgba(255,255,255,0.12) !important; border-radius: 3px !important; color: #ccc !important; font-size: 11px !important; padding: 3px 6px !important; outline: none !important; font-family: var(--mono) !important; }
  .detail-role.role-elevated { color: var(--amber); border-color: rgba(250,204,21,0.3); }
  .empty-msg { font-family: var(--mono); font-size: 0.7rem; color: var(--text-3); }
  .activity-header .section-title { margin: 0; }
  .tbtn-danger { border-color: #ef4444; color: #ef4444; }
  .tbtn-danger:hover { background: rgba(239,68,68,0.1); }
  .tbtn-sm { font-size: 9px; padding: 2px 6px; }
  .tbtn-warn { border-color: #fbbf24; color: #fbbf24; }
  .tbtn-warn:hover { background: rgba(251,191,36,0.1); }
  .tag-chip { display: inline-flex; align-items: center; gap: 3px; font-family: var(--mono); font-size: 0.65rem; font-weight: 600; padding: 2px 6px; border-radius: 3px; background: rgba(168,85,247,0.12); color: #c084fc; border: 1px solid rgba(168,85,247,0.25); }
  .tag-chip-sm { font-size: 0.58rem; padding: 1px 4px; max-width: 80px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .tags-cell { max-width: 120px; }
  .ar-disabled .tbtn { opacity: 1; }
  .tbtn-danger { color: var(--red, #ef4444) !important; }
  .tbtn-danger:not(:disabled):hover { background: rgba(239,68,68,0.12) !important; }
  .bp-tab-btn.active { color: var(--accent); border-color: var(--accent); background: var(--accent-dim); }
  .tbtn-sm { font-size: 0.65rem; padding: 3px 7px; }
</style>
